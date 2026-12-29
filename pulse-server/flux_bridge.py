"""Private Pulse ↔ FluxLite bridge. No public serializers depend on this module."""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from http.client import HTTPException
from pathlib import Path
from typing import Any

LEGACY_FLUX_ALERTS_DISABLED_PAYLOAD: dict[str, object] = {
    'events': {
        'node_offline': False,
        'route_down': False,
        'quota': False,
        'expiry': False,
        'daily': False,
    },
    'daily_hour': 9,
    'excluded_nodes': {'node_offline': []},
}


class FluxBridgeError(Exception):
    """A transport failure or an explicit rejection by the forwarding engine."""

    def __init__(self, status: int, message: str, code: str = '') -> None:
        """Keep the HTTP status and structured deletion reason for the caller."""
        super().__init__(message)
        self.status = status
        self.message = message
        self.code = code


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never forward signed requests to a redirect target."""

    def redirect_request(self, req: urllib.request.Request, fp: object, code: int,
                         msg: str, headers: object, newurl: str) -> None:
        """Surface redirects as HTTP errors."""
        return None


class FluxBridgeClient:
    """Sign the exact request bytes and URI consumed by internal_bridge.go."""

    def __init__(self, base_url: str | None = None, secret: str | None = None,
                 public_url: str | None = None) -> None:
        """Allow explicit overrides, including an intentionally empty secret."""
        self.base_url = (os.environ.get('PULSE_FLUX_BRIDGE_URL', 'http://127.0.0.1:7800')
                         if base_url is None else base_url).rstrip('/')
        self.secret = os.environ.get('PULSE_FLUX_BRIDGE_SECRET', '') if secret is None else secret
        self.public_url = (os.environ.get('PULSE_FLUX_PUBLIC_URL', '')
                           if public_url is None else public_url).rstrip('/')
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
        self._lock = threading.Lock()
        self._internal_sso_lock = threading.Lock()
        self._internal_sso_token = ''
        self._internal_sso_expires_at = 0.0
        self._cache: tuple[float, dict] | None = None
        self.on_session_revoked: Any = None

    @property
    def enabled(self) -> bool:
        """Only a configured shared secret activates integration."""
        return bool(self.secret.strip())

    def _request_raw(self, method: str, path: str, payload: dict | None = None,
                     *, timeout: float = 3.0) -> object:
        """Send one signed request, translating failures into a stable error type."""
        if not self.enabled:
            raise FluxBridgeError(400, '转发引擎桥接未启用')
        try:
            body = (b'' if payload is None else
                    json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
            req = urllib.request.Request(self.base_url + '/api/internal' + path,
                                         data=body if payload is not None else None, method=method)
            ts = str(int(time.time()))
            body_hash = hashlib.sha256(body).hexdigest()
            canonical = f'{ts}\n{method.upper()}\n{req.selector}\n{body_hash}'.encode('utf-8')
            sig = hmac.new(self.secret.encode('utf-8'), canonical, hashlib.sha256).hexdigest()
            req.add_header('X-Pulse-Bridge-Ts', ts)
            req.add_header('X-Pulse-Bridge-Sig', sig)
            if payload is not None:
                req.add_header('Content-Type', 'application/json')
            try:
                with self._opener.open(req, timeout=timeout) as response:
                    return json.load(response)
            except urllib.error.HTTPError as exc:
                with exc:
                    try:
                        error = json.load(exc)
                    except ValueError:
                        error = {}
                if not isinstance(error, dict):
                    error = {}
                raise FluxBridgeError(exc.code, str(error.get('error') or exc.reason),
                                      str(error.get('code') or '')) from exc
        except (OSError, HTTPException, ValueError, RecursionError) as exc:
            raise FluxBridgeError(502, f'转发引擎暂不可用：{exc}') from exc

    def _request(self, method: str, path: str, payload: dict | None = None,
                 *, timeout: float = 3.0) -> dict:
        """Enforce the object contract for all endpoints except the audit stream."""
        result = self._request_raw(method, path, payload, timeout=timeout)
        if not isinstance(result, dict):
            raise FluxBridgeError(502, '转发引擎响应格式错误')
        return result

    def _public_json_raw(self, method: str, path: str, payload: dict | None = None,
                         *, session_token: str = '', timeout: float = 3.0) -> tuple[int, Any]:
        """Call a regular loopback forwarder API endpoint, preserving list or dict JSON."""
        body = (None if payload is None else
                json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
        req = urllib.request.Request(self.base_url + path, data=body, method=method)
        if payload is not None:
            req.add_header('Content-Type', 'application/json')
        if session_token:
            req.add_header('Cookie', f'fluxlite_session={session_token}')
        try:
            with self._opener.open(req, timeout=timeout) as resp:
                return resp.status, json.load(resp)
        except urllib.error.HTTPError as exc:
            with exc:
                try:
                    err = json.load(exc)
                except ValueError:
                    err = {}
            return exc.code, err
        except (OSError, HTTPException, ValueError) as exc:
            raise FluxBridgeError(502, f'转发引擎暂不可用：{exc}') from exc

    def _public_json(self, method: str, path: str, payload: dict | None = None,
                     *, session_token: str = '', timeout: float = 3.0) -> tuple[int, dict]:
        """Call a regular loopback forwarder API endpoint without HMAC headers."""
        status, data = self._public_json_raw(
            method, path, payload, session_token=session_token, timeout=timeout
        )
        return status, data if isinstance(data, dict) else {}

    def ensure_initialized(self, username: str = 'admin', password: str | None = None) -> bool:
        """Provision the initial forwarder operator account when its database is still empty."""
        if not self.enabled:
            return False
        status, info = self._public_json('GET', '/api/setup/status', timeout=2.5)
        if status != 200 or not info.get('setup_needed'):
            return status == 200
        uname = (username or '').strip()
        if len(uname) < 3:
            uname = 'admin'
        candidates: list[str] = []
        if isinstance(password, str) and len(password) >= 12 and password != uname:
            candidates.append(password)
        candidates.append(secrets.token_urlsafe(18))
        for cand in candidates:
            code, _ = self._public_json(
                'POST', '/api/setup', {'username': uname, 'password': cand}, timeout=5.0,
            )
            if code in (200, 201, 409):
                return True
        return False

    def sync_password(self, username: str, current_password: str, next_password: str,
                      *, session_token: str = '') -> bool:
        """Best-effort synchronize Web SSH unlock password when changed in Pulse console."""
        if not self.enabled or len(next_password) < 12:
            return False
        try:
            status, info = self._public_json('GET', '/api/setup/status', timeout=2.0)
            if status == 200 and info.get('setup_needed'):
                return self.ensure_initialized(username, next_password)
            tok = session_token
            if not tok:
                sso = self.issue_sso(fallback_username=username, fallback_password=next_password)
                tok = str(sso.get('token') or '')
            if not tok:
                return False
            code, _ = self._public_json(
                'POST', '/api/password',
                {'current': current_password, 'next': next_password},
                session_token=tok, timeout=4.0,
            )
            return code == 200
        except FluxBridgeError:
            return False

    def issue_sso(self, *, fallback_username: str = 'admin',
                  fallback_password: str | None = None) -> dict:
        """Issue a panel session, auto-initializing a fresh empty forwarder DB if needed."""
        try:
            return self._request('POST', '/sso/issue')
        except FluxBridgeError as exc:
            if exc.status == 404:
                if self.ensure_initialized(fallback_username, fallback_password):
                    return self._request('POST', '/sso/issue')
            raise

    def revoke_sso(self, token: str) -> None:
        """Revoke the panel session presented by the browser."""
        cb = self.on_session_revoked
        if callable(cb):
            try:
                cb(token)
            except Exception:
                pass
        self._request('POST', '/sso/revoke', {'token': token})

    def list_nodes(self, force_refresh: bool = False) -> dict:
        """Cache valid snapshots for two seconds. Never prune links on a failed fetch."""
        with self._lock:
            if not force_refresh and self._cache and time.monotonic() < self._cache[0]:
                return self._cache[1]
            try:
                data = self._request('GET', '/nodes')
                nodes = data.get('nodes')
                if not isinstance(nodes, list) or any(
                    not isinstance(n, dict) or type(n.get('id')) is not int or n['id'] <= 0
                    or not isinstance(n.get('name'), str) for n in nodes
                ):
                    raise FluxBridgeError(502, '转发引擎机器列表格式错误')
                result = {'online': True, 'nodes': nodes,
                          'public_url': self.public_url or data.get('public_url', '')}
            except FluxBridgeError as exc:
                self._cache = None
                return {'online': False, 'public_url': self.public_url, 'nodes': [], 'error': str(exc)}
            self._cache = (time.monotonic() + 2.0, result)
            return result

    def invalidate_cache(self) -> None:
        """Discard any snapshot taken before a mutation."""
        with self._lock:
            self._cache = None

    def _mutate(self, method: str, path: str, payload: dict | None = None,
                *, timeout: float = 3.0) -> dict:
        """Invalidate the list even when a mutation's acknowledgement is lost."""
        try:
            return self._request(method, path, payload, timeout=timeout)
        finally:
            self.invalidate_cache()

    def _with_origin(self, payload: dict) -> dict:
        return {'base_url': self.public_url, **payload} if self.public_url else payload

    def create_enroll_ticket(self, payload: dict) -> dict:
        """Issue a one-time command with the operator-configured external origin."""
        return self._mutate('POST', '/enroll/ticket', self._with_origin(payload), timeout=5.0)

    def create_auto_enroll_ticket(self, payload: dict) -> dict:
        return self.create_enroll_ticket({'auto_detect': True, **payload})

    def update_enroll_ticket(self, flux_token: str, payload: dict) -> dict:
        path = '/enroll/ticket/' + urllib.parse.quote(flux_token, safe='')
        return self._mutate('PUT', path, self._with_origin(payload), timeout=5.0)

    def get_enroll_ticket(self, flux_token: str) -> dict:
        path = '/enroll/ticket/' + urllib.parse.quote(flux_token, safe='')
        return self._request('GET', path, timeout=3.0)

    def create_node_ssh(self, payload: dict) -> dict:
        return self._mutate('POST', '/nodes', self._with_origin(payload), timeout=110.0)

    def update_node(self, flux_node_id: int, payload: dict) -> dict:
        return self._mutate('PUT', f'/nodes/{flux_node_id}', payload, timeout=10.0)

    def probe_node(self, flux_node_id: int) -> dict:
        return self._mutate('POST', f'/nodes/{flux_node_id}/probe', timeout=45.0)

    def install_realm(self, flux_node_id: int) -> dict:
        return self._mutate('POST', f'/nodes/{flux_node_id}/install-realm', timeout=45.0)

    def _get_internal_sso_token(self, *, force_refresh: bool = False) -> str:
        """Reuse one long-lived internal SSO session for background polling to avoid audit spam."""
        now = time.time()
        with self._internal_sso_lock:
            if (
                not force_refresh
                and self._internal_sso_token
                and (self._internal_sso_expires_at - now) > 600.0
            ):
                return self._internal_sso_token
            sso = self.issue_sso()
            tok = str(sso.get('token') or '')
            if not tok:
                raise FluxBridgeError(502, '转发引擎未返回有效会话令牌')
            raw_exp = sso.get('expires_at')
            raw_age = sso.get('max_age')
            if isinstance(raw_exp, (int, float)) and raw_exp > now:
                exp = float(raw_exp)
            elif isinstance(raw_age, (int, float)) and raw_age > 0:
                exp = now + float(raw_age)
            else:
                exp = now + 3600.0
            self._internal_sso_token = tok
            self._internal_sso_expires_at = exp
            return tok

    def revoke_internal_session(self) -> None:
        """Best-effort revoke the cached background polling SSO session on shutdown."""
        with self._internal_sso_lock:
            tok = self._internal_sso_token
            self._internal_sso_token = ''
            self._internal_sso_expires_at = 0.0
        if tok and self.enabled:
            try:
                self.revoke_sso(tok)
            except Exception:
                pass

    def _authed_json_raw(self, method: str, path: str, *, timeout: float = 3.0) -> tuple[int, Any]:
        tok = self._get_internal_sso_token()
        status, data = self._public_json_raw(method, path, session_token=tok, timeout=timeout)
        if status == 401:
            tok = self._get_internal_sso_token(force_refresh=True)
            status, data = self._public_json_raw(method, path, session_token=tok, timeout=timeout)
        return status, data

    def fetch_alert_snapshot(
        self,
        *,
        orchestrator: Any = None,
        include_daily: bool = False,
    ) -> dict[str, Any] | None:
        """Fetch live forwarder nodes/routes/quotas/sing-box snapshot for Pulse alert evaluation."""
        if not self.enabled:
            return None
        node_snap = self.list_nodes(force_refresh=True)
        if not node_snap.get('online'):
            return None
        nodes = node_snap.get('nodes') or []
        pre_del: set[int] = set()
        pre_sync: set[int] = set()
        if orchestrator is not None:
            try:
                d_ids, s_ids = orchestrator.filter_snapshots()
                pre_del, pre_sync = set(d_ids), set(s_ids)
            except Exception:
                pass
        try:
            st_r, raw_routes = self._authed_json_raw('GET', '/api/routes', timeout=4.0)
            if st_r != 200 or not isinstance(raw_routes, list):
                return None
            st_q, raw_quotas = self._authed_json_raw('GET', '/api/quotas', timeout=4.0)
            quotas = raw_quotas if (st_q == 200 and isinstance(raw_quotas, list)) else []
            st_u, raw_users = self._authed_json_raw('GET', '/api/singbox/users', timeout=4.0)
            singbox_users = raw_users if (st_u == 200 and isinstance(raw_users, list)) else []
            daily_totals: list[dict[str, Any]] = []
            if include_daily:
                st_d, raw_daily = self._authed_json_raw('GET', '/api/traffic/daily?days=2', timeout=4.0)
                if st_d == 200 and isinstance(raw_daily, list):
                    daily_totals = [d for d in raw_daily if isinstance(d, dict)]
        except FluxBridgeError:
            return None

        post_del: set[int] = set()
        post_sync: set[int] = set()
        if orchestrator is not None:
            try:
                d_ids, s_ids = orchestrator.filter_snapshots()
                post_del, post_sync = set(d_ids), set(s_ids)
            except Exception:
                pass
        del_ids = pre_del | post_del
        sync_ids = pre_sync | post_sync
        routes = [
            rt for rt in raw_routes
            if isinstance(rt, dict) and type(rt.get('id')) is int and int(rt['id']) not in del_ids
        ]
        quotas_clean = [
            q for q in quotas
            if isinstance(q, dict) and type(q.get('route_id')) is int and int(q['route_id']) not in del_ids
        ]
        return {
            'nodes': nodes,
            'routes': routes,
            'quotas': quotas_clean,
            'singbox_users': singbox_users,
            'daily_totals': daily_totals,
            'syncing_ids': sync_ids,
        }

    def disable_legacy_alerts(self) -> bool:
        """Force-disable all legacy forwarder notification events over the bridge."""
        if not self.enabled:
            return False
        try:
            self._mutate('PUT', '/alerts', LEGACY_FLUX_ALERTS_DISABLED_PAYLOAD, timeout=3.0)
            return True
        except FluxBridgeError:
            return False

    def list_audit(self, limit: int = 200) -> list[dict]:
        result = self._request_raw('GET', f'/audit?limit={int(limit)}')
        if not isinstance(result, list) or any(not isinstance(row, dict) for row in result):
            raise FluxBridgeError(502, '转发引擎审计日志格式错误')
        return result

    def create_reenroll_ticket(self, flux_node_id: int) -> dict:
        """Issue a replacement command for an existing machine."""
        return self._mutate('POST', f'/nodes/{flux_node_id}/reenroll', timeout=5.0)

    def install_agent(self, flux_node_id: int) -> dict:
        """Request the forwarding audit agent from FluxLite."""
        return self._mutate('POST', f'/nodes/{flux_node_id}/install-agent', timeout=25.0)

    def rename_node(self, flux_node_id: int, name: str) -> dict:
        """Synchronize a linked machine's display name."""
        return self._mutate('POST', f'/nodes/{flux_node_id}/rename', {'name': name})

    def reorder_nodes(self, flux_ids: list[int]) -> dict:
        """Let FluxLite append any unlinked machines in their existing order."""
        return self._mutate('PUT', '/nodes/order', {'ids': flux_ids})

    def delete_node(self, flux_node_id: int, *, force: bool = False,
                    auto_force_unreachable: bool = True) -> dict:
        """Include both deletion flags in the signed request URI."""
        query = f'force={int(force)}&auto_force_unreachable={int(auto_force_unreachable)}'
        return self._mutate('DELETE', f'/nodes/{flux_node_id}?{query}', timeout=25.0)


FLUX_LINK_SCHEMA = """
CREATE TABLE IF NOT EXISTS flux_node_links (
    pulse_node_id INTEGER PRIMARY KEY REFERENCES nodes(id) ON DELETE CASCADE,
    flux_node_id INTEGER NOT NULL UNIQUE,
    sync_name INTEGER NOT NULL DEFAULT 1,
    linked_at INTEGER NOT NULL
)
"""


def ensure_flux_bridge_schema(conn: sqlite3.Connection) -> None:
    """Keep manual unlinks from being undone by the next automatic refresh."""
    conn.execute(FLUX_LINK_SCHEMA)
    conn.execute('''CREATE TABLE IF NOT EXISTS flux_manual_unlinks (
        pulse_node_id INTEGER PRIMARY KEY REFERENCES nodes(id) ON DELETE CASCADE,
        flux_node_id INTEGER NOT NULL
    )''')
    conn.execute('''CREATE TABLE IF NOT EXISTS flux_pending_tickets (
        ticket_key TEXT PRIMARY KEY,
        flux_token TEXT NOT NULL,
        pulse_node_id INTEGER REFERENCES nodes(id) ON DELETE CASCADE,
        created_at INTEGER NOT NULL
    )''')
    # The SSH response and the probe callback may arrive in either order.
    conn.execute('''CREATE TABLE IF NOT EXISTS flux_ssh_deployments (
        ticket_key TEXT PRIMARY KEY,
        pulse_node_id INTEGER UNIQUE REFERENCES nodes(id) ON DELETE CASCADE,
        flux_node_id INTEGER UNIQUE,
        created_at INTEGER NOT NULL
    )''')


def _addresses(node: dict) -> set[str]:
    """Normalize literal addresses only, without DNS or fuzzy host matching."""
    values = [node.get(k) for k in ('public_ipv4', 'public_ipv6', 'host', 'ipv6_address', 'ipv6_entry')]
    if node.get('geo_json'):
        try:
            geo = json.loads(node['geo_json'])
        except (ValueError, TypeError):
            geo = None
        if isinstance(geo, dict):
            values.append(geo.get('ip'))
    ips = set()
    for value in values:
        if isinstance(value, str) and value:
            try:
                ips.add(str(ipaddress.ip_address(value.strip())))
            except ValueError:
                continue
    return ips


def _unique_keys(nodes: dict[int, dict], by_ip: bool) -> dict[str, int]:
    """Index values that identify exactly one currently unlinked node."""
    owners: dict[str, list[int]] = defaultdict(list)
    for node_id, node in nodes.items():
        keys = _addresses(node) if by_ip else {node['name'].strip().lower()}
        for key in keys:
            if key:
                owners[key].append(node_id)
    return {key: ids[0] for key, ids in owners.items() if len(ids) == 1}


def reconcile_flux_links(conn: sqlite3.Connection, flux_nodes: list[dict], *,
                         explicit_pairs: list[tuple[int, int]] | None = None,
                         online: bool = True) -> dict[int, int]:
    """Reconcile one authoritative snapshot inside the caller's transaction."""
    links = dict(conn.execute('SELECT pulse_node_id, flux_node_id FROM flux_node_links'))
    if not online:
        return links
    fields = ('id', 'name', 'public_ipv4', 'public_ipv6', 'geo_json')
    pulse = {row[0]: dict(zip(fields, row)) for row in conn.execute(
        'SELECT id, name, public_ipv4, public_ipv6, geo_json FROM nodes')}
    flux = {node['id']: node for node in flux_nodes}
    pairs = explicit_pairs or []
    if any(pid not in pulse or fid not in flux for pid, fid in pairs):
        raise ValueError('指定的探针或转发机器不存在')
    if len(dict(pairs)) != len(pairs) or len({fid for _, fid in pairs}) != len(pairs):
        raise ValueError('每台机器只能绑定一次')
    for pid, fid in links.items():
        if pid not in pulse or fid not in flux:
            conn.execute('DELETE FROM flux_node_links WHERE pulse_node_id=?', (pid,))
    now = int(time.time())
    for pid, fid in pairs:
        conn.execute('DELETE FROM flux_pending_tickets WHERE pulse_node_id=?', (pid,))
        conn.execute('DELETE FROM flux_manual_unlinks WHERE pulse_node_id=?', (pid,))
        conn.execute('INSERT OR REPLACE INTO flux_node_links(pulse_node_id,flux_node_id,linked_at) '
                     'VALUES (?,?,?)', (pid, fid, now))
    links = dict(conn.execute('SELECT pulse_node_id, flux_node_id FROM flux_node_links'))
    for pid, fid in links.items():
        pulse.pop(pid)
        flux.pop(fid)
    # Do not bind a waiting machine to an unrelated peer behind the same NAT.
    for (pid,) in conn.execute('SELECT pulse_node_id FROM flux_pending_tickets '
                               'UNION ALL SELECT pulse_node_id FROM flux_ssh_deployments'):
        pulse.pop(pid, None)
    for (fid,) in conn.execute('SELECT flux_node_id FROM flux_ssh_deployments'):
        flux.pop(fid, None)
    excluded = dict(conn.execute('SELECT pulse_node_id,flux_node_id FROM flux_manual_unlinks'))
    for by_ip in (True, False):
        left, right = _unique_keys(pulse, by_ip), _unique_keys(flux, by_ip)
        # Two different unique IPs can still point to conflicting dual-stack machines.
        candidates: dict[int, set[int]] = defaultdict(set)
        reverse: dict[int, set[int]] = defaultdict(set)
        for key in left.keys() & right.keys():
            pid, fid = left[key], right[key]
            candidates[pid].add(fid)
            reverse[fid].add(pid)
        for pid, ids in candidates.items():
            if len(ids) != 1:
                continue
            fid = next(iter(ids))
            if len(reverse[fid]) != 1 or excluded.get(pid) == fid:
                continue
            conn.execute('INSERT INTO flux_node_links(pulse_node_id,flux_node_id,linked_at) '
                         'VALUES (?,?,?)', (pid, fid, now))
            links[pid] = fid
            pulse.pop(pid)
            flux.pop(fid)
    return links


def build_unified_install_command(flux_cmd: str, pulse_cmd: str) -> str:
    """Start Pulse only after the forwarding installer reports success."""
    return f'{flux_cmd.strip()} && {pulse_cmd.strip()}'


def purge_legacy_flux_telegram(
    db_path: Path | str | None = None,
    *,
    forwarder_db: Path | str | None = None,
) -> dict[str, bool]:
    """Remove retired FluxLite Telegram credentials and silence legacy alerts in fluxlite.db."""
    result = {'found': False, 'telegram_cleared': False, 'alerts_disabled': False}
    cand: Path | None = None
    if forwarder_db:
        cand = Path(forwarder_db)
    else:
        explicit = os.environ.get('PULSE_FORWARDER_DB', '').strip()
        if explicit:
            cand = Path(explicit)
        elif db_path:
            raw_db = str(db_path).strip()
            if raw_db and raw_db != ':memory:':
                cand = Path(raw_db).parent / 'forwarder' / 'fluxlite.db'
    if cand is None:
        return result
    try:
        if not cand.is_file() or cand.is_symlink():
            return result
    except OSError:
        return result
    result['found'] = True
    payload = json.dumps(LEGACY_FLUX_ALERTS_DISABLED_PAYLOAD, ensure_ascii=False, separators=(',', ':'))
    conn: sqlite3.Connection | None = None
    try:
        conn = sqlite3.connect(str(cand), timeout=3.0, isolation_level=None)
        conn.execute('BEGIN IMMEDIATE')
        tables = {
            str(row[0])
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        if 'telegram_integration' in tables:
            cur = conn.execute('DELETE FROM telegram_integration')
            result['telegram_cleared'] = (cur.rowcount or 0) > 0
        if 'settings' in tables:
            cols = {
                str(row[1])
                for row in conn.execute('PRAGMA table_info(settings)').fetchall()
            }
            if {'key', 'value'}.issubset(cols):
                conn.execute(
                    "INSERT INTO settings(key, value) VALUES('alerts', ?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (payload,),
                )
                result['alerts_disabled'] = True
        conn.execute('COMMIT')
    except (sqlite3.Error, OSError):
        if conn is not None:
            try:
                conn.execute('ROLLBACK')
            except sqlite3.Error:
                pass
    finally:
        if conn is not None:
            try:
                conn.close()
            except sqlite3.Error:
                pass
    return result
