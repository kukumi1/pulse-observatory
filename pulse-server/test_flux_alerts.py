#!/usr/bin/env python3
"""Unit and integration tests for FluxLite forwarding alerts routed via Pulse channels."""

from __future__ import annotations

import datetime as dt
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import tempfile
from threading import Lock, Thread
import time
import unittest

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from alerts import load_alert_config, save_alert_config, validate_alert_config  # noqa: E402
from flux_alerts import (  # noqa: E402
    FluxAlertEvaluator,
    evaluate_flux_alerts,
    evaluate_route_health,
)
from flux_bridge import FluxBridgeClient  # noqa: E402
from server import PulseServer  # noqa: E402


def _iso(ts: float) -> str:
    return dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


class _MockTelegramServer:
    def __init__(self) -> None:
        self.messages: list[dict[str, object]] = []
        self._lock = Lock()
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                length = int(self.headers.get('Content-Length') or 0)
                raw = self.rfile.read(length) if length > 0 else b'{}'
                body = json.loads(raw.decode('utf-8'))
                with parent._lock:
                    parent.messages.append({'path': self.path, 'body': body})
                out = json.dumps({'ok': True, 'result': {'message_id': len(parent.messages)}}).encode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(out)))
                self.end_headers()
                self.wfile.write(out)

            def log_message(self, fmt: str, *args: object) -> None:
                return

        self.httpd = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.base_url = f'http://127.0.0.1:{self.httpd.server_port}'
        self._th = Thread(target=self.httpd.serve_forever, daemon=True)
        self._th.start()

    def clear(self) -> None:
        with self._lock:
            self.messages.clear()

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


class _MockFluxUpstream:
    def __init__(self, secret: str) -> None:
        self.secret = secret
        self.lock = Lock()
        self.issue_calls = 0
        self.revoke_calls: list[str] = []
        self.daily_calls = 0
        self.active_token = ''
        self.force_401_once = False
        self.nodes: list[dict[str, object]] = []
        self.routes: list[dict[str, object]] = []
        self.quotas: list[dict[str, object]] = []
        self.singbox_users: list[dict[str, object]] = []
        self.daily_totals: list[dict[str, object]] = []
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def _reply(self, code: int, payload: object) -> None:
                raw = json.dumps(payload, ensure_ascii=False).encode('utf-8')
                self.send_response(code)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def _check_bridge(self, raw_body: bytes) -> bool:
                ts = self.headers.get('X-Pulse-Bridge-Ts') or ''
                sig = self.headers.get('X-Pulse-Bridge-Sig') or ''
                digest = hashlib.sha256(raw_body).hexdigest()
                canonical = f'{ts}\n{self.command}\n{self.path}\n{digest}'.encode('utf-8')
                expect = hmac.new(parent.secret.encode('utf-8'), canonical, hashlib.sha256).hexdigest()
                return hmac.compare_digest(sig, expect)

            def _check_session(self) -> bool:
                cookie = self.headers.get('Cookie') or ''
                with parent.lock:
                    if parent.force_401_once:
                        parent.force_401_once = False
                        return False
                    return bool(parent.active_token) and f'fluxlite_session={parent.active_token}' in cookie

            def do_POST(self) -> None:
                length = int(self.headers.get('Content-Length') or 0)
                raw = self.rfile.read(length) if length > 0 else b''
                if not self._check_bridge(raw):
                    return self._reply(401, {'error': 'bad bridge sig'})
                if self.path == '/api/internal/sso/issue':
                    with parent.lock:
                        parent.issue_calls += 1
                        parent.active_token = f'tok-{parent.issue_calls}'
                        tok = parent.active_token
                    return self._reply(200, {'token': tok, 'username': 'admin', 'expires_at': int(time.time()) + 43200})
                if self.path == '/api/internal/sso/revoke':
                    body = json.loads(raw.decode('utf-8') or '{}')
                    tok = str(body.get('token') or '')
                    with parent.lock:
                        parent.revoke_calls.append(tok)
                        if tok == parent.active_token:
                            parent.active_token = ''
                    return self._reply(200, {'ok': True})
                return self._reply(404, {'error': 'not found'})

            def do_GET(self) -> None:
                if self.path == '/api/internal/nodes':
                    if not self._check_bridge(b''):
                        return self._reply(401, {'error': 'bad bridge sig'})
                    with parent.lock:
                        return self._reply(200, {'nodes': list(parent.nodes), 'public_url': ''})
                if not self._check_session():
                    return self._reply(401, {'error': 'unauthorized'})
                with parent.lock:
                    if self.path == '/api/routes':
                        return self._reply(200, list(parent.routes))
                    if self.path == '/api/quotas':
                        return self._reply(200, list(parent.quotas))
                    if self.path == '/api/singbox/users':
                        return self._reply(200, list(parent.singbox_users))
                    if self.path.startswith('/api/traffic/daily'):
                        parent.daily_calls += 1
                        return self._reply(200, list(parent.daily_totals))
                return self._reply(404, {'error': 'not found'})

            def log_message(self, fmt: str, *args: object) -> None:
                return

        self.httpd = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.base_url = f'http://127.0.0.1:{self.httpd.server_port}'
        self._th = Thread(target=self.httpd.serve_forever, daemon=True)
        self._th.start()

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


class FluxAlertsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / 'pulse.sqlite3'
        self.tg = _MockTelegramServer()
        self.secret = 'test-flux-bridge-secret-1234'
        self.upstream = _MockFluxUpstream(self.secret)
        self.bridge = FluxBridgeClient(base_url=self.upstream.base_url, secret=self.secret)
        self.srv = PulseServer(
            ('127.0.0.1', 0),
            str(self.db_path),
            public_url='http://127.0.0.1',
            telegram_api_base=self.tg.base_url,
            flux_bridge=self.bridge,
            auto_seed_cn=False,
        )
        self.srv.alert_dispatcher.start()
        self._configure_telegram()

    def tearDown(self) -> None:
        self.srv.server_close()
        self.upstream.close()
        self.tg.close()
        self.tmp.cleanup()

    def _configure_telegram(self, extra: dict[str, object] | None = None) -> None:
        bot_tok = '123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi'
        body: dict[str, object] = {
            'enabled': True,
            'telegram': {'enabled': True, 'bot_token': bot_tok, 'chat_id': '100010001'},
            'rules': {
                'node_offline': True,
                'expiry': True,
                'traffic': True,
                'block': True,
                'route': True,
                'flux_route': True,
                'flux_quota': True,
                'flux_expiry': True,
                'flux_daily': True,
            },
            'flux_daily_hour': 9,
        }
        if extra:
            body.update(extra)
        with self.srv.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            cur = load_alert_config(c)
            nxt = validate_alert_config(body, cur, allow_loopback=True)
            save_alert_config(c, nxt)

    def _create_linked_node(self, name: str, flux_node_id: int) -> int:
        now = int(time.time())
        with self.srv.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            cur = c.execute(
                'INSERT INTO nodes(name,provider,location,specs,price,group_name) VALUES(?,?,?,?,?,?)',
                (name, 'TestISP', 'HK', '1C 1G', '$3/月', 'Prod'),
            )
            pid = int(cur.lastrowid)
            c.execute(
                'INSERT INTO flux_node_links(pulse_node_id,flux_node_id,sync_name,linked_at) VALUES(?,?,1,?)',
                (pid, flux_node_id, now),
            )
            return pid

    def test_evaluate_route_health_semantics(self) -> None:
        now = 1_760_000_000.0
        fresh = _iso(now - 10)
        stale = _iso(now - 240)
        nodes = {
            1: {'id': 1, 'name': 'HK-Entry', 'status': 'online'},
            2: {'id': 2, 'name': 'JP-Exit', 'status': 'online'},
            3: {'id': 3, 'name': 'US-Off', 'status': 'offline'},
        }

        ok_route = {
            'id': 10,
            'name': 'HK-JP',
            'target': '198.51.100.10:443',
            'enabled': True,
            'hops': [
                {'hop_order': 0, 'node_id': 1, 'running': True, 'checked_at': fresh, 'reachable': True, 'reach_at': fresh},
                {'hop_order': 1, 'node_id': 2, 'running': True, 'checked_at': fresh, 'reachable': True, 'reach_at': fresh},
            ],
        }
        self.assertEqual(evaluate_route_health(ok_route, nodes, now), ('ok', []))
        self.assertEqual(evaluate_route_health(ok_route, nodes, now, syncing_ids={10}), ('unknown', []))

        # Offline machine yields unknown rather than duplicate route outage.
        off_route = {**ok_route, 'hops': [{'hop_order': 0, 'node_id': 3, 'running': False, 'checked_at': fresh}]}
        self.assertEqual(evaluate_route_health(off_route, nodes, now), ('unknown', []))

        # Stale check sample yields unknown.
        stale_route = {
            **ok_route,
            'hops': [{'hop_order': 0, 'node_id': 1, 'running': True, 'checked_at': stale, 'reachable': True, 'reach_at': stale}],
        }
        self.assertEqual(evaluate_route_health(stale_route, nodes, now), ('unknown', []))

        # Unreachable next hop suppressed when next hop relay itself is down.
        next_down = {
            **ok_route,
            'hops': [
                {'hop_order': 0, 'node_id': 1, 'running': True, 'checked_at': fresh, 'reachable': False, 'reach_at': fresh},
                {'hop_order': 1, 'node_id': 2, 'running': False, 'checked_at': fresh, 'reachable': False, 'reach_at': fresh},
            ],
        }
        st, reasons = evaluate_route_health(next_down, nodes, now)
        self.assertEqual(st, 'failing')
        self.assertTrue(any('JP-Exit 上的转发进程没在运行' in r for r in reasons))
        self.assertFalse(any('连不上下一跳' in r for r in reasons))

        # Final hop cannot reach landing target.
        landing_fail = {
            **ok_route,
            'hops': [
                {'hop_order': 0, 'node_id': 1, 'running': True, 'checked_at': fresh, 'reachable': True, 'reach_at': fresh},
                {'hop_order': 1, 'node_id': 2, 'running': True, 'checked_at': fresh, 'reachable': False, 'reach_at': fresh},
            ],
        }
        st2, reasons2 = evaluate_route_health(landing_fail, nodes, now)
        self.assertEqual(st2, 'failing')
        self.assertEqual(reasons2, ['JP-Exit 连不上落地 198.51.100.10:443'])

    def test_route_debounce_recovery_and_multihop_node_scoping(self) -> None:
        pid_a = self._create_linked_node('Node-A', 101)
        pid_b = self._create_linked_node('Node-B', 102)
        pid_c = self._create_linked_node('Node-C', 103)

        evaluator = FluxAlertEvaluator()
        t0 = 1_760_100_000.0

        def make_snap(ts: float, r1_ok: bool, r2_ok: bool) -> dict[str, object]:
            f = _iso(ts - 5)
            return {
                'nodes': [
                    {'id': 101, 'name': 'Node-A', 'status': 'online'},
                    {'id': 102, 'name': 'Node-B', 'status': 'online'},
                    {'id': 103, 'name': 'Node-C', 'status': 'online'},
                ],
                'routes': [
                    {
                        'id': 1,
                        'name': 'R1-AB',
                        'target': '198.51.100.1:443',
                        'enabled': True,
                        'hops': [
                            {'hop_order': 0, 'node_id': 101, 'running': True, 'checked_at': f, 'reachable': True, 'reach_at': f},
                            {'hop_order': 1, 'node_id': 102, 'running': r1_ok, 'checked_at': f, 'reachable': r1_ok, 'reach_at': f},
                        ],
                    },
                    {
                        'id': 2,
                        'name': 'R2-C',
                        'target': '198.51.100.2:443',
                        'enabled': True,
                        'hops': [
                            {'hop_order': 0, 'node_id': 103, 'running': r2_ok, 'checked_at': f, 'reachable': r2_ok, 'reach_at': f},
                        ],
                    },
                ],
                'quotas': [],
                'singbox_users': [],
                'daily_totals': [],
                'syncing_ids': set(),
            }

        # Scope flux_route to include ONLY Node-B -> R1-AB (A->B) matches, R2-C does not.
        self._configure_telegram({'rule_scopes': {'flux_route': {'mode': 'include', 'node_ids': [pid_b]}}})

        # Pass 1: priming (silent)
        with self.srv.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            res0 = evaluator.evaluate_snapshot(c, self.srv.alert_dispatcher, make_snap(t0, True, True), now=t0)
        self.assertEqual(res0['route_down'], 0)

        # Pass 2: both fail at t0+10 (pending starts, hold=30s not met yet)
        with self.srv.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            res1 = evaluator.evaluate_snapshot(c, self.srv.alert_dispatcher, make_snap(t0 + 10, False, False), now=t0 + 10)
        self.assertEqual(res1['route_down'], 0)

        # Pass 3: t0+25 (15s < 30s, still holding)
        with self.srv.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            res2 = evaluator.evaluate_snapshot(c, self.srv.alert_dispatcher, make_snap(t0 + 25, False, False), now=t0 + 25)
        self.assertEqual(res2['route_down'], 0)

        # Pass 4: t0+45 (35s >= 30s -> only R1-AB fires due to include=[pid_b])
        with self.srv.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            res3 = evaluator.evaluate_snapshot(c, self.srv.alert_dispatcher, make_snap(t0 + 45, False, False), now=t0 + 45)
        self.assertEqual(res3['route_down'], 1)
        self.srv.alert_dispatcher.flush()
        self.assertEqual(len(self.tg.messages), 1)
        txt = str(self.tg.messages[0]['body']['text'])  # type: ignore[index]
        self.assertIn('转发链路失效 · R1-AB', txt)
        self.assertIn('Node-B 上的转发进程没在运行', txt)

        # Switch to exclude=[pid_b]: both recover; now R1-AB is muted, R2-C fires recovery!
        self.tg.clear()
        self._configure_telegram({'rule_scopes': {'flux_route': {'mode': 'exclude', 'node_ids': [pid_b]}}})
        with self.srv.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            evaluator.evaluate_snapshot(c, self.srv.alert_dispatcher, make_snap(t0 + 100, True, True), now=t0 + 100)
        with self.srv.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            res_rec = evaluator.evaluate_snapshot(c, self.srv.alert_dispatcher, make_snap(t0 + 135, True, True), now=t0 + 135)
        self.assertEqual(res_rec['route_recovery'], 1)
        self.srv.alert_dispatcher.flush()
        self.assertEqual(len(self.tg.messages), 1)
        rec_txt = str(self.tg.messages[0]['body']['text'])  # type: ignore[index]
        self.assertIn('转发链路已恢复 · R2-C', rec_txt)
        self.assertNotIn('R1-AB', rec_txt)

        # Verify pid_a and pid_c references unused lint-clean
        self.assertNotEqual(pid_a, pid_c)

    def test_quota_expiry_and_daily_summary(self) -> None:
        pid_a = self._create_linked_node('HK-Node', 201)
        pid_b = self._create_linked_node('JP-Node', 202)
        evaluator = FluxAlertEvaluator()

        # 2026-12-20 09:10:00 UTC+8 -> daily_hour=9 matches!
        local_9am = dt.datetime(2026, 12, 20, 9, 10, 0, tzinfo=dt.timezone(dt.timedelta(hours=8)))
        t0 = local_9am.timestamp()
        exp_soon = _iso(t0 + 48 * 3600)
        exp_far = _iso(t0 + 10 * 86400)

        self._configure_telegram({
            'rule_scopes': {
                'flux_quota': {'mode': 'include', 'node_ids': [pid_a]},
                'flux_expiry': {'mode': 'exclude', 'node_ids': [pid_b]},
            },
            'flux_daily_hour': 9,
        })

        base_snap = {
            'nodes': [
                {'id': 201, 'name': 'HK-Node', 'status': 'online'},
                {'id': 202, 'name': 'JP-Node', 'status': 'offline'},
            ],
            'routes': [
                {
                    'id': 11,
                    'name': 'HK-Relay',
                    'target': '198.51.100.11:443',
                    'enabled': True,
                    'quota_bytes': 1000,
                    'quota_paused_at': None,
                    'hops': [{'hop_order': 0, 'node_id': 201, 'running': True, 'checked_at': _iso(t0 - 5)}],
                },
            ],
            'quotas': [{'route_id': 11, 'period_start': '2026-12-01', 'used_bytes': 500, 'measured': True}],
            'singbox_users': [
                {
                    'id': 301,
                    'node_id': 201,
                    'name': 'sb-hk',
                    'enabled': True,
                    'status': 'running',
                    'base_quota_bytes': 1000,
                    'top_up_bytes': 0,
                    'used_in': 200,
                    'used_out': 200,
                    'expires_at': exp_far,
                },
                {
                    'id': 302,
                    'node_id': 202,
                    'name': 'sb-jp-muted',
                    'enabled': True,
                    'status': 'running',
                    'base_quota_bytes': 1000,
                    'top_up_bytes': 0,
                    'used_in': 100,
                    'used_out': 100,
                    'expires_at': exp_far,
                },
                {
                    'id': 303,
                    'node_id': 201,
                    'name': 'sb-never-expire',
                    'enabled': True,
                    'status': 'running',
                    'base_quota_bytes': 0,
                    'top_up_bytes': 0,
                    'used_in': 0,
                    'used_out': 0,
                    'expires_at': '0001-01-01T00:00:00Z',
                },
            ],
            'daily_totals': [{'day': '2026-12-19', 'bytes_in': 1024 * 1024 * 50, 'bytes_out': 1024 * 1024 * 120, 'counted': True}],
            'syncing_ids': [],
        }

        # Prime at 08:30 (not daily_hour=9 yet)
        t_prime = (local_9am - dt.timedelta(minutes=40)).timestamp()
        with self.srv.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            res0 = evaluator.evaluate_snapshot(c, self.srv.alert_dispatcher, base_snap, now=t_prime)
        self.assertEqual(sum(res0.values()), 0)

        # Escalate at 09:10: route hits 92%, sb-hk hits 100% + expires in 48h, sb-jp-muted hits 95% + expires in 48h (filtered out!)
        snap2 = json.loads(json.dumps(base_snap))
        snap2['quotas'][0]['used_bytes'] = 920
        snap2['singbox_users'][0]['used_in'] = 600
        snap2['singbox_users'][0]['used_out'] = 400
        snap2['singbox_users'][0]['expires_at'] = exp_soon
        snap2['singbox_users'][1]['used_in'] = 500
        snap2['singbox_users'][1]['used_out'] = 450
        snap2['singbox_users'][1]['expires_at'] = exp_soon

        with self.srv.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            res1 = evaluator.evaluate_snapshot(c, self.srv.alert_dispatcher, snap2, now=t0)
        self.assertEqual(res1['quota_warn'], 1)       # HK-Relay 92%
        self.assertEqual(res1['quota_exhausted'], 1)  # sb-hk 100%; sb-jp-muted excluded by include=[pid_a]
        self.assertEqual(res1['expiry_warn'], 1)      # sb-hk 48h; sb-jp-muted excluded by exclude=[pid_b]; zero-time ignored
        self.assertEqual(res1['daily'], 1)            # 09:10 daily summary sent once

        # Second pass same day at 09:15 must NOT resend daily summary
        with self.srv.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            res2 = evaluator.evaluate_snapshot(c, self.srv.alert_dispatcher, snap2, now=t0 + 300)
        self.assertEqual(res2['daily'], 0)

        self.srv.alert_dispatcher.flush()
        texts = [str(m['body']['text']) for m in self.tg.messages]  # type: ignore[index]
        joined = '\n---\n'.join(texts)
        self.assertIn('转发链路流量预警 · HK-Relay', joined)
        self.assertIn('代理节点流量已耗尽 · sb-hk（HK-Node）', joined)
        self.assertIn('代理节点即将到期 · sb-hk（HK-Node）', joined)
        self.assertNotIn('sb-jp-muted', joined)
        self.assertIn('转发每日汇总 · 12-20', joined)
        self.assertIn('昨日流量', joined)
        self.assertIn('<blockquote>', joined)
        self.assertNotIn('打开心率跳动公开面板', joined)

    def test_bridge_snapshot_reuses_sso_and_recovers_on_401(self) -> None:
        now = time.time()
        fresh = _iso(now - 5)
        self.upstream.nodes = [{'id': 1, 'name': 'Entry', 'status': 'online'}]
        self.upstream.routes = [{
            'id': 5,
            'name': 'Live-Route',
            'target': '198.51.100.5:443',
            'enabled': True,
            'hops': [{'hop_order': 0, 'node_id': 1, 'running': True, 'checked_at': fresh, 'reachable': True, 'reach_at': fresh}],
        }]
        self.upstream.quotas = []
        self.upstream.singbox_users = []

        evaluator = FluxAlertEvaluator()
        # Two consecutive polls reuse the single cached SSO token (issue_calls stays 1).
        evaluate_flux_alerts(self.srv.connection, self.srv.alert_dispatcher, self.bridge, evaluator, now=now)
        evaluate_flux_alerts(self.srv.connection, self.srv.alert_dispatcher, self.bridge, evaluator, now=now + 15)
        self.assertEqual(self.upstream.issue_calls, 1)
        self.assertEqual(self.upstream.daily_calls, 0)

        # Simulate upstream 401 expiry -> bridge re-issues SSO automatically once.
        self.upstream.force_401_once = True
        self.upstream.routes[0]['hops'][0]['running'] = False
        evaluate_flux_alerts(self.srv.connection, self.srv.alert_dispatcher, self.bridge, evaluator, now=now + 30)
        self.assertEqual(self.upstream.issue_calls, 2)

        # Hold satisfied at now+65 -> route_down delivered through Pulse Telegram channel!
        res = evaluate_flux_alerts(self.srv.connection, self.srv.alert_dispatcher, self.bridge, evaluator, now=now + 65)
        self.assertEqual(res['route_down'], 1)
        self.srv.alert_dispatcher.flush()
        self.assertEqual(len(self.tg.messages), 1)
        self.assertIn('转发链路失效 · Live-Route', str(self.tg.messages[0]['body']['text']))  # type: ignore[index]

        # Shutdown revokes the cached internal session cleanly.
        self.bridge.revoke_internal_session()
        self.assertEqual(self.upstream.revoke_calls, ['tok-2'])


if __name__ == '__main__':
    unittest.main()
