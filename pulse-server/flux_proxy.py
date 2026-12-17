"""Single-port HTTP, SSE, and WebSocket reverse proxy for the built-in forwarding engine."""
from __future__ import annotations

import http.client
import socket
import threading
from http.server import BaseHTTPRequestHandler
from typing import Any
from urllib.parse import urlsplit

MAX_PROXY_BODY_BYTES = 32 * 1024 * 1024
MAX_PROXY_HEADER_BYTES = 65536
MAX_PROXY_TUNNELS = 128
TUNNEL_IDLE_TIMEOUT = 120.0

_HOP_BY_HOP_HEADERS = frozenset({
    'connection',
    'keep-alive',
    'proxy-authenticate',
    'proxy-authorization',
    'te',
    'trailers',
    'transfer-encoding',
    'upgrade',
})

_STRIP_REQUEST_HEADERS = _HOP_BY_HOP_HEADERS | frozenset({
    'x-pulse-bridge-ts',
    'x-pulse-bridge-sig',
    'x-pulse-embed',
    'x-forwarded-prefix',
})

_STRIP_RESPONSE_HEADERS = _HOP_BY_HOP_HEADERS | frozenset({
    'server',
    'date',
})


class FluxTunnelTracker:
    """Track active long-lived SSE and WebSocket proxy sockets for clean shutdown."""

    def __init__(self, server: Any, max_tunnels: int = MAX_PROXY_TUNNELS) -> None:
        """Bind tunnel lifecycle tracking to the owning PulseServer instance."""
        self._server = server
        self._max_tunnels = max_tunnels
        self._lock = threading.Lock()
        self._stopping = False
        self._pairs: set[tuple[socket.socket, Any]] = set()

    def acquire(self, client_sock: socket.socket, upstream_obj: Any) -> bool:
        """Register a detached client/upstream socket pair if capacity permits."""
        with self._lock:
            if self._stopping or len(self._pairs) >= self._max_tunnels:
                return False
            self._pairs.add((client_sock, upstream_obj))
            return True

    def release(self, pair: tuple[socket.socket, Any]) -> None:
        """Unregister and close both sides of a finished tunnel."""
        with self._lock:
            self._pairs.discard(pair)
        client_sock, upstream_obj = pair
        _close_quietly(upstream_obj)
        try:
            self._server.shutdown_request(client_sock)
        except OSError:
            _close_quietly(client_sock)

    def stop(self) -> None:
        """Force-close all active tunnels when the HTTP server shuts down."""
        with self._lock:
            self._stopping = True
            pairs = list(self._pairs)
            self._pairs.clear()
        for client_sock, upstream_obj in pairs:
            _shutdown_socket(client_sock)
            _close_quietly(upstream_obj)
            try:
                self._server.shutdown_request(client_sock)
            except OSError:
                _close_quietly(client_sock)


def _shutdown_socket(sock: Any) -> None:
    if isinstance(sock, socket.socket):
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass


def _close_quietly(obj: Any) -> None:
    if isinstance(obj, socket.socket):
        _shutdown_socket(obj)
    elif isinstance(obj, http.client.HTTPConnection):
        if obj.sock is not None:
            _shutdown_socket(obj.sock)
    try:
        obj.close()
    except OSError:
        pass


def is_internal_bridge_path(path: str) -> bool:
    """Return True for internal HMAC bridge endpoints that must never be exposed externally."""
    return (
        path in ('/api/internal', '/fl/api/internal')
        or path.startswith('/api/internal/')
        or path.startswith('/fl/api/internal/')
    )


_FORWARDER_EXACT_COMPAT_PATHS = frozenset({
    '/api/agent/ws',
    '/api/agent/binary',
    '/api/enroll/key',
    '/api/enroll/realm',
    '/api/enroll/report',
    '/telegram',
    '/telegram/',
    '/uninstall.sh',
})


def resolve_flux_proxy_route(
    path: str,
    *,
    has_public_asset: bool = False,
) -> tuple[str, str, bool] | None:
    """Map an incoming request path to a built-in forwarder proxy action.

    Returns a tuple of ``(kind, target_path, embed)`` where ``kind`` is
    ``'redirect'`` or ``'proxy'``, or ``None`` when the path belongs to Pulse.
    """
    if path == '/fl':
        return ('redirect', '/fl/', True)
    if path.startswith('/fl/'):
        stripped = path[3:] or '/'
        return ('proxy', stripped, True)
    if (
        path in _FORWARDER_EXACT_COMPAT_PATHS
        or path.startswith('/sub/')
        or path.startswith('/telegram/')
        or path.startswith('/api/telegram/')
    ):
        return ('proxy', path, False)
    if path.startswith('/assets/') and not has_public_asset:
        return ('proxy', path, False)
    return None


def _is_public_only_host(handler: Any) -> bool:
    """Return True when dual-domain isolation is active and the Host is the public front-end."""
    server = handler.server
    admin_raw = getattr(server, '_admin_url', None)
    if not admin_raw:
        return False
    pub_host = (urlsplit(server.public_url).netloc or '').lower()
    adm_host = (urlsplit(admin_raw).netloc or '').lower()
    if not pub_host or pub_host == adm_host:
        return False
    req_host = (
        handler.headers.get('X-Forwarded-Host')
        or handler.headers.get('Host')
        or ''
    ).split(',', 1)[0].strip().lower()
    if not req_host:
        return False
    if req_host == pub_host:
        return True
    pub_hostname = pub_host.split(':', 1)[0]
    adm_hostname = adm_host.split(':', 1)[0]
    req_hostname = req_host.split(':', 1)[0]
    return pub_hostname != adm_hostname and req_hostname == pub_hostname


def _upstream_endpoint(base_url: str) -> tuple[str, int]:
    parsed = urlsplit(base_url)
    host = parsed.hostname or '127.0.0.1'
    port = parsed.port or (443 if parsed.scheme == 'https' else 7800)
    return host, port


def _forwarded_meta(handler: Any) -> tuple[str, str, str]:
    client_ip = handler.client_ip() if hasattr(handler, 'client_ip') else (
        handler.client_address[0] if handler.client_address else '127.0.0.1'
    )
    raw_proto = (handler.headers.get('X-Forwarded-Proto') or '').split(',', 1)[0].strip().lower()
    if raw_proto in ('http', 'https'):
        proto = raw_proto
    else:
        admin_url = getattr(handler.server, 'admin_url', '')
        proto = 'https' if str(admin_url).startswith('https://') else 'http'
    raw_host = (
        handler.headers.get('X-Forwarded-Host')
        or handler.headers.get('Host')
        or urlsplit(getattr(handler.server, 'admin_url', 'http://127.0.0.1')).netloc
    ).split(',', 1)[0].strip()
    return client_ip, proto, raw_host


def _is_websocket_upgrade(handler: BaseHTTPRequestHandler) -> bool:
    conn_hdr = (handler.headers.get('Connection') or '').lower()
    upg_hdr = (handler.headers.get('Upgrade') or '').strip().lower()
    return 'upgrade' in conn_hdr and upg_hdr == 'websocket'


def _read_request_body(handler: BaseHTTPRequestHandler) -> bytes:
    te = (handler.headers.get('Transfer-Encoding') or '').strip().lower()
    if te == 'chunked':
        chunks: list[bytes] = []
        total = 0
        while True:
            line = handler.rfile.readline(4096)
            if not line:
                break
            size_str = line.split(b';', 1)[0].strip()
            size = int(size_str, 16)
            if size == 0:
                while True:
                    trailer = handler.rfile.readline(4096)
                    if trailer in (b'', b'\r\n', b'\n'):
                        break
                break
            total += size
            if total > MAX_PROXY_BODY_BYTES:
                raise ValueError('请求体超出代理限额')
            chunks.append(handler.rfile.read(size))
            crlf = handler.rfile.read(2)
            if len(crlf) < 2:
                break
        return b''.join(chunks)

    raw_len = handler.headers.get('Content-Length')
    if not raw_len:
        return b''
    size = int(raw_len.strip())
    if size < 0 or size > MAX_PROXY_BODY_BYTES:
        raise ValueError('请求体超出代理限额')
    return handler.rfile.read(size) if size > 0 else b''


def _send_proxy_error(handler: Any, status: int, message: str) -> None:
    handler.reply(status, {'error': message})


def handle_flux_proxy(handler: Any, route: tuple[str, str, bool]) -> None:
    """Proxy an incoming request to the built-in forwarding engine over loopback."""
    kind, target_path, embed = route
    if embed and _is_public_only_host(handler):
        _send_proxy_error(handler, 404, '页面或接口不存在')
        return

    query = urlsplit(handler.path).query
    if kind == 'redirect':
        loc = f'{target_path}?{query}' if query else target_path
        handler.send_response(308)
        handler.send_header('Location', loc)
        handler.send_header('Content-Length', '0')
        handler.send_header('Cache-Control', 'no-store')
        handler.end_headers()
        return

    upstream_target = f'{target_path}?{query}' if query else target_path
    if _is_websocket_upgrade(handler):
        _proxy_websocket(handler, upstream_target, embed=embed)
        return
    _proxy_http(handler, upstream_target, embed=embed)


def _proxy_http(handler: Any, upstream_target: str, *, embed: bool) -> None:
    try:
        body = _read_request_body(handler)
    except ValueError as exc:
        _send_proxy_error(handler, 413, str(exc))
        return

    up_host, up_port = _upstream_endpoint(handler.server.flux_bridge.base_url)
    client_ip, proto, fwd_host = _forwarded_meta(handler)

    conn = http.client.HTTPConnection(up_host, up_port, timeout=120.0)
    try:
        conn.connect()
        conn.putrequest(handler.command, upstream_target, skip_host=True, skip_accept_encoding=True)
        sent_host = False
        for k, v in handler.headers.items():
            lk = k.lower()
            if lk in _STRIP_REQUEST_HEADERS or lk in ('content-length', 'x-real-ip', 'x-forwarded-for', 'x-forwarded-proto', 'x-forwarded-host'):
                continue
            if lk == 'host':
                sent_host = True
            conn.putheader(k, v)
        if not sent_host:
            conn.putheader('Host', fwd_host or f'{up_host}:{up_port}')
        conn.putheader('X-Real-IP', client_ip)
        conn.putheader('X-Forwarded-For', client_ip)
        conn.putheader('X-Forwarded-Proto', proto)
        if fwd_host:
            conn.putheader('X-Forwarded-Host', fwd_host)
        if embed:
            conn.putheader('X-Pulse-Embed', '1')
            conn.putheader('X-Forwarded-Prefix', '/fl')
        if body or handler.command in ('POST', 'PUT', 'PATCH'):
            conn.putheader('Content-Length', str(len(body)))
        conn.endheaders(body if body else None)
        resp = conn.getresponse()
    except OSError:
        _close_quietly(conn)
        _send_proxy_error(handler, 502, '转发引擎暂不可用')
        return

    ctype = (resp.getheader('Content-Type') or '').lower()
    is_sse = resp.status == 200 and ctype.startswith('text/event-stream') and handler.command != 'HEAD'
    if is_sse:
        _detach_sse_stream(handler, conn, resp)
        return

    try:
        has_len = resp.getheader('Content-Length') is not None
        handler.send_response(resp.status)
        for k, v in resp.msg.items():
            if k.lower() in _STRIP_RESPONSE_HEADERS:
                continue
            handler.send_header(k, v)
        if not has_len:
            handler.send_header('Connection', 'close')
            handler.close_connection = True
        handler.end_headers()
        if handler.command != 'HEAD':
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                handler.wfile.write(chunk)
    finally:
        _close_quietly(conn)


def _detach_sse_stream(
    handler: Any,
    conn: http.client.HTTPConnection,
    resp: http.client.HTTPResponse,
) -> None:
    tracker: FluxTunnelTracker = handler.server.flux_tunnels
    client_sock: socket.socket = handler.connection
    if not tracker.acquire(client_sock, conn):
        _close_quietly(conn)
        _send_proxy_error(handler, 503, '实时事件流连接已满')
        return

    pair = (client_sock, conn)
    try:
        handler.send_response(resp.status)
        for k, v in resp.msg.items():
            lk = k.lower()
            if lk in _STRIP_RESPONSE_HEADERS or lk == 'content-length':
                continue
            handler.send_header(k, v)
        handler.send_header('Cache-Control', 'no-cache')
        handler.send_header('X-Accel-Buffering', 'no')
        handler.send_header('Connection', 'close')
        handler.end_headers()
        handler.wfile.flush()
    except OSError:
        tracker.release(pair)
        return

    handler._sse_detached = True
    handler.close_connection = True
    try:
        client_sock.settimeout(TUNNEL_IDLE_TIMEOUT)
        if conn.sock is not None:
            conn.sock.settimeout(TUNNEL_IDLE_TIMEOUT)
    except OSError:
        tracker.release(pair)
        return

    def pump_sse() -> None:
        try:
            while True:
                chunk = resp.read1(16384)
                if not chunk:
                    break
                client_sock.sendall(chunk)
        except (OSError, http.client.HTTPException, ValueError):
            pass
        finally:
            tracker.release(pair)

    threading.Thread(target=pump_sse, name='pulse-flux-sse', daemon=True).start()


def _proxy_websocket(handler: Any, upstream_target: str, *, embed: bool) -> None:
    up_host, up_port = _upstream_endpoint(handler.server.flux_bridge.base_url)
    client_ip, proto, fwd_host = _forwarded_meta(handler)
    try:
        up_sock = socket.create_connection((up_host, up_port), timeout=15.0)
        up_sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    except OSError:
        _send_proxy_error(handler, 502, '转发引擎暂不可用')
        return

    lines = [f'{handler.command} {upstream_target} HTTP/1.1']
    sent_host = False
    for k, v in handler.headers.items():
        lk = k.lower()
        if lk in (
            'x-pulse-bridge-ts', 'x-pulse-bridge-sig', 'x-pulse-embed',
            'x-forwarded-prefix', 'x-real-ip', 'x-forwarded-for',
            'x-forwarded-proto', 'x-forwarded-host',
        ) or '\r' in k or '\n' in k or '\r' in v or '\n' in v:
            continue
        if lk == 'host':
            sent_host = True
        lines.append(f'{k}: {v}')
    if not sent_host:
        lines.append(f'Host: {fwd_host or f"{up_host}:{up_port}"}')
    lines.append(f'X-Real-IP: {client_ip}')
    lines.append(f'X-Forwarded-For: {client_ip}')
    lines.append(f'X-Forwarded-Proto: {proto}')
    if fwd_host:
        lines.append(f'X-Forwarded-Host: {fwd_host}')
    if embed:
        lines.append('X-Pulse-Embed: 1')
        lines.append('X-Forwarded-Prefix: /fl')
    raw_req = ('\r\n'.join(lines) + '\r\n\r\n').encode('latin-1', errors='replace')

    try:
        up_sock.sendall(raw_req)
        buf = bytearray()
        while b'\r\n\r\n' not in buf:
            piece = up_sock.recv(4096)
            if not piece:
                raise ConnectionError('Upstream closed before handshake')
            buf.extend(piece)
            if len(buf) > MAX_PROXY_HEADER_BYTES:
                raise ValueError('Upstream handshake header too large')
    except (OSError, ValueError):
        _close_quietly(up_sock)
        _send_proxy_error(handler, 502, '转发引擎握手失败')
        return

    hdr_end = buf.index(b'\r\n\r\n') + 4
    raw_hdr = bytes(buf[:hdr_end])
    leftover = bytes(buf[hdr_end:])
    status_line = raw_hdr.split(b'\r\n', 1)[0].decode('latin-1', errors='replace')
    parts = status_line.split(' ', 2)
    status_code = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else 502

    client_sock: socket.socket = handler.connection
    handler.close_connection = True

    if status_code != 101:
        try:
            client_sock.sendall(raw_hdr)
            if leftover:
                client_sock.sendall(leftover)
            up_sock.settimeout(2.0)
            while True:
                more = up_sock.recv(16384)
                if not more:
                    break
                client_sock.sendall(more)
        except OSError:
            pass
        finally:
            _close_quietly(up_sock)
        return

    tracker: FluxTunnelTracker = handler.server.flux_tunnels
    if not tracker.acquire(client_sock, up_sock):
        _close_quietly(up_sock)
        return

    pair = (client_sock, up_sock)
    try:
        client_sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        client_sock.settimeout(TUNNEL_IDLE_TIMEOUT)
        up_sock.settimeout(TUNNEL_IDLE_TIMEOUT)
        client_sock.sendall(raw_hdr)
        if leftover:
            client_sock.sendall(leftover)
    except OSError:
        tracker.release(pair)
        return

    handler._sse_detached = True

    def run_tunnel() -> None:
        def upstream_to_client() -> None:
            try:
                while True:
                    data = up_sock.recv(32768)
                    if not data:
                        break
                    client_sock.sendall(data)
            except OSError:
                pass
            finally:
                _shutdown_socket(client_sock)
                _shutdown_socket(up_sock)

        reader = threading.Thread(target=upstream_to_client, name='pulse-flux-ws-rx', daemon=True)
        reader.start()
        try:
            while True:
                data = client_sock.recv(32768)
                if not data:
                    break
                up_sock.sendall(data)
        except OSError:
            pass
        finally:
            _shutdown_socket(up_sock)
            _shutdown_socket(client_sock)
            reader.join(timeout=2.0)
            tracker.release(pair)

    threading.Thread(target=run_tunnel, name='pulse-flux-ws-tx', daemon=True).start()
