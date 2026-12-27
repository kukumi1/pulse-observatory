"""Allowlist decoder and multi-source consensus evaluator for Pulse IP quality reports."""
import datetime as dt
import json
import re

PROVIDERS = (
    'MaxMind',
    'IPQS',
    'AbuseIPDB',
    'ipapi',
    'IP2LOCATION',
    'IP2Location',
    'ProxyCheck',
    'IPregistry',
    'ipregistry',
    'FraudLabsPro',
    'IPinfo',
    'SCAMALYTICS',
    'Scamalytics',
    'DBIP',
    'ip-api',
    'ipdata',
    'IPWHOIS',
    'Cloudflare',
)
PROVIDER_CANONICAL = {
    'maxmind': 'MaxMind',
    'ipqs': 'IPQS',
    'abuseipdb': 'AbuseIPDB',
    'ipapi': 'ipapi',
    'ip2location': 'IP2LOCATION',
    'proxycheck': 'ProxyCheck',
    'ipregistry': 'IPregistry',
    'fraudlabspro': 'FraudLabsPro',
    'ipinfo': 'IPinfo',
    'scamalytics': 'SCAMALYTICS',
    'dbip': 'DBIP',
    'ip-api': 'ip-api',
    'ipdata': 'ipdata',
    'ipwhois': 'IPWHOIS',
    'cloudflare': 'Cloudflare',
}
TYPE_VOTE_PRIORITY = (
    'ipapi',
    'IPregistry',
    'IPinfo',
    'MaxMind',
    'IPQS',
    'IP2LOCATION',
    'AbuseIPDB',
    'FraudLabsPro',
    'ProxyCheck',
    'SCAMALYTICS',
    'ip-api',
    'DBIP',
    'IPWHOIS',
)
DUAL_ISP_PROVIDERS = ('ipapi', 'IPregistry', 'IPinfo', 'IP2LOCATION')

MEDIA = (
    'TikTok',
    'DisneyPlus',
    'Netflix',
    'Youtube',
    'YouTube',
    'AmazonPrimeVideo',
    'Spotify',
    'Reddit',
    'ChatGPT',
    'Sora',
    'Claude',
    'Gemini',
    'Grok',
    'Perplexity',
    'Copilot',
    'GoogleSearch',
)
LOCAL_MEDIA_KEYS = (
    'CoupangPlay',
    'TVING',
    'Hulu',
    'Max',
    'ParamountPlus',
    'Peacock',
    'DiscoveryPlus',
    'Crunchyroll',
    'Abema',
    'DMM',
    'TVer',
    'NicoNico',
    'UNEXT',
    'Lemino',
    'Viu',
    'MyTVSuper',
    'NowE',
    'Bahamut',
    'KKTV',
    'CatchPlay',
    'friDay',
    'LineTV',
    'meWATCH',
    'BBCiPlayer',
    'ITVX',
    'Bilibili',
    'DAZN',
    'Hotstar',
)
PLATFORMS = (
    'YouTube',
    'iQIYI',
    'Bing',
    'Apple',
    'GooglePlay',
    'Steam',
    'NetflixCDN',
)
MAIL = (
    'Port25',
    'Gmail',
    'Outlook',
    'Yahoo',
    'Apple',
    'ProtonMail',
    'QQ',
    'MailRU',
    'AOL',
    'GMX',
    'MailCOM',
    '163',
    'Sohu',
    'Sina',
)
FACTORS = ('Proxy', 'Tor', 'VPN', 'Server', 'Abuser', 'Threat', 'Robot', 'CountryCode')

_IPV4_RE = re.compile(r'\d{1,3}(?:\.\d{1,3}){3}')
_URL_RE = re.compile(r'https?://|://', re.I)
_SAFE_LABEL_RE = re.compile(r"^[\w .,&()+'’/\-·→]+$")

IPQ_API_KEY_NAMES = (
    'abuseipdb',
    'ip2location',
    'ipapi_is',
    'ipqs',
    'proxycheck',
    'ipregistry',
    'fraudlabs',
    'ipinfo',
    'maxmind_account_id',
    'maxmind_license_key',
)
DEFAULT_IPQ_INTERVAL = 86400
IPQ_SETTINGS_KEY = 'ipquality_config'

_EXACT_TYPE_MAP = {
    'isp': 'ISP',
    'isp/mob': 'ISP',
    'residential': 'ISP',
    'fixed line isp': 'ISP',
    'dch': 'Hosting',
    'hosting': 'Hosting',
    'datacenter': 'Hosting',
    'data center': 'Hosting',
    'server': 'Hosting',
    'com': 'Business',
    'org': 'Business',
    'business': 'Business',
    'commercial': 'Business',
    'corporate': 'Business',
    'enterprise': 'Business',
    'banking': 'Business',
    'mob': 'Mobile',
    'mobile': 'Mobile',
    'mobile isp': 'Mobile',
    'cellular': 'Mobile',
    'wireless': 'Mobile',
    'cdn': 'CDN',
    'content delivery network': 'CDN',
    'content_delivery_network': 'CDN',
    'edu': 'Education',
    'lib': 'Education',
    'education': 'Education',
    'university': 'Education',
    'college': 'Education',
    'school': 'Education',
    'library': 'Education',
    'gov': 'Government',
    'mil': 'Government',
    'government': 'Government',
    'military': 'Government',
}


def obj(v):
    """Return v if it is a dict, otherwise an empty dict."""
    return v if isinstance(v, dict) else {}


def label(v, max_length=100):
    """Sanitize a short descriptive string while rejecting IP addresses and URLs."""
    if not isinstance(v, str):
        return None
    v = v.strip()
    if not v or len(v) > max_length or v.lower() in ('null', 'unknown', 'n/a', 'none'):
        return None
    if _IPV4_RE.search(v) or _URL_RE.search(v) or ':' in v:
        return None
    if not _SAFE_LABEL_RE.fullmatch(v):
        return None
    return v


def country(v):
    """Return normalized ISO-3166 alpha-2 country code or None."""
    return v.upper() if isinstance(v, str) and re.fullmatch('[A-Za-z]{2}', v.strip()) else None


def status(v):
    """Return strict boolean value or None."""
    return v if type(v) is bool else None


def score(v):
    """Normalize a numeric or percentage risk score."""
    if isinstance(v, str):
        s = v.strip()
        if not re.fullmatch(r'\d{1,3}(?:\.\d{1,6})?%?', s):
            return None
        unit = '%' if s.endswith('%') else None
        number = float(s.rstrip('%'))
    elif type(v) in (int, float) and 0 <= v <= 1000:
        number = v
        unit = None
    else:
        return None
    return {'value': number, 'unit': unit} if number <= 1000 else None


def canonical_ip_type(val):
    """Map provider-specific usage or company type text into canonical categories."""
    if not isinstance(val, str):
        return None
    s = re.sub(r'\s+', ' ', val).strip().lower()
    if not s or s in ('null', 'unknown', 'n/a', 'none'):
        return None
    if s in _EXACT_TYPE_MAP:
        return _EXACT_TYPE_MAP[s]
    if any(k in s for k in ('content delivery', 'cdn')):
        return 'CDN'
    if any(k in s for k in ('hosting', 'datacenter', 'data center', 'dch', 'cloud', 'server', 'colocation')):
        return 'Hosting'
    if any(k in s for k in ('fixed line', 'residential', 'broadband', 'consumer', 'home', 'ftth', 'cable/dsl')):
        return 'ISP'
    if 'mobile' in s or 'cellular' in s or 'wireless' in s:
        return 'Mobile'
    if 'isp' in s:
        return 'ISP'
    if any(k in s for k in ('business', 'commercial', 'corporate', 'enterprise', 'banking', 'financial')):
        return 'Business'
    if any(k in s for k in ('education', 'university', 'college', 'academic', 'school', 'library')):
        return 'Education'
    if any(k in s for k in ('government', 'military', 'ministry', 'municipal')):
        return 'Government'
    return None


def _type_label(v):
    """Sanitize a provider usage/company type and drop tier/placeholder errors such as 'Premium required.'."""
    ct = canonical_ip_type(v)
    if ct:
        return ct
    raw = label(v, 32)
    if not raw:
        return None
    low = raw.lower()
    if any(k in low for k in ('premium', 'required', 'upgrade', 'unavailable', 'not available', 'quota', 'limit', 'error', 'invalid', 'reserved')):
        return None
    return raw


def _canon_provider(name):
    """Deduplicate case/alias variants of the same intelligence database."""
    if not isinstance(name, str):
        return ''
    return PROVIDER_CANONICAL.get(name.strip().lower(), name.strip())


def _vote_types(type_map):
    """Return (winner_type, winner_votes, total_votes, canonical_by_provider)."""
    by_prov = {}
    if isinstance(type_map, dict):
        for raw_p, raw_v in type_map.items():
            ct = canonical_ip_type(raw_v)
            cp = _canon_provider(raw_p)
            if ct and cp and cp not in by_prov:
                by_prov[cp] = ct
    if not by_prov:
        return None, 0, 0, {}
    ordered_provs = [p for p in TYPE_VOTE_PRIORITY if p in by_prov]
    for p in by_prov:
        if p not in ordered_provs:
            ordered_provs.append(p)
    counts = {}
    for p in ordered_provs:
        t = by_prov[p]
        counts[t] = counts.get(t, 0) + 1
    winner = None
    best_votes = 0
    for p in ordered_provs:
        t = by_prov[p]
        if counts[t] > best_votes:
            winner = t
            best_votes = counts[t]
    return winner, best_votes, len(by_prov), by_prov


def compute_ipq_assessment(
    info,
    scores,
    factors,
    usage_types,
    company_types,
    geo_sources,
    media,
    dns_blacklist,
):
    """Compute multi-source consensus purity score, Dual-ISP badge, and native IP verdict."""
    u_win, u_votes, u_total, u_by_prov = _vote_types(usage_types)
    c_win, c_votes, c_total, c_by_prov = _vote_types(company_types)
    fallback_type = canonical_ip_type(info.get('ip_type')) or label(info.get('ip_type'), 32)
    best_ip_type = u_win or fallback_type

    dual_yes = 0
    dual_no = 0
    for p in DUAL_ISP_PROVIDERS:
        ut = u_by_prov.get(p)
        ct = c_by_prov.get(p)
        if ut and ct:
            if ut == 'ISP' and ct == 'ISP':
                dual_yes += 1
            else:
                dual_no += 1
    is_dual_isp = bool(
        (dual_yes >= 1 and dual_yes >= dual_no)
        or (u_win == 'ISP' and c_win == 'ISP' and u_votes >= 1 and c_votes >= 1 and dual_no == 0)
    )

    # Geolocation consensus across all distinct providers
    cc_by_prov = {}
    if isinstance(geo_sources, dict):
        for p, g in geo_sources.items():
            cc = country((g or {}).get('country')) if isinstance(g, dict) else None
            cp = _canon_provider(p)
            if cc and cp and cp not in cc_by_prov:
                cc_by_prov[cp] = cc
    fac_cc = (factors or {}).get('CountryCode')
    if isinstance(fac_cc, dict):
        for p, raw_cc in fac_cc.items():
            cc = country(raw_cc)
            cp = _canon_provider(p)
            if cc and cp and cp not in cc_by_prov:
                cc_by_prov[cp] = cc

    cc_counts = {}
    for cc in cc_by_prov.values():
        cc_counts[cc] = cc_counts.get(cc, 0) + 1
    geo_country = max(cc_counts, key=cc_counts.get) if cc_counts else None
    geo_total = len(cc_by_prov)
    loc_cc = info.get('country') or geo_country
    geo_votes = cc_counts.get(loc_cc, 0) if loc_cc else 0
    reg_cc = info.get('registered_country')

    # Streaming / AI region alignment
    media_match = 0
    media_region_total = 0
    for mk in ('Netflix', 'TikTok', 'YouTube', 'Youtube', 'DisneyPlus', 'AmazonPrimeVideo', 'Spotify', 'ChatGPT', 'Claude'):
        mv = (media or {}).get(mk)
        mcc = country(mv.get('country')) if isinstance(mv, dict) else None
        mst = str((mv or {}).get('status') or '').lower() if isinstance(mv, dict) else ''
        if mcc and mst not in ('no', 'fail', 'block', ''):
            media_region_total += 1
            if loc_cc and mcc == loc_cc:
                media_match += 1

    if reg_cc and loc_cc:
        if reg_cc == loc_cc:
            if geo_total >= 4 and geo_votes * 2 < geo_total:
                native_status = 'divergent'
                native_detail = f'注册国 {reg_cc} · 多库定位存在分歧 ({geo_votes}/{geo_total})'
            else:
                native_status = 'native'
                native_detail = (
                    f'{geo_votes}/{geo_total} 库定位与注册国 {reg_cc} 一致'
                    if geo_total >= 2
                    else f'注册国与定位国均为 {reg_cc}'
                )
        else:
            native_status = 'broadcast'
            if geo_total >= 3 and geo_votes / geo_total >= 0.8:
                native_detail = f'{reg_cc} 注册 → {loc_cc} 广播 (定位已同步 {geo_votes}/{geo_total})'
            elif geo_total >= 2:
                native_detail = f'{reg_cc} 注册 → {loc_cc} 广播 (定位共识 {geo_votes}/{geo_total})'
            else:
                native_detail = f'{reg_cc} 注册 → {loc_cc} 广播'
    elif loc_cc and geo_total >= 4 and geo_votes / geo_total < 0.6:
        native_status = 'divergent'
        native_detail = f'多库物理定位分歧 ({geo_votes}/{geo_total} 指向 {loc_cc})'
    else:
        native_status = 'unknown'
        native_detail = f'定位共识 {geo_votes}/{geo_total}' if geo_total >= 2 else ''

    # Multi-source risk factor consensus deductions (single hit = light notice, >=2 hits = confirmed)
    flag_rules = (
        ('Proxy', '代理', 8.0, 22.0),
        ('VPN', 'VPN', 8.0, 22.0),
        ('Tor', 'Tor 出口', 18.0, 38.0),
        ('Abuser', '滥用记录', 10.0, 24.0),
        ('Threat', '威胁 / 黑名单', 10.0, 24.0),
        ('Robot', '爬虫 / 扫描', 4.0, 10.0),
        ('Server', '数据中心托管', 3.0, 8.0),
    )
    purity = 100.0
    evidence = 0
    distinct_sources = set(cc_by_prov.keys()) | set(u_by_prov.keys()) | set(c_by_prov.keys())
    checks = []

    bl_listed = (dns_blacklist or {}).get('Blacklisted')
    bl_total = (dns_blacklist or {}).get('Total')

    for fkey, flabel, notice_ded, hit_ded in flag_rules:
        fmap = (factors or {}).get(fkey)
        seen_p = {}
        if isinstance(fmap, dict):
            for raw_p, val in fmap.items():
                if type(val) is not bool:
                    continue
                cp = _canon_provider(raw_p)
                if cp:
                    distinct_sources.add(cp)
                    seen_p[cp] = bool(seen_p.get(cp, False) or val)
        if fkey == 'Threat' and type(bl_listed) is int and type(bl_total) is int and bl_total > 0:
            distinct_sources.add('DNSBL')
            if bl_listed >= 3:
                seen_p['DNSBL'] = True
                seen_p['DNSBL_MULTI'] = True
            elif bl_listed >= 1:
                seen_p['DNSBL'] = True
            else:
                seen_p.setdefault('DNSBL', False)
        answered = len(seen_p)
        hits = [p for p, hit in seen_p.items() if hit]
        hit_n = len(hits)
        if answered == 0:
            lvl = 'unknown'
            ded = 0.0
        elif hit_n == 0:
            lvl = 'pass'
            ded = 0.0
        elif hit_n == 1:
            lvl = 'notice'
            ded = notice_ded
        else:
            lvl = 'hit'
            ded = hit_ded
        evidence += answered
        purity -= ded
        checks.append({
            'id': fkey.lower(),
            'label': flabel,
            'level': lvl,
            'hit_count': 1 if (fkey == 'Threat' and 'DNSBL_MULTI' in hits and hit_n == 2) else hit_n,
            'answered': answered - (1 if 'DNSBL_MULTI' in seen_p else 0),
            'deduction': round(ded, 1),
        })

    # Numeric risk scores median & mean
    norm_scores = {}
    if isinstance(scores, dict):
        for raw_p, sv in scores.items():
            if not isinstance(sv, dict) or not isinstance(sv.get('value'), (int, float)):
                continue
            cp = _canon_provider(raw_p)
            val = max(0.0, min(100.0, float(sv['value'])))
            if cp and cp not in norm_scores:
                norm_scores[cp] = val
                distinct_sources.add(cp)
    score_vals = sorted(norm_scores.values())
    if score_vals:
        mid = len(score_vals) // 2
        risk_median = round(
            score_vals[mid]
            if len(score_vals) % 2 == 1
            else (score_vals[mid - 1] + score_vals[mid]) / 2.0,
            1,
        )
        risk_mean = round(sum(score_vals) / len(score_vals), 1)
        risk_deduction = round(risk_median * 0.3, 1)
        purity -= risk_deduction
        evidence += len(score_vals)
    else:
        risk_median = None
        risk_mean = None
        risk_deduction = 0.0

    if evidence > 0:
        purity_score = int(round(max(0.0, min(100.0, purity))))
        if purity_score >= 85:
            grade, verdict, risk_level = '优秀', '极低风险', 'low'
        elif purity_score >= 70:
            grade, verdict, risk_level = '良好', '低风险', 'low'
        elif purity_score >= 50:
            grade, verdict, risk_level = '一般', '中等风险', 'mid'
        else:
            grade, verdict, risk_level = '高危', '高风险', 'high'
    else:
        purity_score = None
        grade, verdict, risk_level = '未知', '低风险', 'low'

    distinct_sources.discard('DNSBL_MULTI')
    return {
        'purity_score': purity_score,
        'grade': grade,
        'verdict': verdict,
        'risk_level': risk_level,
        'risk_median': risk_median,
        'risk_mean': risk_mean,
        'risk_deduction': risk_deduction,
        'sources_count': len(distinct_sources),
        'ip_type': best_ip_type,
        'usage_votes': u_votes,
        'usage_total': u_total,
        'company_type': c_win,
        'company_votes': c_votes,
        'company_total': c_total,
        'is_dual_isp': is_dual_isp,
        'native_status': native_status,
        'native_detail': native_detail,
        'geo_votes': geo_votes,
        'geo_total': geo_total,
        'unlock_region_match': media_match,
        'unlock_region_total': media_region_total,
        'checks': checks,
    }


def _normalize_extra(extra_raw):
    """Normalize supplementary report metadata and named DNSBL hits."""
    ex = obj(extra_raw)
    if not ex:
        return {}
    out = {}
    tz = label(ex.get('timezone'), 60)
    if tz:
        out['timezone'] = tz
    dom = label(ex.get('as_domain'), 80)
    if dom:
        out['as_domain'] = dom
    rir = label(ex.get('rir'), 24)
    if rir:
        out['rir'] = rir
    ab_lvl = label(ex.get('abuser_level'), 24)
    if ab_lvl:
        out['abuser_level'] = ab_lvl
    if type(ex.get('anycast')) is bool:
        out['anycast'] = ex['anycast']
    tr = ex.get('total_reports')
    if type(tr) is int and 0 <= tr <= 1000000:
        out['total_reports'] = tr
    sq = ex.get('sources_queried')
    if type(sq) is int and 0 <= sq <= 50:
        out['sources_queried'] = sq
    st_sc = ex.get('static_ip_score')
    if type(st_sc) in (int, float) and 0 <= st_sc <= 100:
        out['static_ip_score'] = round(float(st_sc), 2)
    cached_lq = ex.get('cached_low_quota')
    if isinstance(cached_lq, list):
        clq = [s for item in cached_lq[:8] if (s := label(item, 24))]
        if clq:
            out['cached_low_quota'] = clq
    hits_raw = ex.get('blacklist_hits')
    if isinstance(hits_raw, list):
        hits = []
        seen = set()
        for item in hits_raw[:24]:
            if not isinstance(item, dict):
                continue
            name = label(item.get('name'), 32)
            listed = item.get('listed')
            if name and type(listed) is bool and name not in seen:
                seen.add(name)
                hits.append({'name': name, 'listed': listed})
        if hits:
            out['blacklist_hits'] = hits
    return out


def load_ipq_config(conn):
    """Load IP quality schedule, quota protection options, and API keys from app_settings."""
    default = {
        'enabled': True,
        'interval': DEFAULT_IPQ_INTERVAL,
        'quota_guard': True,
        'maxmind_minfraud': False,
        'keys': {k: '' for k in IPQ_API_KEY_NAMES},
    }
    row = conn.execute('SELECT value FROM app_settings WHERE key=?', (IPQ_SETTINGS_KEY,)).fetchone()
    if not row:
        return default
    try:
        raw = json.loads(row['value'])
    except ValueError:
        return default
    if not isinstance(raw, dict):
        return default
    interval = raw.get('interval', DEFAULT_IPQ_INTERVAL)
    if type(interval) is not int or (interval != 0 and not 3600 <= interval <= 604800):
        interval = DEFAULT_IPQ_INTERVAL
    keys_raw = raw.get('keys') if isinstance(raw.get('keys'), dict) else {}
    keys = {}
    for k in IPQ_API_KEY_NAMES:
        v = keys_raw.get(k, '')
        keys[k] = v.strip() if isinstance(v, str) and len(v.strip()) <= 160 else ''
    return {
        'enabled': bool(raw.get('enabled', True)),
        'interval': interval,
        'quota_guard': bool(raw.get('quota_guard', True)),
        'maxmind_minfraud': bool(raw.get('maxmind_minfraud', False)),
        'keys': keys,
    }


def validate_and_merge_ipq_config(body, existing):
    """Validate admin IP quality settings update and preserve untouched keys."""
    if not isinstance(body, dict):
        raise ValueError('配置载荷无效')
    interval = body.get('interval', existing.get('interval', DEFAULT_IPQ_INTERVAL))
    if type(interval) is not int or interval not in (0, 21600, 43200, 86400, 259200, 604800):
        raise ValueError('检测周期仅支持 6h / 12h / 24h / 3天 / 7天 / 手动')
    enabled = bool(body.get('enabled', existing.get('enabled', True)))
    quota_guard = bool(body.get('quota_guard', existing.get('quota_guard', True)))
    maxmind_minfraud = bool(body.get('maxmind_minfraud', existing.get('maxmind_minfraud', False)))
    keys = {k: '' for k in IPQ_API_KEY_NAMES}
    if isinstance(existing.get('keys'), dict):
        for k in IPQ_API_KEY_NAMES:
            ev = existing['keys'].get(k, '')
            if isinstance(ev, str):
                keys[k] = ev
    clear_list = body.get('clear_keys') if isinstance(body.get('clear_keys'), list) else []
    for k in clear_list:
        if k in IPQ_API_KEY_NAMES:
            keys[k] = ''
    incoming_keys = body.get('keys')
    if isinstance(incoming_keys, dict):
        for k in IPQ_API_KEY_NAMES:
            if k not in incoming_keys:
                continue
            v = incoming_keys[k]
            if v is None:
                continue
            if not isinstance(v, str):
                raise ValueError(f'{k} API Key 格式错误')
            s = v.strip()
            if not s:
                continue
            if len(s) > 160 or any(ord(c) < 33 or ord(c) > 126 for c in s):
                raise ValueError(f'{k} API Key 包含非法字符或过长')
            keys[k] = s
    return {
        'enabled': enabled,
        'interval': interval,
        'quota_guard': quota_guard,
        'maxmind_minfraud': maxmind_minfraud,
        'keys': keys,
    }


def save_ipq_config(conn, cfg):
    """Persist IP quality configuration into app_settings."""
    conn.execute(
        'INSERT INTO app_settings(key, value) VALUES(?, ?) '
        'ON CONFLICT(key) DO UPDATE SET value=excluded.value',
        (IPQ_SETTINGS_KEY, json.dumps(cfg, ensure_ascii=False, allow_nan=False)),
    )


def mask_ipq_config(cfg):
    """Return admin-safe view of IP quality config with masked API keys."""
    masked = {}
    for k in IPQ_API_KEY_NAMES:
        val = (cfg.get('keys') or {}).get(k, '')
        if not val:
            masked[k] = {'configured': False, 'preview': ''}
        else:
            prev = val[:4] + '****' + val[-4:] if len(val) >= 10 else (val[:2] + '****' if len(val) >= 4 else '****')
            masked[k] = {'configured': True, 'preview': prev}
    return {
        'enabled': bool(cfg.get('enabled', True)),
        'interval': cfg.get('interval', DEFAULT_IPQ_INTERVAL),
        'quota_guard': bool(cfg.get('quota_guard', True)),
        'maxmind_minfraud': bool(cfg.get('maxmind_minfraud', False)),
        'keys': masked,
    }


def _normalize_geo_sources(geo_raw, factor_cc):
    """Normalize per-provider geolocation comparison entries."""
    out = {}
    if isinstance(geo_raw, dict):
        for k in PROVIDERS:
            if k not in geo_raw:
                continue
            item = geo_raw[k]
            if isinstance(item, dict):
                cc = country(item.get('Country') or item.get('country'))
                city = label(item.get('City') or item.get('city'), 60)
                if cc or city:
                    out[k] = {'country': cc, 'city': city}
            elif isinstance(item, str):
                cc = country(item)
                if cc:
                    out[k] = {'country': cc, 'city': None}
    if isinstance(factor_cc, dict):
        for k in PROVIDERS:
            if k in out or k not in factor_cc:
                continue
            cc = country(factor_cc.get(k))
            if cc:
                out[k] = {'country': cc, 'city': None}
    return out


def normalize_ipquality(report, family):
    """Validate, allowlist-normalize, and consensus-score an IP quality JSON report."""
    if family not in ('ipv4', 'ipv6') or not isinstance(report, dict):
        raise ValueError('请选择 IPv4 或 IPv6 的单份报告')
    head = obj(report.get('Head'))
    info = obj(report.get('Info'))
    if not head or not info:
        raise ValueError('需要包含 Head 和 Info 的 IPQuality JSON')
    when = head.get('Time')
    try:
        if not isinstance(when, str) or len(when) > 64:
            raise ValueError()
        date = dt.datetime.fromisoformat(
            when.removesuffix(' UTC') + '+00:00'
            if when.endswith(' UTC')
            else when.replace('Z', '+00:00')
        )
        if date.tzinfo is None or not 2000 <= date.year <= 2100:
            raise ValueError()
        stamp = int(date.timestamp())
    except (ValueError, OverflowError, OSError):
        raise ValueError('报告时间需带明确时区') from None

    ip = head.get('IP')
    if isinstance(ip, str) and (
        (':' in ip and family != 'ipv6')
        or ('.' in ip and ':' not in ip and family != 'ipv4')
    ):
        raise ValueError('报告地址族与选择项不匹配')

    def allowed(source, names, fn):
        return {k: fn(source[k]) for k in names if k in source}

    typ = obj(report.get('Type'))
    media = obj(report.get('Media'))
    local_media_raw = obj(report.get('LocalMedia'))
    platform_raw = obj(report.get('Platform'))
    mail = obj(report.get('Mail'))
    factors = obj(report.get('Factor'))

    asn_raw = str(info.get('ASN', '')).upper().removeprefix('AS').strip()
    asn = int(asn_raw) if re.fullmatch(r'\d{1,10}', asn_raw) and 1 <= int(asn_raw) <= 4294967295 else None

    src_name = 'PulseAgent' if head.get('Source') == 'PulseAgent' else 'IPQuality'

    local_media = {}
    for k in LOCAL_MEDIA_KEYS:
        v = local_media_raw.get(k)
        if not isinstance(v, dict):
            continue
        st = label(v.get('Status'), 24)
        if not st:
            continue
        local_media[k] = {
            'name': label(v.get('Name'), 40) or k,
            'status': st,
            'country': country(v.get('Region')),
            'type': label(v.get('Type'), 32),
        }

    platform_regions = {}
    for k in PLATFORMS:
        val = label(platform_raw.get(k), 40)
        if val:
            platform_regions[k] = val

    factor_norm = {
        k: allowed(obj(factors.get(k)), PROVIDERS, country if k == 'CountryCode' else status)
        for k in FACTORS
        if k in factors
    }
    geo_sources = _normalize_geo_sources(report.get('Geo'), factor_norm.get('CountryCode'))
    scores_norm = allowed(obj(report.get('Score')), PROVIDERS, score)
    usage_norm = {k: v for k, v in allowed(obj(typ.get('Usage')), PROVIDERS, _type_label).items() if v}
    company_norm = {k: v for k, v in allowed(obj(typ.get('Company')), PROVIDERS, _type_label).items() if v}
    media_norm = {
        k: {
            'status': label(v.get('Status'), 24),
            'country': country(v.get('Region')),
            'type': label(v.get('Type'), 32),
        }
        for k in MEDIA
        if isinstance((v := media.get(k)), dict)
    }
    dns_bl_norm = allowed(
        obj(mail.get('DNSBlacklist')),
        ('Total', 'Clean', 'Marked', 'Blacklisted'),
        lambda v: v if type(v) is int and 0 <= v <= 100000 else None,
    )
    info_norm = {
        'asn': asn,
        'organization': label(info.get('Organization')),
        'country': country(obj(info.get('Region')).get('Code')),
        'registered_country': country(obj(info.get('RegisteredRegion')).get('Code')),
        'city': label(obj(info.get('City')).get('Name')),
        'ip_type': label(info.get('Type')),
    }

    assessment = compute_ipq_assessment(
        info=info_norm,
        scores=scores_norm,
        factors=factor_norm,
        usage_types=usage_norm,
        company_types=company_norm,
        geo_sources=geo_sources,
        media=media_norm,
        dns_blacklist=dns_bl_norm,
    )
    if assessment.get('ip_type') and (assessment.get('usage_votes', 0) >= 2 or not info_norm['ip_type']):
        info_norm['ip_type'] = assessment['ip_type']

    return {
        'source': src_name,
        'family': family,
        'measured_at': stamp,
        'version': label(head.get('Version'), 40),
        'info': info_norm,
        'assessment': assessment,
        'scores': scores_norm,
        'factors': factor_norm,
        'usage_types': usage_norm,
        'company_types': company_norm,
        'media': media_norm,
        'local_media': local_media,
        'platform_regions': platform_regions,
        'geo_sources': geo_sources,
        'extra': _normalize_extra(report.get('Extra')),
        'mail': allowed(mail, MAIL, status),
        'dns_blacklist': dns_bl_norm,
    }


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument('file')
    parser.add_argument('--family', choices=('ipv4', 'ipv6'), required=True)
    args = parser.parse_args()
    with open(args.file, 'rb') as f:
        buf = f.read(131073)
    if len(buf) > 131072:
        raise SystemExit('报告超过 128 KiB')
    print(json.dumps(normalize_ipquality(json.loads(buf), args.family), ensure_ascii=False, indent=2))
