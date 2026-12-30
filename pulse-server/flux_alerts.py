#!/usr/bin/env python3
"""Forwarding business alerting engine (FluxLite route/quota/expiry/daily via Pulse channels)."""

from __future__ import annotations

from collections.abc import Callable
import datetime as dt
import logging
import re
import sqlite3
from threading import Lock
import time
from typing import Any

from alerts import (
    AlertDispatcher,
    _ALERT_TZ,
    _format_duration,
    _format_local_ts,
    _format_progress_bar,
    _upsert_state,
    load_alert_config,
    rule_allows_nodes,
)
from traffic_ledger import format_bytes_human

ROUTE_ALERT_HOLD_SEC = 30.0
SAMPLE_FRESH_SEC = 120.0
SINGBOX_EXPIRY_WARN_SEC = 72 * 3600

_ISO_FRAC_RE = re.compile(r'(\.\d{6})\d+(?=[+-]\d{2}:\d{2}|$)')


def _parse_iso_ts(raw: object) -> float | None:
    """Parse an RFC3339/ISO8601 timestamp into UNIX seconds; return None for Go zero time or invalid input."""
    if not isinstance(raw, str):
        return None
    txt = raw.strip()
    if not txt:
        return None
    if txt.endswith('Z') or txt.endswith('z'):
        txt = txt[:-1] + '+00:00'
    txt = _ISO_FRAC_RE.sub(r'\1', txt)
    try:
        parsed = dt.datetime.fromisoformat(txt)
    except ValueError:
        return None
    if parsed.year <= 1:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.timestamp()


def _is_fresh(ts: float | None, now: float, *, max_age: float = SAMPLE_FRESH_SEC) -> bool:
    if ts is None:
        return False
    return (now - ts) <= max_age


def _format_outage_cn(seconds: float) -> str:
    sec = max(0, int(seconds))
    if sec < 60:
        return '不到 1 分钟'
    return _format_duration(sec)


def _percent_int(part: int, whole: int) -> int:
    if whole <= 0:
        return 0
    return int((float(part) / float(whole)) * 100.0)


def _route_hops_sorted(route: dict[str, Any]) -> list[dict[str, Any]]:
    raw_hops = route.get('hops')
    if not isinstance(raw_hops, list):
        return []
    hops = [h for h in raw_hops if isinstance(h, dict)]
    hops.sort(key=lambda h: int(h.get('hop_order') or 0))
    return hops


def _route_chain_desc(
    hops: list[dict[str, Any]],
    nodes_by_id: dict[int, dict[str, Any]],
    target: str,
) -> str:
    names: list[str] = []
    for hop in hops:
        fid = hop.get('node_id')
        if type(fid) is int and fid in nodes_by_id:
            names.append(str(nodes_by_id[fid].get('name') or f'#{fid}'))
        elif hop.get('node_name'):
            names.append(str(hop['node_name']))
        elif type(fid) is int:
            names.append(f'#{fid}')
    if target:
        names.append(target)
    return ' → '.join(names)


def evaluate_route_health(
    route: dict[str, Any],
    nodes_by_id: dict[int, dict[str, Any]],
    now: float,
    *,
    syncing_ids: set[int] | frozenset[int] = frozenset(),
) -> tuple[str, list[str]]:
    """Evaluate a forwarding route's health matching FluxLite's routeSubject semantics.

    Returns (state, reasons) where state is 'ok', 'failing', or 'unknown'.
    A route traversing an offline node, stale sample, or currently syncing apply is 'unknown'
    to avoid false-positive outage storms.
    """
    rid = route.get('id')
    if type(rid) is int and rid in syncing_ids:
        return ('unknown', [])
    hops = _route_hops_sorted(route)
    if not hops:
        return ('unknown', [])

    def name_of(fid: object) -> str:
        if type(fid) is int:
            node = nodes_by_id.get(fid)
            if node and node.get('name'):
                return str(node['name'])
            return f'#{fid}'
        return '未知节点'

    reasons: list[str] = []
    all_known = True
    target = str(route.get('target') or '').strip()

    for idx, hop in enumerate(hops):
        fid = hop.get('node_id')
        node = nodes_by_id.get(fid) if type(fid) is int else None
        if node is None or str(node.get('status') or '') != 'online':
            return ('unknown', [])

        running = hop.get('running')
        checked_ts = _parse_iso_ts(hop.get('checked_at'))
        if not isinstance(running, bool) or not _is_fresh(checked_ts, now):
            all_known = False
            continue

        if running is False:
            reasons.append(f'{name_of(fid)} 上的转发进程没在运行')

        reachable = hop.get('reachable')
        reach_ts = _parse_iso_ts(hop.get('reach_at'))
        if not isinstance(reachable, bool) or reachable is True or not _is_fresh(reach_ts, now):
            continue

        if idx == len(hops) - 1:
            reasons.append(f'{name_of(fid)} 连不上落地 {target}')
            continue

        next_hop = hops[idx + 1]
        next_running = next_hop.get('running')
        if isinstance(next_running, bool) and next_running is False:
            continue
        reasons.append(f'{name_of(fid)} 连不上下一跳 {name_of(next_hop.get("node_id"))}')

    if reasons:
        return ('failing', reasons)
    if all_known:
        return ('ok', [])
    return ('unknown', [])


class FluxRouteTracker:
    """In-memory state tracker with hold-time debouncing and silent initial priming."""

    def __init__(self) -> None:
        self._primed = False
        self._entries: dict[str, dict[str, Any]] = {}

    def observe(
        self,
        now: float,
        subjects: list[dict[str, Any]],
        *,
        hold_sec: float = ROUTE_ALERT_HOLD_SEC,
    ) -> list[dict[str, Any]]:
        """Advance state for all active routes and return confirmed transition events."""
        events: list[dict[str, Any]] = []
        present: set[str] = set()
        for sub in subjects:
            key = str(sub['key'])
            state = str(sub['state'])
            present.add(key)
            entry = self._entries.get(key)
            if entry is None:
                entry = {
                    'failing': (not self._primed) and (state == 'failing'),
                    'since': now,
                    'pending': None,
                }
                self._entries[key] = entry
                if not self._primed:
                    continue
            if state == 'unknown':
                entry['pending'] = None
                continue
            failing = state == 'failing'
            if failing == bool(entry['failing']):
                entry['pending'] = None
                continue
            if entry['pending'] is None:
                entry['pending'] = now
            if (now - float(entry['pending'])) < hold_sec:
                continue
            pending_since = float(entry['pending'])
            lasted = max(0.0, pending_since - float(entry['since'])) if not failing else 0.0
            entry['failing'] = failing
            entry['since'] = pending_since
            entry['pending'] = None
            events.append({
                'subject': sub,
                'failing': failing,
                'lasted': lasted,
            })

        for key in list(self._entries):
            if key not in present:
                del self._entries[key]
        self._primed = True
        return events


class FluxLevelTracker:
    """In-memory monotonic level tracker (fires on upward level climbs only)."""

    def __init__(self) -> None:
        self._primed = False
        self._levels: dict[str, int] = {}

    def observe(self, subjects: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Advance levels for all subjects and return newly escalated level events."""
        events: list[dict[str, Any]] = []
        present: set[str] = set()
        for sub in subjects:
            key = str(sub['key'])
            level = int(sub['level'])
            present.add(key)
            prev = self._levels.get(key, 0)
            self._levels[key] = level
            if not self._primed or level <= prev:
                continue
            payload = sub.get('levels', {}).get(level)
            if payload:
                events.append({
                    'subject': sub,
                    'level': level,
                    'payload': payload,
                })
        for key in list(self._levels):
            if key not in present:
                del self._levels[key]
        self._primed = True
        return events


def _build_level_subjects(
    routes: list[dict[str, Any]],
    quotas_by_rid: dict[int, dict[str, Any]],
    singbox_users: list[dict[str, Any]],
    nodes_by_id: dict[int, dict[str, Any]],
    flux_to_pulse: dict[int, int],
    now: float,
) -> list[dict[str, Any]]:
    subjects: list[dict[str, Any]] = []

    for u in singbox_users:
        if not isinstance(u, dict) or type(u.get('id')) is not int:
            continue
        uid = int(u['id'])
        enabled = bool(u.get('enabled'))
        status = str(u.get('status') or '')
        quota_paused_at = _parse_iso_ts(u.get('quota_paused_at'))
        stopped_by_panel = (quota_paused_at is not None) or (status in ('exhausted', 'expired'))
        if not enabled and not stopped_by_panel:
            continue

        fid = u.get('node_id')
        node_name = ''
        if type(fid) is int and fid in nodes_by_id:
            node_name = str(nodes_by_id[fid].get('name') or '')
        elif u.get('node_name'):
            node_name = str(u['node_name'])
        uname = str(u.get('name') or f'#{uid}')
        label = f'{uname}（{node_name}）' if node_name else uname
        pid = flux_to_pulse.get(fid) if type(fid) is int else None
        scope_ids = [pid] if pid is not None else []

        base_q = int(u.get('base_quota_bytes') or 0)
        top_up = int(u.get('top_up_bytes') or 0)
        quota_total = (base_q + max(0, top_up)) if base_q > 0 else 0
        if quota_total > 0:
            used_total = max(0, int(u.get('used_in') or 0)) + max(0, int(u.get('used_out') or 0))
            lvl = 0
            if quota_paused_at is not None or status == 'exhausted' or used_total >= quota_total:
                lvl = 2
            elif used_total >= (quota_total * 9) // 10:
                lvl = 1
            pct = _percent_int(used_total, quota_total)
            subjects.append({
                'key': f'sbq:{uid}',
                'rule_key': 'flux_quota',
                'kind': 'quota',
                'level': lvl,
                'node_id': pid,
                'scope_node_ids': scope_ids,
                'node_name': label,
                'levels': {
                    1: {
                        'event_type': 'flux_quota_warn',
                        'title': f'🟠 代理节点流量预警 · {label}',
                        'lines': [
                            f'用量：{format_bytes_human(used_total)} / {format_bytes_human(quota_total)}（{pct}%）',
                            f'进度：{_format_progress_bar(pct)}',
                        ],
                        'extra': {'kind': 'singbox', 'user_id': uid, 'used_bytes': used_total, 'quota_bytes': quota_total},
                    },
                    2: {
                        'event_type': 'flux_quota_exhausted',
                        'title': f'🔴 代理节点流量已耗尽 · {label}',
                        'lines': [
                            f'额度：{format_bytes_human(quota_total)}（100%）',
                            f'进度：{_format_progress_bar(100)}',
                            '状态：转发面板已自动停用',
                        ],
                        'extra': {'kind': 'singbox', 'user_id': uid, 'used_bytes': used_total, 'quota_bytes': quota_total},
                    },
                },
            })

        exp_ts = _parse_iso_ts(u.get('expires_at'))
        if exp_ts is not None:
            left = exp_ts - now
            lvl = 0
            if left <= 0 or status == 'expired':
                lvl = 2
            elif left <= SINGBOX_EXPIRY_WARN_SEC:
                lvl = 1
            exp_local = dt.datetime.fromtimestamp(exp_ts, tz=_ALERT_TZ).strftime('%Y-%m-%d %H:%M')
            subjects.append({
                'key': f'sbe:{uid}',
                'rule_key': 'flux_expiry',
                'kind': 'expiry',
                'level': lvl,
                'node_id': pid,
                'scope_node_ids': scope_ids,
                'node_name': label,
                'levels': {
                    1: {
                        'event_type': 'flux_expiry_warn',
                        'title': f'⏰ 代理节点即将到期 · {label}',
                        'lines': [
                            f'到期：{exp_local}',
                            '提示：距离到期不足 72 小时，请及时处理',
                        ],
                        'extra': {'kind': 'singbox', 'user_id': uid, 'expires_at': int(exp_ts)},
                    },
                    2: {
                        'event_type': 'flux_expiry_expired',
                        'title': f'⛔ 代理节点已到期 · {label}',
                        'lines': [
                            f'到期：{exp_local}',
                            '状态：转发面板已自动停用',
                        ],
                        'extra': {'kind': 'singbox', 'user_id': uid, 'expires_at': int(exp_ts)},
                    },
                },
            })

    for rt in routes:
        if not isinstance(rt, dict) or type(rt.get('id')) is not int:
            continue
        rid = int(rt['id'])
        raw_quota = rt.get('quota_bytes')
        if type(raw_quota) is not int or raw_quota <= 0:
            continue
        enabled = bool(rt.get('enabled'))
        quota_paused_at = _parse_iso_ts(rt.get('quota_paused_at'))
        if not enabled and quota_paused_at is None:
            continue
        qst = quotas_by_rid.get(rid) or {}
        measured = bool(qst.get('measured'))
        used_bytes = max(0, int(qst.get('used_bytes') or 0))
        lvl = 0
        if quota_paused_at is not None or (measured and used_bytes >= raw_quota):
            lvl = 2
        elif measured and used_bytes >= (raw_quota * 9) // 10:
            lvl = 1

        hops = _route_hops_sorted(rt)
        linked_pids = sorted({
            flux_to_pulse[int(h['node_id'])]
            for h in hops
            if type(h.get('node_id')) is int and int(h['node_id']) in flux_to_pulse
        })
        primary_pid = linked_pids[0] if linked_pids else None
        rname = str(rt.get('name') or f'链路 #{rid}')
        pct = _percent_int(used_bytes, raw_quota)
        subjects.append({
            'key': f'rq:{rid}',
            'rule_key': 'flux_quota',
            'kind': 'quota',
            'level': lvl,
            'node_id': primary_pid,
            'scope_node_ids': linked_pids,
            'node_name': rname,
            'levels': {
                1: {
                    'event_type': 'flux_quota_warn',
                    'title': f'🟠 转发链路流量预警 · {rname}',
                    'lines': [
                        f'用量：{format_bytes_human(used_bytes)} / {format_bytes_human(raw_quota)}（{pct}%）',
                        f'进度：{_format_progress_bar(pct)}',
                    ],
                    'extra': {'kind': 'route', 'route_id': rid, 'used_bytes': used_bytes, 'quota_bytes': raw_quota},
                },
                2: {
                    'event_type': 'flux_quota_exhausted',
                    'title': f'🔴 转发链路流量已耗尽 · {rname}',
                    'lines': [
                        f'额度：{format_bytes_human(raw_quota)}（100%）',
                        f'进度：{_format_progress_bar(100)}',
                        '状态：已自动停止，下个周期恢复',
                    ],
                    'extra': {'kind': 'route', 'route_id': rid, 'used_bytes': used_bytes, 'quota_bytes': raw_quota},
                },
            },
        })

    return subjects


def _build_daily_summary_lines(
    nodes: list[dict[str, Any]],
    routes: list[dict[str, Any]],
    nodes_by_id: dict[int, dict[str, Any]],
    level_subjects: list[dict[str, Any]],
    daily_totals: list[dict[str, Any]],
    now: float,
    *,
    syncing_ids: set[int] | frozenset[int] = frozenset(),
) -> tuple[str, list[str], dict[str, object]]:
    local_dt = dt.datetime.fromtimestamp(now, tz=_ALERT_TZ)
    title = f'📊 转发每日汇总 · {local_dt.strftime("%m-%d")}'

    offline_names = [str(n.get('name') or f'#{n.get("id")}') for n in nodes if str(n.get('status') or '') == 'offline']
    online_count = max(0, len(nodes) - len(offline_names))
    lines: list[str] = []
    if offline_names:
        lines.append(f'转发机器：{online_count} / {len(nodes)} 在线')
        lines.append(f'离线机器：{"、".join(offline_names)}')
    elif nodes:
        lines.append(f'转发机器：{online_count} / {len(nodes)} 全部在线')
    else:
        lines.append('转发机器：0 台')

    enabled_routes = [r for r in routes if isinstance(r, dict) and bool(r.get('enabled'))]
    failing_names: list[str] = []
    for rt in enabled_routes:
        st, _ = evaluate_route_health(rt, nodes_by_id, now, syncing_ids=syncing_ids)
        if st == 'failing':
            failing_names.append(str(rt.get('name') or f'#{rt.get("id")}'))
    if failing_names:
        lines.append(f'转发链路：{len(enabled_routes)} 条启用 · {len(failing_names)} 条异常')
        lines.append(f'异常链路：{"、".join(failing_names)}')
    elif enabled_routes:
        lines.append(f'转发链路：{len(enabled_routes)} 条启用 · 全部正常')
    else:
        lines.append('转发链路：0 条启用')

    yesterday = (local_dt.date() - dt.timedelta(days=1)).isoformat()
    y_entry = next(
        (d for d in daily_totals if isinstance(d, dict) and str(d.get('day') or '') == yesterday),
        None,
    )
    if y_entry and (y_entry.get('counted', True) is not False):
        b_in = max(0, int(y_entry.get('bytes_in') or 0))
        b_out = max(0, int(y_entry.get('bytes_out') or 0))
        lines.append(f'昨日流量：↑ {format_bytes_human(b_in)}  ↓ {format_bytes_human(b_out)}')

    near_quota = sum(1 for s in level_subjects if s['kind'] == 'quota' and s['level'] == 1)
    spent_quota = sum(1 for s in level_subjects if s['kind'] == 'quota' and s['level'] == 2)
    expiring_nodes = sum(1 for s in level_subjects if s['kind'] == 'expiry' and s['level'] == 1)
    if near_quota + spent_quota + expiring_nodes > 0:
        pending_parts: list[str] = []
        if near_quota:
            pending_parts.append(f'将用完 {near_quota}')
        if spent_quota:
            pending_parts.append(f'已用完 {spent_quota}')
        if expiring_nodes:
            pending_parts.append(f'3 天内到期 {expiring_nodes}')
        lines.append(f'待处理项：{" · ".join(pending_parts)}')

    extra: dict[str, object] = {
        'date': local_dt.date().isoformat(),
        'nodes_online': online_count,
        'nodes_total': len(nodes),
        'routes_enabled': len(enabled_routes),
        'routes_failing': len(failing_names),
        'near_quota': near_quota,
        'spent_quota': spent_quota,
        'expiring_nodes': expiring_nodes,
    }
    return title, lines, extra


class FluxAlertEvaluator:
    """Thread-safe evaluator turning FluxLite snapshots into Pulse unified alert jobs."""

    def __init__(self) -> None:
        self._lock = Lock()
        self.route_tracker = FluxRouteTracker()
        self.level_tracker = FluxLevelTracker()

    def evaluate_snapshot(
        self,
        conn: sqlite3.Connection,
        dispatcher: AlertDispatcher,
        snapshot: dict[str, Any],
        *,
        now: float | None = None,
        hold_sec: float = ROUTE_ALERT_HOLD_SEC,
    ) -> dict[str, int]:
        """Advance forwarding trackers and enqueue alerts into Pulse's dispatcher."""
        now_f = time.time() if now is None else float(now)
        now_ts = int(now_f)
        cfg = load_alert_config(conn)
        rules = cfg.get('rules') if isinstance(cfg.get('rules'), dict) else {}
        enabled = bool(cfg.get('enabled', True))
        route_enabled = enabled and bool(rules.get('flux_route', True))
        quota_enabled = enabled and bool(rules.get('flux_quota', True))
        expiry_enabled = enabled and bool(rules.get('flux_expiry', True))
        daily_enabled = enabled and bool(rules.get('flux_daily', True))
        daily_hour = int(cfg.get('flux_daily_hour', 9))  # type: ignore[arg-type]

        flux_to_pulse: dict[int, int] = {}
        try:
            for row in conn.execute('SELECT pulse_node_id, flux_node_id FROM flux_node_links').fetchall():
                flux_to_pulse[int(row[1])] = int(row[0])
        except sqlite3.Error:
            flux_to_pulse = {}

        nodes = [n for n in (snapshot.get('nodes') or []) if isinstance(n, dict) and type(n.get('id')) is int]
        nodes_by_id = {int(n['id']): n for n in nodes}
        routes = [r for r in (snapshot.get('routes') or []) if isinstance(r, dict) and type(r.get('id')) is int]
        quotas_raw = snapshot.get('quotas') or []
        quotas_by_rid = {
            int(q['route_id']): q
            for q in quotas_raw
            if isinstance(q, dict) and type(q.get('route_id')) is int
        }
        singbox_users = [u for u in (snapshot.get('singbox_users') or []) if isinstance(u, dict)]
        daily_totals = [d for d in (snapshot.get('daily_totals') or []) if isinstance(d, dict)]
        syncing_ids = frozenset(int(x) for x in (snapshot.get('syncing_ids') or ()) if type(x) is int)

        route_subjects: list[dict[str, Any]] = []
        for rt in routes:
            if not bool(rt.get('enabled')):
                continue
            rid = int(rt['id'])
            state, reasons = evaluate_route_health(rt, nodes_by_id, now_f, syncing_ids=syncing_ids)
            hops = _route_hops_sorted(rt)
            linked_pids = sorted({
                flux_to_pulse[int(h['node_id'])]
                for h in hops
                if type(h.get('node_id')) is int and int(h['node_id']) in flux_to_pulse
            })
            route_subjects.append({
                'key': f'route:{rid}',
                'route_id': rid,
                'name': str(rt.get('name') or f'链路 #{rid}'),
                'target': str(rt.get('target') or '').strip(),
                'chain_desc': _route_chain_desc(hops, nodes_by_id, str(rt.get('target') or '').strip()),
                'state': state,
                'reasons': reasons,
                'node_id': linked_pids[0] if linked_pids else None,
                'scope_node_ids': linked_pids,
            })

        level_subjects = _build_level_subjects(
            routes, quotas_by_rid, singbox_users, nodes_by_id, flux_to_pulse, now_f
        )

        with self._lock:
            route_events = self.route_tracker.observe(now_f, route_subjects, hold_sec=hold_sec)
            level_events = self.level_tracker.observe(level_subjects)

        counts = {
            'route_down': 0,
            'route_recovery': 0,
            'quota_warn': 0,
            'quota_exhausted': 0,
            'expiry_warn': 0,
            'expiry_expired': 0,
            'daily': 0,
        }

        for ev in route_events:
            sub = ev['subject']
            scope_ids = list(sub['scope_node_ids'])
            if not (route_enabled and rule_allows_nodes(cfg, 'flux_route', scope_ids)):
                continue
            rname = str(sub['name'])
            chain_desc = str(sub['chain_desc'])
            if ev['failing']:
                lines: list[str] = []
                if chain_desc:
                    lines.append(f'路径：{chain_desc}')
                reasons_list = list(sub['reasons'])
                if len(reasons_list) == 1:
                    lines.append(f'原因：{reasons_list[0]}')
                elif reasons_list:
                    lines.append('原因：')
                    for reason in reasons_list:
                        lines.append(f'• {reason}')
                lines.append(f'时间：{_format_local_ts(now_ts)}')
                dispatcher.enqueue(
                    event_type='flux_route_down',
                    rule_key='flux_route',
                    node_id=sub['node_id'],
                    scope_node_ids=scope_ids,
                    node_name=rname,
                    title=f'🔴 转发链路失效 · {rname}',
                    lines=lines,
                    extra={'route_id': sub['route_id'], 'reasons': reasons_list},
                    at=now_ts,
                )
                counts['route_down'] += 1
            else:
                lasted_sec = int(ev['lasted'])
                lines = []
                if chain_desc:
                    lines.append(f'路径：{chain_desc}')
                lines.append(f'中断：{_format_outage_cn(lasted_sec)}')
                lines.append(f'恢复：{_format_local_ts(now_ts)}')
                dispatcher.enqueue(
                    event_type='flux_route_recovery',
                    rule_key='flux_route',
                    node_id=sub['node_id'],
                    scope_node_ids=scope_ids,
                    node_name=rname,
                    title=f'🟢 转发链路已恢复 · {rname}',
                    lines=lines,
                    extra={'route_id': sub['route_id'], 'down_seconds': lasted_sec},
                    at=now_ts,
                )
                counts['route_recovery'] += 1

        for ev in level_events:
            sub = ev['subject']
            rule_key = str(sub['rule_key'])
            rule_on = quota_enabled if rule_key == 'flux_quota' else expiry_enabled
            scope_ids = list(sub['scope_node_ids'])
            if not (rule_on and rule_allows_nodes(cfg, rule_key, scope_ids)):
                continue
            payload = ev['payload']
            event_type = str(payload['event_type'])
            dispatcher.enqueue(
                event_type=event_type,
                rule_key=rule_key,
                node_id=sub['node_id'],
                scope_node_ids=scope_ids,
                node_name=str(sub['node_name']),
                title=str(payload['title']),
                lines=list(payload['lines']),
                extra=dict(payload.get('extra') or {}),
                at=now_ts,
            )
            if event_type == 'flux_quota_warn':
                counts['quota_warn'] += 1
            elif event_type == 'flux_quota_exhausted':
                counts['quota_exhausted'] += 1
            elif event_type == 'flux_expiry_warn':
                counts['expiry_warn'] += 1
            elif event_type == 'flux_expiry_expired':
                counts['expiry_expired'] += 1

        if daily_enabled:
            local_dt = dt.datetime.fromtimestamp(now_f, tz=_ALERT_TZ)
            today_str = local_dt.date().isoformat()
            if local_dt.hour == daily_hour:
                prev_daily = conn.execute(
                    "SELECT last_value FROM alert_states WHERE state_key='flux_daily'"
                ).fetchone()
                if not prev_daily or str(prev_daily['last_value'] or '') != today_str:
                    title, lines, extra = _build_daily_summary_lines(
                        nodes, routes, nodes_by_id, level_subjects, daily_totals, now_f,
                        syncing_ids=syncing_ids,
                    )
                    _upsert_state(
                        conn,
                        'flux_daily',
                        'sent',
                        last_value=today_str,
                        pending_since=None,
                        notified_at=now_ts,
                        now=now_ts,
                    )
                    dispatcher.enqueue(
                        event_type='flux_daily_summary',
                        rule_key='flux_daily',
                        node_id=None,
                        node_name='',
                        title=title,
                        lines=lines,
                        extra=extra,
                        at=now_ts,
                    )
                    counts['daily'] += 1

        return counts


def _should_fetch_daily_totals(conn: sqlite3.Connection, now_f: float) -> bool:
    cfg = load_alert_config(conn)
    rules = cfg.get('rules') if isinstance(cfg.get('rules'), dict) else {}
    if not (bool(cfg.get('enabled', True)) and bool(rules.get('flux_daily', True))):
        return False
    daily_hour = int(cfg.get('flux_daily_hour', 9))  # type: ignore[arg-type]
    local_dt = dt.datetime.fromtimestamp(now_f, tz=_ALERT_TZ)
    if local_dt.hour != daily_hour:
        return False
    today_str = local_dt.date().isoformat()
    row = conn.execute("SELECT last_value FROM alert_states WHERE state_key='flux_daily'").fetchone()
    return not (row and str(row['last_value'] or '') == today_str)


def evaluate_flux_alerts(
    conn_factory: Callable[[], sqlite3.Connection],
    dispatcher: AlertDispatcher,
    flux_bridge: Any,
    evaluator: FluxAlertEvaluator,
    *,
    orchestrator: Any = None,
    now: float | None = None,
    hold_sec: float = ROUTE_ALERT_HOLD_SEC,
) -> dict[str, int]:
    """Poll FluxLite over loopback (outside DB write lock) and evaluate forwarding alerts."""
    empty = {
        'route_down': 0,
        'route_recovery': 0,
        'quota_warn': 0,
        'quota_exhausted': 0,
        'expiry_warn': 0,
        'expiry_expired': 0,
        'daily': 0,
    }
    if flux_bridge is None or not getattr(flux_bridge, 'enabled', False):
        return empty
    now_f = time.time() if now is None else float(now)
    try:
        with conn_factory() as c:
            need_daily = _should_fetch_daily_totals(c, now_f)
    except Exception:
        logging.debug('Flux alert pre-check failed', exc_info=True)
        need_daily = False

    snapshot = flux_bridge.fetch_alert_snapshot(orchestrator=orchestrator, include_daily=need_daily)
    if snapshot is None:
        return empty

    with conn_factory() as c:
        c.execute('BEGIN IMMEDIATE')
        return evaluator.evaluate_snapshot(c, dispatcher, snapshot, now=now_f, hold_sec=hold_sec)
