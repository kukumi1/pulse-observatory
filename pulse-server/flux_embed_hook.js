'use strict';

/* Pulse Observatory — Embedded /fl/ forwarder orchestration & UX hook.
 * Loaded synchronously before the SPA module bundle to wrap setInterval/clearInterval
 * and fetch, enforcing dual-layer delete tombstones, sub-300ms auto-apply state
 * convergence, and React 19 reconciliation-safe dataset styling. */
(function () {
  if (window.__pulseFluxEmbedHookInstalled) return;
  window.__pulseFluxEmbedHookInstalled = true;

  const ALLOWED_EMBED_TABS = new Set(['routes', 'singbox', 'subscriptions', 'traffic-audit', 'console']);
  const LEGACY_VIEW_REDIRECTS = {
    nodes: 'nodes',
    dashboard: 'overview',
    notifications: 'system',
    alerts: 'system',
    audit: 'audit',
    account: 'account',
  };
  const DEFAULT_EMBED_BRAND = '心率跳动 · CONTROL PANEL';

  function resolveAdminHashFromLocation() {
    try {
      const wanted = (new URLSearchParams(window.location.search || '').get('tab') || '').trim().toLowerCase();
      if (ALLOWED_EMBED_TABS.has(wanted)) return 'fl-' + wanted;
      if (Object.prototype.hasOwnProperty.call(LEGACY_VIEW_REDIRECTS, wanted)) {
        return LEGACY_VIEW_REDIRECTS[wanted];
      }
      const rawPath = (window.location.pathname || '').replace(/^\/fl\/?/, '').replace(/^\/+|\/+$/g, '');
      const seg = (rawPath.split('/')[0] || '').trim().toLowerCase();
      if (ALLOWED_EMBED_TABS.has(seg)) return 'fl-' + seg;
      if (Object.prototype.hasOwnProperty.call(LEGACY_VIEW_REDIRECTS, seg)) {
        return LEGACY_VIEW_REDIRECTS[seg];
      }
    } catch {
      /* ignore malformed URL */
    }
    return 'fl-routes';
  }

  // 0a. Prevent direct top-level browser access to /fl/* from exposing the legacy standalone shell.
  let isFramed = false;
  try {
    isFramed = window.self !== window.top;
  } catch {
    isFramed = true;
  }
  if (!isFramed && !window.__pulseAllowStandaloneTest) {
    try {
      window.location.replace('/admin#' + resolveAdminHashFromLocation());
    } catch {
      /* ignore navigation error */
    }
    return;
  }

  // 0b. Self-heal stripped ?embed=1 query parameters (e.g. misconfigured external Nginx/panel proxy)
  // synchronously before the SPA module bundle evaluates URLSearchParams(window.location.search).
  try {
    const curUrl = new URL(window.location.href);
    let mutated = false;
    if (curUrl.searchParams.get('embed') !== '1') {
      curUrl.searchParams.set('embed', '1');
      mutated = true;
    }
    if (!curUrl.searchParams.get('brand')) {
      curUrl.searchParams.set('brand', DEFAULT_EMBED_BRAND);
      mutated = true;
    }
    if (mutated && window.parent && window.parent !== window) {
      try {
        if (window.parent.location.origin === window.location.origin) {
          const parentHash = (window.parent.location.hash || '').replace(/^#/, '');
          if (!curUrl.searchParams.get('tab') && parentHash.startsWith('fl-')) {
            const inferredTab = parentHash.slice(3);
            if (ALLOWED_EMBED_TABS.has(inferredTab)) {
              curUrl.searchParams.set('tab', inferredTab);
            }
          }
          const parentTheme = window.parent.document?.documentElement?.dataset?.theme;
          if (!curUrl.searchParams.get('theme') && (parentTheme === 'light' || parentTheme === 'dark')) {
            curUrl.searchParams.set('theme', parentTheme);
          }
        }
      } catch {
        /* ignore cross-frame read failure */
      }
    }
    if (mutated) {
      window.history.replaceState(
        window.history.state,
        '',
        curUrl.pathname + curUrl.search + curUrl.hash
      );
    }
  } catch {
    /* ignore URL normalization error */
  }
  if (typeof document !== 'undefined' && (!document.title || document.title.toLowerCase() === 'fluxlite')) {
    document.title = '心率跳动 · 控制台';
  }

  const TOMBSTONE_TTL_MS = 120000;
  const STATE_POLL_MS = 800;
  const REACT_POLL_THROTTLE_MS = 250;
  const SAVE_BANNER_TTL_MS = 60000;

  const origFetch = window.fetch ? window.fetch.bind(window) : null;
  const origSetInterval = window.setInterval.bind(window);
  const origClearInterval = window.clearInterval.bind(window);
  const origSetTimeout = window.setTimeout.bind(window);
  const origClearTimeout = window.clearTimeout.bind(window);

  // 1. Track live 10-second polling callbacks registered by Routes.tsx / hooks.
  const activeTenSecPolls = new Map();

  window.setInterval = function (handler, timeout, ...args) {
    const id = origSetInterval(handler, timeout, ...args);
    if (typeof handler === 'function' && Number(timeout) === 10000) {
      activeTenSecPolls.set(id, () => {
        try {
          handler(...args);
        } catch {
          /* ignore transient poll error */
        }
      });
    }
    return id;
  };

  window.clearInterval = function (id) {
    activeTenSecPolls.delete(id);
    return origClearInterval(id);
  };

  let lastReactPollAt = 0;
  let trailingReactPollTimer = 0;

  function runActivePollsNow() {
    lastReactPollAt = Date.now();
    if (!document.querySelector('.routes-management')) return;
    for (const fn of Array.from(activeTenSecPolls.values())) {
      fn();
    }
  }

  function triggerImmediateReactPoll() {
    const now = Date.now();
    const elapsed = now - lastReactPollAt;
    if (elapsed >= REACT_POLL_THROTTLE_MS) {
      if (trailingReactPollTimer) {
        origClearTimeout(trailingReactPollTimer);
        trailingReactPollTimer = 0;
      }
      runActivePollsNow();
      return;
    }
    if (!trailingReactPollTimer) {
      trailingReactPollTimer = origSetTimeout(() => {
        trailingReactPollTimer = 0;
        runActivePollsNow();
      }, Math.max(20, REACT_POLL_THROTTLE_MS - elapsed));
    }
  }

  // 2. Client-side tombstones, route metadata index, and orchestrator state.
  const inFlightDeletes = new Set();
  const clientDeletedIds = new Map(); // routeId -> expireAtMs
  const slugToRoute = new Map();      // slug -> { id, slug, name, enabled }
  const idToRoute = new Map();        // id -> { id, slug, name, enabled }

  const syncingIds = new Set();
  const serverDeletingIds = new Set();
  const routeErrors = new Map();      // String(routeId) -> error summary
  const watchedRouteIds = new Set();  // routes mutated during this page session

  let lastSeq = 0;
  let seqInitialized = false;
  let statePollTimer = 0;
  let stateFetchInFlight = false;
  let stateFetchQueued = false;
  let idlePollsRemaining = 0;
  let recentSaveState = null; // { routeId, routeName, phase: 'syncing'|'ok'|'err', message, at }
  let domSyncRaf = 0;
  let domSyncMicroQueued = false;
  const enqueueMicrotask = typeof queueMicrotask === 'function'
    ? queueMicrotask
    : (fn => Promise.resolve().then(fn));

  function getMountPrefix() {
    const p = window.location.pathname || '';
    return p === '/fl' || p.startsWith('/fl/') ? '/fl' : '';
  }

  function parseSameOriginApiPath(input) {
    let rawUrl = '';
    if (typeof input === 'string') {
      rawUrl = input;
    } else if (typeof URL !== 'undefined' && input instanceof URL) {
      rawUrl = input.href;
    } else if (typeof Request !== 'undefined' && input instanceof Request) {
      rawUrl = input.url;
    } else {
      return null;
    }
    let parsed;
    try {
      parsed = new URL(rawUrl, window.location.href);
    } catch {
      return null;
    }
    if (parsed.origin !== window.location.origin) return null;
    if (parsed.pathname.startsWith('/fl/api/')) {
      return '/api/' + parsed.pathname.slice(8);
    }
    if (parsed.pathname.startsWith('/api/')) {
      return parsed.pathname;
    }
    return null;
  }

  function getRequestMethod(input, init) {
    if (init && init.method) return String(init.method).toUpperCase();
    if (typeof Request !== 'undefined' && input instanceof Request && input.method) {
      return String(input.method).toUpperCase();
    }
    return 'GET';
  }

  function getActiveTombstones() {
    const now = Date.now();
    for (const [rid, exp] of clientDeletedIds.entries()) {
      if (now >= exp && !serverDeletingIds.has(rid)) {
        clientDeletedIds.delete(rid);
      }
    }
    if (!inFlightDeletes.size && !clientDeletedIds.size && !serverDeletingIds.size) {
      return null;
    }
    const merged = new Set(inFlightDeletes);
    for (const rid of clientDeletedIds.keys()) merged.add(rid);
    for (const rid of serverDeletingIds) merged.add(rid);
    return merged;
  }

  function recordRouteMeta(route) {
    if (!route || typeof route !== 'object') return;
    const id = Number(route.id);
    const slug = typeof route.slug === 'string' ? route.slug.trim() : '';
    if (!Number.isSafeInteger(id) || id <= 0) return;
    const entry = {
      id,
      slug,
      name: typeof route.name === 'string' ? route.name.trim() : '',
      enabled: Boolean(route.enabled),
    };
    const prev = idToRoute.get(id);
    if (prev && prev.slug && prev.slug !== slug) {
      slugToRoute.delete(prev.slug);
    }
    idToRoute.set(id, entry);
    if (slug) slugToRoute.set(slug, entry);
  }

  function cloneJsonHeaders(headers) {
    const next = new Headers(headers);
    next.delete('content-length');
    next.delete('content-encoding');
    if (!next.has('content-type')) {
      next.set('content-type', 'application/json; charset=utf-8');
    }
    return next;
  }

  function buildJsonResponse(res, payload) {
    return new Response(JSON.stringify(payload), {
      status: res.status,
      statusText: res.statusText,
      headers: cloneJsonHeaders(res.headers),
    });
  }

  function notifyParent(level, message) {
    const msg = typeof message === 'string' ? message.trim() : '';
    if (!msg || window.parent === window) return;
    try {
      window.parent.postMessage(
        { type: 'pulse:flux-notice', level, message: msg },
        window.location.origin
      );
    } catch {
      /* ignore postMessage errors */
    }
  }

  // 3. Orchestrator lightweight state polling (/fl/api/pulse-orchestrator-state).
  async function fetchOrchestratorState(isBootstrap) {
    if (!origFetch) return;
    if (stateFetchInFlight) {
      if (!isBootstrap) stateFetchQueued = true;
      return;
    }
    stateFetchInFlight = true;
    try {
      const prefix = getMountPrefix();
      const url = `${prefix}/api/pulse-orchestrator-state?since=${lastSeq}`;
      const res = await origFetch(url, {
        method: 'GET',
        credentials: 'same-origin',
        cache: 'no-store',
      });
      if (!res.ok) return;
      const ctype = (res.headers.get('content-type') || '').toLowerCase();
      if (!ctype.includes('application/json')) return;
      const data = await res.json();
      if (!data || typeof data !== 'object') return;

      const prevSyncCount = syncingIds.size;
      syncingIds.clear();
      if (Array.isArray(data.syncing_ids)) {
        for (const rawId of data.syncing_ids) {
          const rid = Number(rawId);
          if (Number.isSafeInteger(rid) && rid > 0) syncingIds.add(rid);
        }
      }

      serverDeletingIds.clear();
      if (Array.isArray(data.deleting_ids)) {
        const exp = Date.now() + TOMBSTONE_TTL_MS;
        for (const rawId of data.deleting_ids) {
          const rid = Number(rawId);
          if (Number.isSafeInteger(rid) && rid > 0) {
            serverDeletingIds.add(rid);
            clientDeletedIds.set(rid, exp);
          }
        }
      }

      routeErrors.clear();
      if (data.route_errors && typeof data.route_errors === 'object') {
        for (const [k, v] of Object.entries(data.route_errors)) {
          const msg = typeof v === 'string' ? v.trim() : '';
          if (msg) routeErrors.set(String(k), msg);
        }
      }

      let needImmediateReactRefresh = false;
      const events = Array.isArray(data.events) ? data.events : [];
      for (const ev of events) {
        if (!ev || typeof ev !== 'object') continue;
        const evSeq = Number(ev.seq);
        if (Number.isSafeInteger(evSeq) && evSeq > lastSeq) {
          lastSeq = evSeq;
        }
        if (isBootstrap && !seqInitialized && !watchedRouteIds.has(Number(ev.route_id))) {
          continue;
        }
        const rid = Number(ev.route_id);
        const rname = typeof ev.route_name === 'string' && ev.route_name.trim()
          ? ev.route_name.trim()
          : (idToRoute.get(rid)?.name || `#${rid}`);
        const evMsg = typeof ev.message === 'string' ? ev.message.trim() : '';

        if (ev.kind === 'apply_done') {
          needImmediateReactRefresh = true;
          routeErrors.delete(String(rid));
          if (recentSaveState && recentSaveState.routeId === rid) {
            recentSaveState = {
              routeId: rid,
              routeName: rname,
              phase: 'ok',
              message: evMsg || `链路 ${rname} 已自动下发并生效`,
              at: Date.now(),
            };
          }
        } else if (ev.kind === 'apply_error') {
          needImmediateReactRefresh = true;
          const errText = evMsg || `链路 ${rname} 自动下发未完全成功，请检查机器后点击「重新同步」`;
          routeErrors.set(String(rid), errText);
          if (recentSaveState && recentSaveState.routeId === rid) {
            recentSaveState = {
              routeId: rid,
              routeName: rname,
              phase: 'err',
              message: errText,
              at: Date.now(),
            };
          }
          notifyParent('error', errText);
        } else if (ev.kind === 'delete_leftovers') {
          const warnText = evMsg || `链路 ${rname} 已从面板移除，但部分离线节点存在远端转发残留`;
          notifyParent('warn', warnText);
        }
      }

      if (Number.isSafeInteger(Number(data.seq)) && Number(data.seq) > lastSeq) {
        lastSeq = Number(data.seq);
      }
      seqInitialized = true;

      if (recentSaveState && recentSaveState.phase === 'syncing' && !syncingIds.has(recentSaveState.routeId)) {
        const rid = recentSaveState.routeId;
        const rname = recentSaveState.routeName;
        const errMsg = routeErrors.get(String(rid)) || '';
        needImmediateReactRefresh = true;
        if (errMsg) {
          recentSaveState = {
            routeId: rid,
            routeName: rname,
            phase: 'err',
            message: errMsg,
            at: Date.now(),
          };
        } else {
          recentSaveState = {
            routeId: rid,
            routeName: rname,
            phase: 'ok',
            message: `链路 ${rname} 已自动下发并生效`,
            at: Date.now(),
          };
        }
      }

      if (prevSyncCount > 0 && syncingIds.size === 0) {
        needImmediateReactRefresh = true;
      }
      if (needImmediateReactRefresh) {
        triggerImmediateReactPoll();
      }
      scheduleDomSync();

      if (syncingIds.size > 0 || serverDeletingIds.size > 0) {
        ensureStatePolling(false);
      }
    } catch {
      /* ignore transient state endpoint error */
    } finally {
      stateFetchInFlight = false;
      if (stateFetchQueued) {
        stateFetchQueued = false;
        void fetchOrchestratorState(false);
      }
    }
  }

  function ensureStatePolling(kickNow) {
    idlePollsRemaining = 3;
    if (!statePollTimer) {
      statePollTimer = origSetInterval(async () => {
        await fetchOrchestratorState(false);
        if (syncingIds.size === 0 && serverDeletingIds.size === 0 && inFlightDeletes.size === 0) {
          idlePollsRemaining -= 1;
          if (idlePollsRemaining <= 0 && statePollTimer) {
            origClearInterval(statePollTimer);
            statePollTimer = 0;
          }
        } else {
          idlePollsRemaining = 3;
        }
      }, STATE_POLL_MS);
    }
    if (kickNow) {
      void fetchOrchestratorState(false);
    }
  }

  // 4. Wrap window.fetch for optimistic tombstones, route indexing & auto-apply triggers.
  if (origFetch) {
    window.fetch = async function (input, init) {
      const apiPath = parseSameOriginApiPath(input);
      if (!apiPath) {
        return origFetch(input, init);
      }
      const method = getRequestMethod(input, init);
      const routeIdMatch = /^\/api\/routes\/([1-9][0-9]*)$/.exec(apiPath);
      const routeActMatch = /^\/api\/routes\/([1-9][0-9]*)\/(apply|start|stop|verify)$/.exec(apiPath);

      if (method === 'DELETE' && routeIdMatch) {
        const delId = Number(routeIdMatch[1]);
        watchedRouteIds.add(delId);
        inFlightDeletes.add(delId);
        syncingIds.delete(delId);
        routeErrors.delete(String(delId));
        if (recentSaveState && recentSaveState.routeId === delId) {
          recentSaveState = null;
        }
        scheduleDomSync();
        try {
          const res = await origFetch(input, init);
          inFlightDeletes.delete(delId);
          if (res.ok || res.status === 404) {
            clientDeletedIds.set(delId, Date.now() + TOMBSTONE_TTL_MS);
            ensureStatePolling(true);
          }
          scheduleDomSync();
          return res;
        } catch (err) {
          inFlightDeletes.delete(delId);
          scheduleDomSync();
          throw err;
        }
      }

      const res = await origFetch(input, init);

      if ((method === 'POST' && apiPath === '/api/routes') || (method === 'PUT' && routeIdMatch)) {
        if (res.ok) {
          const autoApplyHdr = (res.headers.get('x-pulse-auto-apply') || '').trim().toLowerCase();
          try {
            const savedRoute = await res.clone().json();
            recordRouteMeta(savedRoute);
            const savedId = Number(savedRoute?.id);
            const savedName = typeof savedRoute?.name === 'string' ? savedRoute.name.trim() : '';
            if (Number.isSafeInteger(savedId) && savedId > 0) {
              watchedRouteIds.add(savedId);
              if (autoApplyHdr === 'queued') {
                syncingIds.add(savedId);
                routeErrors.delete(String(savedId));
                recentSaveState = {
                  routeId: savedId,
                  routeName: savedName || `#${savedId}`,
                  phase: 'syncing',
                  message: `链路 ${savedName || '#' + savedId} 已保存，正在自动同步下发转发规则…`,
                  at: Date.now(),
                };
                scheduleDomSync();
                ensureStatePolling(true);
              } else if (autoApplyHdr === 'skipped') {
                if (recentSaveState && recentSaveState.routeId === savedId) {
                  recentSaveState = null;
                }
                scheduleDomSync();
              }
            }
          } catch {
            /* ignore non-JSON payload */
          }
        }
        return res;
      }

      if (method === 'POST' && routeActMatch && res.ok) {
        const actId = Number(routeActMatch[1]);
        const actKind = routeActMatch[2];
        if (actKind === 'stop') {
          syncingIds.delete(actId);
          routeErrors.delete(String(actId));
          scheduleDomSync();
        } else if (actKind === 'apply' || actKind === 'start') {
          try {
            const body = await res.clone().json();
            const hops = Array.isArray(body?.hops)
              ? body.hops
              : (Array.isArray(body?.result?.hops) ? body.result.hops : null);
            const failed = actKind === 'start'
              ? body?.started === false
              : (Array.isArray(hops) && hops.some(h => Boolean(h?.error)));
            if (!failed) {
              routeErrors.delete(String(actId));
              scheduleDomSync();
            }
          } catch {
            /* ignore */
          }
        }
        return res;
      }

      if (method !== 'GET' || res.status !== 200) {
        return res;
      }
      const ctype = (res.headers.get('content-type') || '').toLowerCase();
      if (!ctype.includes('application/json')) {
        return res;
      }

      if (apiPath === '/api/routes') {
        try {
          const list = await res.clone().json();
          if (!Array.isArray(list)) return res;
          const tombstones = getActiveTombstones();
          let changed = false;
          const filtered = [];
          const seenSlugs = new Set();
          const seenIds = new Set();
          for (const item of list) {
            const rid = Number(item?.id);
            if (tombstones && tombstones.has(rid)) {
              changed = true;
              continue;
            }
            filtered.push(item);
            recordRouteMeta(item);
            if (Number.isSafeInteger(rid) && rid > 0) seenIds.add(rid);
            if (typeof item?.slug === 'string' && item.slug.trim()) {
              seenSlugs.add(item.slug.trim());
            }
          }
          for (const [s, meta] of Array.from(slugToRoute.entries())) {
            if (!seenSlugs.has(s) && !seenIds.has(meta.id)) {
              slugToRoute.delete(s);
            }
          }
          for (const idKey of Array.from(idToRoute.keys())) {
            if (!seenIds.has(idKey)) {
              idToRoute.delete(idKey);
            }
          }
          scheduleDomSync();
          return changed ? buildJsonResponse(res, filtered) : res;
        } catch {
          return res;
        }
      }

      const tombstones = getActiveTombstones();
      if (!tombstones || tombstones.size === 0) {
        return res;
      }

      if (apiPath === '/api/status' || apiPath === '/api/quotas') {
        try {
          const arr = await res.clone().json();
          if (!Array.isArray(arr)) return res;
          const filtered = arr.filter(item => !tombstones.has(Number(item?.route_id)));
          return filtered.length !== arr.length ? buildJsonResponse(res, filtered) : res;
        } catch {
          return res;
        }
      }

      if (apiPath === '/api/traffic') {
        try {
          const mapObj = await res.clone().json();
          if (!mapObj || typeof mapObj !== 'object' || Array.isArray(mapObj)) return res;
          let changed = false;
          for (const tid of tombstones) {
            const k = String(tid);
            if (Object.prototype.hasOwnProperty.call(mapObj, k)) {
              delete mapObj[k];
              changed = true;
            }
          }
          return changed ? buildJsonResponse(res, mapObj) : res;
        } catch {
          return res;
        }
      }

      if (apiPath === '/api/online-ips') {
        try {
          const payload = await res.clone().json();
          if (!payload || typeof payload !== 'object' || !payload.routes || typeof payload.routes !== 'object') {
            return res;
          }
          let changed = false;
          for (const tid of tombstones) {
            const k = String(tid);
            if (Object.prototype.hasOwnProperty.call(payload.routes, k)) {
              delete payload.routes[k];
              changed = true;
            }
          }
          return changed ? buildJsonResponse(res, payload) : res;
        } catch {
          return res;
        }
      }

      return res;
    };
  }

  // 5. React 19 safe DOM dataset synchronization across card, compact & list views.
  function extractSlugFromItem(itemEl) {
    const titleEl = itemEl.querySelector('.has-detail[title^="节点上的标识："]');
    if (!titleEl) return '';
    const rawTitle = titleEl.getAttribute('title') || '';
    const match = /^节点上的标识：([^\r\n]+)/.exec(rawTitle);
    return match ? match[1].trim() : '';
  }

  function extractHealthFromItem(itemEl, routeMeta) {
    const dot = itemEl.querySelector('.route-dot');
    if (dot) {
      if (dot.classList.contains('off')) return 'off';
      if (dot.classList.contains('down')) return 'down';
      if (dot.classList.contains('ok')) return 'ok';
      if (dot.classList.contains('unknown')) return 'unknown';
    }
    if (routeMeta && !routeMeta.enabled) return 'off';
    return 'unknown';
  }

  function setOrDeleteDataset(el, key, value) {
    if (!el) return;
    if (value) {
      if (el.dataset[key] !== value) el.dataset[key] = value;
    } else if (Object.prototype.hasOwnProperty.call(el.dataset, key)) {
      delete el.dataset[key];
    }
  }

  function syncTopSaveBanner(root) {
    const banner = root.querySelector(':scope > .banner');
    if (!banner) return;
    const bodyEl = banner.querySelector('.banner-body');
    if (!bodyEl) return;

    const rawText = (bodyEl.textContent || '').trim();
    const now = Date.now();
    if (recentSaveState && now - recentSaveState.at > SAVE_BANNER_TTL_MS) {
      recentSaveState = null;
    }

    const asksManualDeploy = rawText.includes('已创建，请执行下发') || rawText.includes('已更新，记得重新下发');
    const matchesRecentRenameTrap = Boolean(
      recentSaveState &&
      rawText.includes('已更新（仅名称变更') &&
      (recentSaveState.phase === 'syncing' || syncingIds.has(recentSaveState.routeId))
    );

    if (!asksManualDeploy && !matchesRecentRenameTrap) {
      setOrDeleteDataset(banner, 'pulseBannerTone', '');
      setOrDeleteDataset(bodyEl, 'pulseBodyText', '');
      return;
    }

    if (recentSaveState) {
      const rname = recentSaveState.routeName;
      if (syncingIds.has(recentSaveState.routeId) || recentSaveState.phase === 'syncing') {
        setOrDeleteDataset(banner, 'pulseBannerTone', 'syncing');
        setOrDeleteDataset(bodyEl, 'pulseBodyText', `链路 ${rname} 已保存，正在自动同步下发转发规则…`);
        return;
      }
      if (recentSaveState.phase === 'err') {
        setOrDeleteDataset(banner, 'pulseBannerTone', 'err');
        setOrDeleteDataset(bodyEl, 'pulseBodyText', recentSaveState.message);
        return;
      }
      if (recentSaveState.phase === 'ok') {
        setOrDeleteDataset(banner, 'pulseBannerTone', 'ok');
        setOrDeleteDataset(bodyEl, 'pulseBodyText', recentSaveState.message || `链路 ${rname} 已自动下发并生效`);
        return;
      }
    }

    const fallbackText = rawText
      .replace('已创建，请执行下发', '已保存，正在后台自动同步转发规则…')
      .replace('已更新，记得重新下发', '已更新，正在后台自动同步转发规则…');
    setOrDeleteDataset(banner, 'pulseBannerTone', syncingIds.size > 0 ? 'syncing' : 'ok');
    setOrDeleteDataset(bodyEl, 'pulseBodyText', fallbackText);
  }

  function syncRoutesDom() {
    domSyncRaf = 0;
    const root = document.querySelector('.routes-management');
    if (!root) return;

    syncTopSaveBanner(root);

    const tombstones = getActiveTombstones();
    const items = root.querySelectorAll('.route-card, .lane-row');
    for (const item of items) {
      const slug = extractSlugFromItem(item);
      const routeMeta = slug ? slugToRoute.get(slug) : null;
      const routeId = routeMeta ? routeMeta.id : 0;

      if (routeId && tombstones && tombstones.has(routeId)) {
        setOrDeleteDataset(item, 'pulseDeleting', '1');
        continue;
      }
      setOrDeleteDataset(item, 'pulseDeleting', '');

      const health = extractHealthFromItem(item, routeMeta);
      const isSyncing = Boolean(routeId && syncingIds.has(routeId));
      const errSummary = routeId ? (routeErrors.get(String(routeId)) || '') : '';

      const ticketState = item.querySelector('.ticket-state');
      const laneSub = item.querySelector('.lane-sub');
      const routeHead = item.querySelector('.route-head');

      setOrDeleteDataset(item, 'pulseSync', isSyncing ? 'applying' : '');
      setOrDeleteDataset(ticketState, 'pulseSync', isSyncing ? 'applying' : '');
      setOrDeleteDataset(laneSub, 'pulseSyncBadge', isSyncing ? '自动下发中…' : '');

      const showErrBadge = !isSyncing && Boolean(errSummary) && health !== 'off';
      setOrDeleteDataset(routeHead, 'pulseErrorBadge', showErrBadge ? '下发异常' : '');
      setOrDeleteDataset(laneSub, 'pulseErrorBadge', showErrBadge ? '下发异常' : '');

      const applyBtn = item.querySelector('.route-actions > .route-actions-main > button:first-child');
      if (!applyBtn) continue;

      const rawBtnText = (applyBtn.textContent || '').trim();
      if (rawBtnText.includes('处理中')) {
        setOrDeleteDataset(applyBtn, 'pulseApplyState', '');
        setOrDeleteDataset(applyBtn, 'pulseLabel', '');
        setOrDeleteDataset(applyBtn, 'pulseHasError', '');
        applyBtn.removeAttribute('aria-busy');
        continue;
      }

      if (isSyncing) {
        setOrDeleteDataset(applyBtn, 'pulseApplyState', 'syncing');
        setOrDeleteDataset(applyBtn, 'pulseLabel', '同步中…');
        setOrDeleteDataset(applyBtn, 'pulseHasError', '');
        applyBtn.setAttribute('aria-busy', 'true');
        applyBtn.setAttribute('title', '正在后台自动同步转发配置，请稍候…');
      } else if (health === 'off') {
        setOrDeleteDataset(applyBtn, 'pulseApplyState', 'stopped');
        setOrDeleteDataset(applyBtn, 'pulseLabel', '重下发');
        setOrDeleteDataset(applyBtn, 'pulseHasError', '');
        applyBtn.removeAttribute('aria-busy');
        applyBtn.setAttribute('title', '链路已停用，点「启动」恢复');
      } else if (health === 'ok' && !errSummary) {
        setOrDeleteDataset(applyBtn, 'pulseApplyState', 'synced');
        setOrDeleteDataset(applyBtn, 'pulseLabel', '重下发');
        setOrDeleteDataset(applyBtn, 'pulseHasError', '');
        applyBtn.removeAttribute('aria-busy');
        applyBtn.setAttribute('title', '转发规则已同步生效；点击可强制重新校验并同步远端配置');
      } else {
        setOrDeleteDataset(applyBtn, 'pulseApplyState', 'attention');
        setOrDeleteDataset(applyBtn, 'pulseLabel', errSummary || health === 'down' ? '重新同步' : '同步下发');
        setOrDeleteDataset(applyBtn, 'pulseHasError', errSummary ? '1' : '');
        applyBtn.removeAttribute('aria-busy');
        applyBtn.setAttribute(
          'title',
          errSummary ? `自动下发异常：${errSummary}（点击重试）` : '点击立即向各跳节点同步转发配置'
        );
      }
    }
  }

  function isButtonRouteSyncing(applyBtn) {
    if (!applyBtn) return false;
    if (applyBtn.dataset && applyBtn.dataset.pulseApplyState === 'syncing') return true;
    if (syncingIds.size === 0 || typeof applyBtn.closest !== 'function') return false;
    const itemEl = applyBtn.closest('.route-card, .lane-row');
    if (!itemEl) return false;
    const slug = extractSlugFromItem(itemEl);
    if (!slug) return false;
    const meta = slugToRoute.get(slug);
    return Boolean(meta && syncingIds.has(meta.id));
  }

  function scheduleDomSync() {
    if (!domSyncMicroQueued) {
      domSyncMicroQueued = true;
      enqueueMicrotask(() => {
        domSyncMicroQueued = false;
        syncRoutesDom();
      });
    }
    if (!domSyncRaf && typeof window.requestAnimationFrame === 'function') {
      let ranSync = false;
      const id = window.requestAnimationFrame(() => {
        ranSync = true;
        domSyncRaf = 0;
        syncRoutesDom();
      });
      if (!ranSync) {
        domSyncRaf = id || 1;
      }
    }
  }

  // Guard against duplicate clicks or Enter key presses while background auto-apply is active,
  // even before the first microtask/rAF stamps dataset.pulseApplyState onto newly mounted DOM.
  document.addEventListener(
    'click',
    function (e) {
      const target = e.target;
      if (!target || typeof target.closest !== 'function') return;
      const applyBtn = target.closest('.routes-management .route-actions-main > button:first-child');
      if (applyBtn && isButtonRouteSyncing(applyBtn)) {
        e.preventDefault();
        e.stopImmediatePropagation();
      }
    },
    true
  );

  function bootDomObserver() {
    if (!document.documentElement) return;
    const observer = new MutationObserver(scheduleDomSync);
    observer.observe(document.documentElement, {
      childList: true,
      subtree: true,
      characterData: true,
    });
    scheduleDomSync();
    void fetchOrchestratorState(true);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bootDomObserver, { once: true });
  } else {
    bootDomObserver();
  }
})();
