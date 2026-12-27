import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
import urllib.request

from unittest.mock import patch

import agent
from ipquality_source import (
    IPQ_API_KEY_NAMES,
    mask_ipq_config,
    normalize_ipquality,
    validate_and_merge_ipq_config,
)
from server import PulseServer


class TestQuality(unittest.TestCase):
    def test_public_schema(self):
        raw = {
            'Head': {'Time': '2026-01-15 09:31:25 UTC', 'Version': 'v2026-01-15', 'IP': '8.8.*.*', 'Command': 'SENTINEL'},
            'Info': {'ASN': 'AS3462', 'Organization': 'Example Network', 'Region': {'Code': 'TW'}, 'Map': 'https://example.test/private'},
            'Score': {'IP2LOCATION': '0', 'ipapi': '0.47%', 'DBIP': 'null', 'private': 'SENTINEL'},
            'Factor': {'Proxy': {'IPinfo': False, 'ipapi': None}},
            'Media': {'Netflix': {'Status': 'Yes', 'Region': 'TW'}},
            'Mail': {'Port25': False, 'DNSBlacklist': {'Total': 439, 'Blacklisted': 0}},
        }
        r = normalize_ipquality(raw, 'ipv4')
        blob = json.dumps(r)
        self.assertEqual(r['source'], 'IPQuality')
        self.assertEqual(r['info']['asn'], 3462)
        self.assertEqual(r['scores']['IP2LOCATION']['value'], 0)
        self.assertEqual(r['scores']['ipapi'], {'value': 0.47, 'unit': '%'})
        self.assertIsNone(r['scores']['DBIP'])
        self.assertIs(r['factors']['Proxy']['IPinfo'], False)
        self.assertIs(r['mail']['Port25'], False)
        self.assertEqual(r['dns_blacklist']['Blacklisted'], 0)
        for x in ('SENTINEL', 'example.test', '8.8.*.*'):
            self.assertNotIn(x, blob)
        with self.assertRaises(ValueError):
            normalize_ipquality(raw, 'ipv6')
        raw['Head'].update(IP='2001:db8::1', Time='2026-01-15T09:31:25Z')
        self.assertEqual(normalize_ipquality(raw, 'ipv6')['family'], 'ipv6')
        raw['Head']['Time'] = '2026-01-15 09:31:25'
        with self.assertRaises(ValueError):
            normalize_ipquality(raw, 'ipv6')

    def test_pulse_agent_extended_schema(self):
        raw = {
            'Head': {'Source': 'PulseAgent', 'Time': '2026-12-08T04:50:00Z', 'Version': 'PulseAgent-1.8.0'},
            'Info': {
                'ASN': 'AS402629',
                'Organization': 'TAIPEI101 NETWORK LLC',
                'Region': {'Code': 'US'},
                'RegisteredRegion': {'Code': 'US'},
                'City': {'Name': 'El Segundo'},
                'Type': 'Hosting',
            },
            'Type': {'Usage': {'IPinfo': 'Hosting', 'ProxyCheck': 'Hosting', 'IPQS': 'Premium required.'}, 'Company': {'IPinfo': 'ISP'}},
            'Score': {'SCAMALYTICS': 0, 'ProxyCheck': 12},
            'Factor': {
                'Proxy': {'IPinfo': False, 'SCAMALYTICS': False},
                'Server': {'IPinfo': True, 'SCAMALYTICS': False},
                'CountryCode': {'IPinfo': 'US', 'DBIP': 'US'},
            },
            'Geo': {
                'IPinfo': {'Country': 'US', 'City': 'El Segundo'},
                'DBIP': {'Country': 'US', 'City': 'Charlotte'},
                'IP2LOCATION': {'Country': 'US', 'City': '1.2.3.4'},
            },
            'Media': {
                'Netflix': {'Status': 'OriginalsOnly', 'Region': 'US', 'Type': 'Native'},
                'ChatGPT': {'Status': 'Yes', 'Region': 'US', 'Type': 'Native'},
                'GoogleSearch': {'Status': 'NoCaptcha'},
            },
            'LocalMedia': {
                'Hulu': {'Name': 'Hulu', 'Status': 'Yes', 'Region': 'US'},
                'Evil': {'Name': 'Bad', 'Status': 'Yes'},
            },
            'Platform': {
                'Apple': 'US',
                'Steam': 'USD',
                'NetflixCDN': '洛杉矶 LAX',
                'Bing': 'https://evil.example/ip',
            },
            'Mail': {'Port25': False, 'DNSBlacklist': {'Total': 64, 'Clean': 62, 'Marked': 0, 'Blacklisted': 0}},
        }
        norm = normalize_ipquality(raw, 'ipv4')
        blob = json.dumps(norm, ensure_ascii=False)
        self.assertEqual(norm['source'], 'PulseAgent')
        self.assertEqual(norm['scores']['SCAMALYTICS']['value'], 0)
        self.assertEqual(norm['scores']['ProxyCheck']['value'], 12)
        self.assertEqual(norm['media']['GoogleSearch']['status'], 'NoCaptcha')
        self.assertIn('Hulu', norm['local_media'])
        self.assertNotIn('Evil', norm['local_media'])
        self.assertEqual(norm['platform_regions']['Steam'], 'USD')
        self.assertEqual(norm['platform_regions']['NetflixCDN'], '洛杉矶 LAX')
        self.assertNotIn('Bing', norm['platform_regions'])
        self.assertEqual(norm['geo_sources']['IPinfo'], {'country': 'US', 'city': 'El Segundo'})
        self.assertNotIn('IPQS', norm['usage_types'])
        self.assertIsNone(norm['geo_sources']['IP2LOCATION']['city'])
        self.assertNotIn('1.2.3.4', blob)
        self.assertNotIn('evil.example', blob)

    def test_agent_helpers(self):
        sample_html = (
            '<pre>{"score":"14","risk":"low","is_blacklisted_external": false}</pre>'
            '<tr><th>Anonymizing VPN</th><td><div class="risk no">No</div></td></tr>'
            '<tr><th>Server</th><td><div class="risk yes">Yes</div></td></tr>'
            '<tr><th>Country Code</th><td>US</td></tr>'
            '<tr><th>City</th><td>Los Angeles</td></tr>'
        )
        parsed = agent._ipq_parse_scamalytics(sample_html)
        self.assertEqual(parsed['score'], 14)
        self.assertIs(parsed['factors']['VPN'], False)
        self.assertIs(parsed['factors']['Server'], True)
        self.assertIs(parsed['factors']['Abuser'], False)
        self.assertEqual(parsed['country'], 'US')
        self.assertEqual(parsed['city'], 'Los Angeles')
        self.assertEqual(agent._ipq_reverse_for_dnsbl('1.2.3.4', 'ipv4'), '4.3.2.1')
        self.assertEqual(
            agent._ipq_reverse_for_dnsbl('2001:db8::1', 'ipv6'),
            '1.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.0.8.b.d.0.1.0.0.2',
        )
        self.assertEqual(agent._ipq_norm_type('datacenter'), 'Hosting')
        self.assertEqual(agent._ipq_norm_type('Fixed Line ISP'), 'ISP')
        self.assertIsNone(agent._ipq_norm_type('Premium required.'))
        self.assertIsNone(agent._ipq_norm_type('Data unavailable'))
        self.assertIsNone(agent._ipq_clean_text('192.0.2.1'))
        self.assertIsNone(agent._ipq_clean_text('2001:db8::1'))
        # DNS A-record parser distinguishes 127.0.0.2 (listed) from 127.255.255.254 (rate-limited)
        q = b'\x01a\x04test\x00\x00\x01\x00\x01'
        pkt_listed = b'\x12\x34\x81\x80\x00\x01\x00\x01\x00\x00\x00\x00' + q + b'\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04\x7f\x00\x00\x02'
        pkt_limit = b'\x12\x34\x81\x80\x00\x01\x00\x01\x00\x00\x00\x00' + q + b'\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04\x7f\xff\xff\xfe'
        self.assertEqual(agent._ipq_parse_dns_a_answers(pkt_listed), [(127, 0, 0, 2)])
        self.assertEqual(agent._ipq_parse_dns_a_answers(pkt_limit), [(127, 255, 255, 254)])

    def test_agent_upload_and_admin_trigger_flow(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / 'pulse.sqlite3'
            admin_key = 'A' * 43
            srv = PulseServer(('127.0.0.1', 0), db, admin_key, 'http://127.0.0.1', auto_seed_cn=False)
            base = f'http://127.0.0.1:{srv.server_port}'
            srv.public_url = base
            t = threading.Thread(target=srv.serve_forever, daemon=True)
            t.start()
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            try:
                def call(path, data=None, headers=None):
                    hdr = {'Origin': base}
                    if headers:
                        hdr.update(headers)
                    raw = None
                    if data is not None:
                        raw = json.dumps(data).encode('utf-8')
                        hdr['Content-Type'] = 'application/json'
                    req = urllib.request.Request(base + path, data=raw, headers=hdr)
                    with opener.open(req, timeout=5) as resp:
                        return resp.status, dict(resp.headers), json.loads(resp.read().decode('utf-8'))

                _, hdrs, _ = call('/api/admin/session', {'username': 'admin', 'password': admin_key})
                cookie = hdrs['Set-Cookie'].split(';', 1)[0]
                _, _, created = call('/api/admin/nodes', {'name': 'node-ipq', 'location': '美国'}, {'Cookie': cookie})
                nid = created['id']
                _, _, enr = call(f'/api/admin/nodes/{nid}/enrollment', {}, {'Cookie': cookie})
                _, _, enrolled = call('/api/agent/enroll', {'token': enr['token'], 'hostname': 'vps-1'})
                agent_tok = enrolled['token']
                _, _, hb1 = call('/api/agent/heartbeat', {'hostname': 'vps-1'}, {'Authorization': f'Bearer {agent_tok}'})
                self.assertIn('ipquality_config', hb1)
                self.assertEqual(hb1['ipquality_config']['trigger_at'], 0)

                _, _, trig = call(f'/api/admin/nodes/{nid}/ipquality/trigger', {}, {'Cookie': cookie})
                self.assertTrue(trig['ok'])
                _, _, hb2 = call('/api/agent/heartbeat', {'hostname': 'vps-1'}, {'Authorization': f'Bearer {agent_tok}'})
                self.assertEqual(hb2['ipquality_config']['trigger_at'], trig['trigger_at'])

                call(f'/api/admin/nodes/{nid}/publish', {'published': True}, {'Cookie': cookie})
                now_iso = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
                report = {
                    'Head': {'Source': 'PulseAgent', 'Time': now_iso, 'Version': 'PulseAgent-1.8.0'},
                    'Info': {'ASN': 'AS402629', 'Organization': 'TestNet', 'Region': {'Code': 'US'}, 'RegisteredRegion': {'Code': 'US'}},
                    'Score': {'SCAMALYTICS': 0},
                    'Factor': {'Proxy': {'IPinfo': False}, 'Server': {'IPinfo': True}},
                    'Geo': {'IPinfo': {'Country': 'US', 'City': 'Los Angeles'}},
                    'Media': {'Netflix': {'Status': 'Yes', 'Region': 'US', 'Type': 'Native'}},
                    'Platform': {'Apple': 'US', 'Steam': 'USD'},
                    'Mail': {'Port25': False, 'DNSBlacklist': {'Total': 64, 'Clean': 64, 'Marked': 0, 'Blacklisted': 0}},
                }
                st, _, up = call('/api/agent/ipquality', {'family': 'ipv4', 'report': report}, {'Authorization': f'Bearer {agent_tok}'})
                self.assertEqual(st, 200)
                self.assertTrue(up['ok'])

                _, _, pub = call(f'/api/nodes/{nid}/reports')
                self.assertEqual(len(pub['reports']), 1)
                d = pub['reports'][0]['data']
                self.assertEqual(d['source'], 'PulseAgent')
                self.assertEqual(d['platform_regions']['Steam'], 'USD')
                self.assertEqual(d['geo_sources']['IPinfo']['city'], 'Los Angeles')
            finally:
                srv.shutdown()
                srv.server_close()

    def test_consensus_purity_dual_isp_and_anti_false_positive(self):
        # 1. Dual-ISP native residential node with 1 noisy false-positive database
        raw = {
            'Head': {'Source': 'PulseAgent', 'Time': '2026-12-27T10:00:00Z', 'Version': 'PulseAgent-2.14.0'},
            'Info': {
                'ASN': 'AS3462',
                'Organization': 'Data Communication Business Group',
                'Region': {'Code': 'TW'},
                'RegisteredRegion': {'Code': 'TW'},
                'City': {'Name': 'Taipei'},
                'Type': 'ISP',
            },
            'Type': {
                'Usage': {
                    'ipapi': 'ISP', 'IPregistry': 'ISP', 'IPinfo': 'ISP',
                    'IPQS': 'ISP', 'IP2LOCATION': 'ISP', 'SCAMALYTICS': 'Hosting',
                },
                'Company': {'ipapi': 'ISP', 'IPregistry': 'ISP', 'IPinfo': 'ISP'},
            },
            'Score': {
                'IPQS': 0, 'AbuseIPDB': 0, 'ipapi': '0.02%', 'IP2LOCATION': 0,
                'ProxyCheck': 0, 'FraudLabsPro': 1, 'SCAMALYTICS': 65,
            },
            'Factor': {
                'Proxy': {'ipapi': False, 'IPregistry': False, 'IPinfo': False, 'IPQS': False, 'ProxyCheck': False, 'SCAMALYTICS': True},
                'VPN': {'ipapi': False, 'IPregistry': False, 'IPinfo': False, 'IPQS': False, 'ProxyCheck': False},
                'Tor': {'ipapi': False, 'IPregistry': False, 'AbuseIPDB': False, 'IPQS': False},
                'Server': {'ipapi': False, 'IPregistry': False, 'IPinfo': False, 'IPQS': False, 'ProxyCheck': False, 'SCAMALYTICS': True},
                'Abuser': {'ipapi': False, 'IPregistry': False, 'AbuseIPDB': False, 'IPQS': False},
                'Threat': {'ipapi': False, 'IPregistry': False, 'FraudLabsPro': False},
                'CountryCode': {'MaxMind': 'TW', 'ipapi': 'TW', 'IPregistry': 'TW', 'IPinfo': 'TW', 'IPQS': 'TW'},
            },
            'Geo': {
                'MaxMind': {'Country': 'TW', 'City': 'Taipei'},
                'ipapi': {'Country': 'TW', 'City': 'Taipei'},
                'IPregistry': {'Country': 'TW', 'City': 'Taipei'},
                'IPinfo': {'Country': 'TW', 'City': 'Taipei'},
                'IPQS': {'Country': 'TW', 'City': 'Taipei'},
            },
            'Media': {
                'Netflix': {'Status': 'Yes', 'Region': 'TW', 'Type': 'Native'},
                'Spotify': {'Status': 'Yes', 'Region': 'TW', 'Type': 'Native'},
                'ChatGPT': {'Status': 'WebOnly', 'Region': 'TW', 'Type': 'Native'},
                'Sora': {'Status': 'Yes', 'Region': 'TW', 'Type': 'Native'},
                'Grok': {'Status': 'Yes', 'Region': 'TW', 'Type': 'Native'},
                'Perplexity': {'Status': 'Yes', 'Region': 'TW', 'Type': 'Native'},
                'Copilot': {'Status': 'Yes', 'Region': 'TW', 'Type': 'Native'},
            },
            'Mail': {'Port25': True, 'Gmail': True, 'ProtonMail': True, 'DNSBlacklist': {'Total': 64, 'Clean': 64, 'Marked': 0, 'Blacklisted': 0}},
        }
        norm = normalize_ipquality(raw, 'ipv4')
        assess = norm['assessment']
        self.assertTrue(assess['is_dual_isp'])
        self.assertEqual(assess['ip_type'], 'ISP')
        self.assertEqual(assess['usage_votes'], 5)
        self.assertEqual(assess['usage_total'], 6)
        self.assertEqual(assess['native_status'], 'native')
        self.assertIn('5/5', assess['native_detail'])
        # Single noisy provider (SCAMALYTICS=65, Proxy=True, Server=True) does not derail median or grade
        self.assertLessEqual(assess['risk_median'], 1.0)
        self.assertGreaterEqual(assess['purity_score'], 85)
        self.assertEqual(assess['grade'], '优秀')
        self.assertEqual(assess['verdict'], '极低风险')
        self.assertEqual(norm['media']['ChatGPT']['status'], 'WebOnly')
        self.assertEqual(norm['media']['Grok']['status'], 'Yes')
        self.assertEqual(norm['media']['Spotify']['status'], 'Yes')
        self.assertIs(norm['mail']['ProtonMail'], True)

        # 2. Broadcast datacenter IP with multi-source confirmed proxy/VPN abuse
        raw_bad = {
            'Head': {'Source': 'PulseAgent', 'Time': '2026-12-27T10:05:00Z', 'Version': 'PulseAgent-2.14.0'},
            'Info': {'ASN': 'AS9009', 'Organization': 'M247', 'Region': {'Code': 'HK'}, 'RegisteredRegion': {'Code': 'GB'}, 'Type': 'Hosting'},
            'Type': {'Usage': {'ipapi': 'Hosting', 'IPregistry': 'Hosting', 'IPinfo': 'Hosting'}, 'Company': {'ipapi': 'Hosting'}},
            'Score': {'IPQS': 92, 'AbuseIPDB': 80, 'ProxyCheck': 78, 'FraudLabsPro': 85},
            'Factor': {
                'Proxy': {'ipapi': True, 'IPQS': True, 'ProxyCheck': True},
                'VPN': {'ipapi': True, 'IPQS': True, 'IPregistry': True},
                'Abuser': {'ipapi': True, 'AbuseIPDB': True},
                'Server': {'ipapi': True, 'IPregistry': True, 'IPinfo': True},
                'CountryCode': {'MaxMind': 'HK', 'ipapi': 'HK', 'IPregistry': 'HK', 'IPinfo': 'HK'},
            },
            'Mail': {'Port25': False, 'DNSBlacklist': {'Total': 64, 'Clean': 58, 'Marked': 0, 'Blacklisted': 6}},
        }
        assess_bad = normalize_ipquality(raw_bad, 'ipv4')['assessment']
        self.assertFalse(assess_bad['is_dual_isp'])
        self.assertEqual(assess_bad['native_status'], 'broadcast')
        self.assertIn('GB 注册 → HK 广播', assess_bad['native_detail'])
        self.assertLess(assess_bad['purity_score'], 30)
        self.assertEqual(assess_bad['grade'], '高危')
        self.assertEqual(assess_bad['risk_level'], 'high')

    def test_expanded_keys_config_and_truthy_and_quota_cache(self):
        self.assertEqual(len(IPQ_API_KEY_NAMES), 10)
        cfg = validate_and_merge_ipq_config(
            {
                'interval': 43200,
                'quota_guard': True,
                'maxmind_minfraud': False,
                'keys': {
                    'ipqs': 'ipqs_secret_123456',
                    'proxycheck': 'pc_secret_123456',
                    'ipregistry': 'ipreg_secret_123456',
                    'fraudlabs': 'fl_secret_123456',
                    'ipinfo': 'ipinfo_tok_123456',
                    'maxmind_account_id': '889900',
                    'maxmind_license_key': 'mm_lic_12345678',
                },
            },
            {},
        )
        masked = mask_ipq_config(cfg)
        self.assertTrue(masked['quota_guard'])
        self.assertFalse(masked['maxmind_minfraud'])
        self.assertTrue(masked['keys']['ipqs']['configured'])
        self.assertEqual(masked['keys']['maxmind_account_id']['preview'], '88****')
        self.assertNotIn('ipqs_secret_123456', json.dumps(masked))

        # ipapi.is truthy & type classification regressions
        self.assertIs(agent._ipq_truthy_bool('Mullvad VPN'), True)
        self.assertIs(agent._ipq_truthy_bool({'provider': 'AWS'}), True)
        self.assertIs(agent._ipq_truthy_bool('false'), False)
        self.assertIs(agent._ipq_truthy_bool(False), False)
        self.assertIsNone(agent._ipq_truthy_bool(None))
        self.assertEqual(agent._ipq_norm_type('Content Delivery Network'), 'CDN')
        self.assertEqual(agent._ipq_norm_type(['ISP', 'MOB']), 'ISP')
        self.assertIs(agent._ipq_server_flag(agent._ipq_norm_type('Business')), False)
        self.assertIs(agent._ipq_server_flag(agent._ipq_norm_type('Hosting')), True)

        # Low-quota 72h cache guard
        calls = []

        def fake_api():
            calls.append(1)
            return {'success': True, 'fraud_score': 4}

        agent._IPQ_LOW_QUOTA_CACHE.clear()
        r1 = agent._ipq_cached_low_quota_call('IPQS', '203.0.113.9', 'fp1', fake_api, quota_guard=True, force_refresh=False)
        r2 = agent._ipq_cached_low_quota_call('IPQS', '203.0.113.9', 'fp1', fake_api, quota_guard=True, force_refresh=False)
        self.assertEqual(len(calls), 1)
        self.assertFalse(r1.get('_cached', False))
        self.assertTrue(r2.get('_cached', False))
        # Manual trigger bypasses cache and refreshes
        r3 = agent._ipq_cached_low_quota_call('IPQS', '203.0.113.9', 'fp1', fake_api, quota_guard=True, force_refresh=True)
        self.assertEqual(len(calls), 2)
        self.assertFalse(r3.get('_cached', False))

    def test_mocked_ipv6_full_collection_pipeline(self):
        def fake_fetch(url, af, **kwargs):
            if 'ipify.org' in url:
                return 200, {}, url, '2606:4700:4700::1111\n'
            if 'geolite.info' in url:
                return 200, {}, url, json.dumps({
                    'country': {'iso_code': 'JP'},
                    'registered_country': {'iso_code': 'JP'},
                    'city': {'names': {'en': 'Tokyo'}},
                    'location': {'time_zone': 'Asia/Tokyo'},
                    'traits': {'autonomous_system_number': 2516, 'autonomous_system_organization': 'KDDI CORPORATION', 'static_ip_score': 1.5},
                })
            if 'ipqualityscore.com' in url:
                return 200, {}, url, json.dumps({'success': True, 'fraud_score': 0, 'proxy': False, 'vpn': False, 'tor': False, 'recent_abuse': False, 'bot_status': False, 'connection_type': 'Residential', 'country_code': 'JP', 'city': 'Tokyo', 'ASN': 2516})
            if 'api.ipregistry.co' in url:
                return 200, {}, url, json.dumps({'company': {'name': 'KDDI', 'type': 'isp'}, 'connection': {'asn': 2516, 'organization': 'KDDI', 'type': 'isp', 'domain': 'kddi.com'}, 'location': {'city': 'Tokyo', 'country': {'code': 'JP'}}, 'security': {'is_abuser': False, 'is_attacker': False, 'is_bogon': False, 'is_cloud_provider': False, 'is_proxy': False, 'is_threat': False, 'is_tor': False, 'is_vpn': False}, 'time_zone': {'id': 'Asia/Tokyo'}})
            if 'api.ipapi.is' in url:
                return 200, {}, url, json.dumps({'is_datacenter': False, 'is_vpn': 'NordVPN', 'is_proxy': False, 'is_tor': False, 'is_abuser': False, 'is_crawler': False, 'rir': 'APNIC', 'asn': {'asn': 2516, 'org': 'KDDI', 'type': 'isp', 'domain': 'kddi.com'}, 'company': {'name': 'KDDI', 'type': 'isp', 'abuser_score': '0.0005 (Very Low)'}, 'location': {'country_code': 'JP', 'city': 'Tokyo', 'timezone': 'Asia/Tokyo'}})
            if 'proxycheck.io' in url:
                return 200, {}, url, json.dumps({'status': 'ok', '2606:4700:4700::1111': {'asn': 'AS2516', 'isocode': 'JP', 'city': 'Tokyo', 'proxy': 'no', 'vpn': 'no', 'type': 'ISP', 'risk': 0}})
            if 'fraudlabspro.com' in url:
                return 200, {}, url, json.dumps({'fraudlabspro_score': 2, 'ip_geolocation': {'country_code': 'JP', 'city': 'Tokyo', 'isp_name': 'KDDI', 'usage_type': ['ISP'], 'is_proxy': False, 'is_in_blacklist': False}})
            if 'spotify.com/api/signup' in url:
                return 200, {}, url, json.dumps({'status': 1, 'country': 'JP', 'is_country_launched': True})
            if 'grok.com' in url:
                return 200, {}, url, 'loc=JP\n<html>Grok</html>'
            if 'perplexity.ai/api/auth/session' in url:
                return 200, {}, url, '{}'
            if 'perplexity.ai/cdn-cgi/trace' in url:
                return 200, {}, url, 'loc=JP\n'
            return 404, {}, url, ''

        agent._IPQ_LOW_QUOTA_CACHE.clear()
        with (
            patch.object(agent, '_ipq_fetch', side_effect=fake_fetch),
            patch.object(agent, '_ipq_probe_mail', return_value=({'Port25': True, 'Gmail': True, 'ProtonMail': False}, [{'name': 'Spamhaus ZEN', 'listed': False}])),
        ):
            rep = agent._collect_ip_quality(
                'ipv6',
                api_keys={
                    'maxmind_account_id': '1001', 'maxmind_license_key': 'lic',
                    'ipqs': 'k1', 'ipregistry': 'k2', 'ipapi_is': 'k3',
                    'proxycheck': 'k4', 'fraudlabs': 'k5',
                },
            )
        norm = normalize_ipquality(rep, 'ipv6')
        self.assertEqual(norm['family'], 'ipv6')
        self.assertEqual(norm['info']['asn'], 2516)
        self.assertEqual(norm['info']['country'], 'JP')
        self.assertEqual(norm['info']['registered_country'], 'JP')
        self.assertTrue(norm['assessment']['is_dual_isp'])
        self.assertEqual(norm['assessment']['native_status'], 'native')
        # ipapi.is string-valued is_vpn="NordVPN" properly parsed as True
        self.assertIs(norm['factors']['VPN']['ipapi'], True)
        self.assertEqual(norm['media']['Spotify']['status'], 'Yes')
        self.assertEqual(norm['media']['Grok']['status'], 'Yes')
        self.assertEqual(norm['media']['Perplexity']['status'], 'Yes')
        self.assertEqual(norm['extra']['rir'], 'APNIC')
        self.assertEqual(norm['extra']['abuser_level'], 'Very Low')
        self.assertNotIn('2606:4700', json.dumps(norm))


if __name__ == '__main__':
    unittest.main()
