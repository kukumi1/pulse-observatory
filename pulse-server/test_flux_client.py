"""Exercise the private bridge wire format without a network connection."""

from __future__ import annotations

import io
import json
import unittest
from unittest.mock import patch

from flux_bridge import FluxBridgeClient, FluxBridgeError, LEGACY_FLUX_ALERTS_DISABLED_PAYLOAD


class FluxClientTests(unittest.TestCase):
    def setUp(self) -> None:
        self.origin = 'https://forward.example.test'
        self.client = FluxBridgeClient('http://localhost', 'test-secret', self.origin)

    def test_wire_contract_and_cache_invalidation(self) -> None:
        payload = {'name': '机器'}
        external = {'base_url': self.origin, **payload}
        cases = [
            (self.client.create_auto_enroll_ticket, (payload,), 'POST', '/enroll/ticket',
             {'auto_detect': True, **external}, 5),
            (self.client.update_enroll_ticket, ('a/b', payload), 'PUT', '/enroll/ticket/a%2Fb', external, 5),
            (self.client.get_enroll_ticket, ('a/b',), 'GET', '/enroll/ticket/a%2Fb', None, 3),
            (self.client.create_node_ssh, (payload,), 'POST', '/nodes', external, 110),
            (self.client.update_node, (12, payload), 'PUT', '/nodes/12', payload, 10),
            (self.client.probe_node, (12,), 'POST', '/nodes/12/probe', None, 45),
            (self.client.install_realm, (12,), 'POST', '/nodes/12/install-realm', None, 45),
            (self.client.list_audit, (), 'GET', '/audit?limit=200', None, 3),
            (self.client.list_audit, (7,), 'GET', '/audit?limit=7', None, 3),
        ]
        for call, args, method, path, body, timeout in cases:
            with self.subTest(method=method, path=path), patch.object(self.client._opener, 'open') as send:
                self.client.invalidate_cache()
                expected = [{'action': 'route.apply'}] if path.startswith('/audit') else {'ok': True}
                send.side_effect = [io.BytesIO(b'{"nodes":[]}'), io.BytesIO(json.dumps(expected).encode()),
                                    io.BytesIO(b'{"nodes":[]}')]
                self.assertTrue(self.client.list_nodes()['online'])
                self.assertEqual(call(*args), expected)
                request = send.call_args.args[0]
                self.assertEqual((request.method, request.selector), (method, '/api/internal' + path))
                self.assertEqual(json.loads(request.data) if request.data is not None else None, body)
                self.assertEqual(send.call_args.kwargs['timeout'], timeout)
                self.assertTrue(self.client.list_nodes()['online'])
                self.assertEqual(send.call_count, 2 if method == 'GET' else 3)
        self.assertEqual(payload, {'name': '机器'})

    def test_invalid_shapes_and_failed_mutation(self) -> None:
        with patch.object(self.client._opener, 'open') as send:
            send.side_effect = [io.BytesIO(b'{}'), io.BytesIO(b'[null]'),
                                io.BytesIO(b'{"nodes":[]}'), TimeoutError(), io.BytesIO(b'{"nodes":[]}')]
            for call in (self.client.list_audit, self.client.list_audit):
                with self.assertRaises(FluxBridgeError) as error:
                    call()
                self.assertEqual(error.exception.status, 502)
            self.assertTrue(self.client.list_nodes()['online'])
            with self.assertRaises(FluxBridgeError):
                self.client.probe_node(12)
            self.assertTrue(self.client.list_nodes()['online'])
            self.assertEqual(send.call_count, 5)

    def test_disable_legacy_alerts(self) -> None:
        with patch.object(self.client._opener, 'open', return_value=io.BytesIO(b'{}')) as send:
            self.assertTrue(self.client.disable_legacy_alerts())
            req = send.call_args.args[0]
            self.assertEqual((req.method, req.selector), ('PUT', '/api/internal/alerts'))
            self.assertEqual(json.loads(req.data), LEGACY_FLUX_ALERTS_DISABLED_PAYLOAD)
        with patch.object(self.client._opener, 'open', side_effect=TimeoutError()):
            self.assertFalse(self.client.disable_legacy_alerts())

    def test_no_configured_origin(self) -> None:
        client = FluxBridgeClient('http://localhost', 'test-secret', '')
        with patch.object(client._opener, 'open', return_value=io.BytesIO(b'{}')) as send:
            client.create_auto_enroll_ticket({'name': ''})
            self.assertEqual(json.loads(send.call_args.args[0].data), {'auto_detect': True, 'name': ''})
