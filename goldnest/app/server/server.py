#!/usr/bin/env python3
"""金窝 (Goldnest) — HTTP server + 飞牛本地数据持久化"""

import http.cookies
import http.server
import json
import hashlib
import os
import sys
import argparse
import urllib.parse
from datetime import datetime
from auth import AuthStore, network_key
from devices import DeviceStore
from metals import MetalStore

parser = argparse.ArgumentParser()
parser.add_argument('--port', type=int, default=9080)
parser.add_argument('--data-dir', type=str, default=None)
args = parser.parse_args()

PORT = args.port
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = args.data_dir or os.path.normpath(os.path.join(BASE_DIR, '..', '..', 'data'))
CSV_FILE = os.path.join(DATA_DIR, 'data.csv')
WWW_DIR = os.path.normpath(os.path.join(BASE_DIR, '..', 'www'))

# 设备管家：独立设备库，与资产 data.csv 完全隔离（独立目录、独立文件、独立导入导出）
DEVICES_DIR = os.path.join(DATA_DIR, 'devices')
DEVICES_FILE = os.path.join(DEVICES_DIR, 'devices.json')

APPEARANCE_FILE = os.path.join(DATA_DIR, 'appearance.json')
DEFAULT_APPEARANCE = {'style': 'classic', 'mode': 'light'}
APPEARANCE_VALUES = {'style': ('classic', 'clarity', 'paper'), 'mode': ('light', 'dark')}

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(DEVICES_DIR, exist_ok=True)
metals = MetalStore(DATA_DIR)
auth = AuthStore(DATA_DIR)
devices_store = DeviceStore(DATA_DIR)

LOG = sys.stderr

def log(msg):
    ts = datetime.now().strftime('%H:%M:%S')
    LOG.write(f"[{ts}] {msg}\n")
    LOG.flush()

log(f"SERVER_START port={PORT} data_dir={DATA_DIR} csv={CSV_FILE} www={WWW_DIR}")

MIME_TYPES = {
    '.html': 'text/html; charset=utf-8',
    '.css': 'text/css; charset=utf-8',
    '.js': 'application/javascript; charset=utf-8',
    '.json': 'application/json',
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.svg': 'image/svg+xml',
    '.ico': 'image/x-icon',
    '.webp': 'image/webp',
}


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        log(f"HTTP {self.command} {self.path} <- {self.client_address[0]}")

    def _network(self):
        peer = self.client_address[0]
        if peer in ('127.0.0.1', '::1', '::ffff:127.0.0.1'):
            forwarded = self.headers.get('X-Goldnest-Client-IP', '').strip()
            if forwarded:
                return network_key(forwarded)
        return network_key(peer)

    def _token(self):
        token = self.headers.get('X-Goldnest-Token', '').strip()
        if token:
            return token
        raw_cookie = self.headers.get('Cookie', '')
        if raw_cookie:
            cookie = http.cookies.SimpleCookie()
            try:
                cookie.load(raw_cookie)
                if 'goldnest_token' in cookie:
                    return cookie['goldnest_token'].value.strip()
            except http.cookies.CookieError:
                pass
        return ''

    def _json(self, data, status=200, revision=None, no_store=False):
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        if revision is not None:
            self.send_header('X-Ledger-Revision', revision)
        if revision is not None or no_store:
            self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        log(f"JSON_RESPONSE {len(body)} bytes")

    def _binary(self, content, mime):
        self.send_response(200)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(content)

    def _file(self, filepath):
        ext = os.path.splitext(filepath)[1].lower()
        ct = MIME_TYPES.get(ext, 'application/octet-stream')
        try:
            with open(filepath, 'rb') as f:
                body = f.read()
            self.send_response(200)
            self.send_header('Content-Type', ct)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            log(f"FILE_SERVE {filepath} {len(body)} bytes ct={ct}")
        except FileNotFoundError:
            log(f"FILE_NOT_FOUND {filepath}")
            # SPA fallback
            idx = os.path.join(WWW_DIR, 'pages', 'index.html')
            try:
                with open(idx, 'rb') as f:
                    body = f.read()
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                log(f"FALLBACK_INDEX {idx} {len(body)} bytes")
            except FileNotFoundError:
                log(f"FALLBACK_INDEX_NOT_FOUND {idx}")
                self.send_error(404)

    def do_GET(self):
        if self.path.startswith('/api/'):
            self._api('GET')
            return
        fp = self.path if self.path != '/' else '/pages/index.html'
        full = os.path.normpath(os.path.join(WWW_DIR, fp.lstrip('/')))
        log(f"STATIC_GET path={self.path} full={full} match={full.startswith(WWW_DIR)}")
        if full.startswith(WWW_DIR):
            self._file(full)
        else:
            log(f"FORBIDDEN path={self.path} full={full} www={WWW_DIR}")
            self.send_error(403)

    def do_POST(self):
        if self.path.startswith('/api/'):
            self._api('POST')
        else:
            self.send_error(404)

    def do_OPTIONS(self):
        if self.path.startswith('/api/'):
            self.send_response(204)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type')
            self.end_headers()
            log("OPTIONS_OK")
        else:
            self.send_error(404)

    def _api(self, method):
        # Quote fetching runs in a worker. File mutations share one lock.
        with metals.lock:
            self._api_locked(method)

    def _api_locked(self, method):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        def body():
            l = int(self.headers.get('Content-Length', 0))
            if l > 64 * 1024 * 1024:
                raise ValueError('请求内容过大')
            return self.rfile.read(l).decode('utf-8') if l else '{}'

        log(f"API {method} {path}")

        try:
            network = self._network()
            token = self._token()
            label = self.headers.get('User-Agent', '')

            if path.startswith('/api/auth/'):
                if path == '/api/auth/status' and method == 'GET':
                    self._json(auth.status(token, network), no_store=True)
                    return
                if method == 'POST' and path in ('/api/auth/setup', '/api/auth/verify', '/api/auth/change', '/api/auth/forget-devices'):
                    try:
                        payload = json.loads(body())
                    except ValueError:
                        payload = None
                    if not isinstance(payload, dict):
                        self._json({'ok': False, 'error': '请求格式错误'}, status=400, no_store=True)
                        return
                    if path == '/api/auth/setup':
                        res, status = auth.setup(payload.get('pin'), token, network, label)
                    elif path == '/api/auth/verify':
                        res, status = auth.verify(payload.get('pin'), token, network, label)
                    elif path == '/api/auth/change':
                        res, status = auth.change(payload.get('oldPin'), payload.get('newPin'), token, network, label)
                    else:
                        res, status = auth.forget_others(token, network)
                    self._json(res, status=status, no_store=True)
                    return
                self._json({'ok': False, 'error': 'Auth API not found'}, status=404, no_store=True)
                return

            if not auth.authorize(token, network):
                self._json({'ok': False, 'authRequired': True, 'pinSet': auth.pin_set(), 'error': '请输入 PIN 解锁'}, status=401, no_store=True)
                return

            metals.recover_members()
            if path == '/api/metals/photo' and method == 'GET':
                qs = urllib.parse.parse_qs(parsed.query)
                pid = (qs.get('id') or [''])[0]
                try:
                    content, mime = metals.photo_bytes(pid)
                except (ValueError, FileNotFoundError):
                    self._json({'ok': False, 'error': '照片不存在'}, status=404, no_store=True)
                    return
                self._binary(content, mime)
                return
            if path == '/api/metals/backup' and method == 'GET':
                self._json({'ok': True, 'data': metals.backup()}, no_store=True)
                return
            if path == '/api/metals':
                if method == 'GET':
                    self._json(metals.response(), no_store=True)
                else:
                    try:
                        payload = json.loads(body())
                        if not isinstance(payload, dict):
                            raise ValueError('贵金属请求格式错误')
                        result, status = metals.mutate(payload)
                    except (ValueError, KeyError, TypeError) as error:
                        self._json({'ok': False, 'error': str(error) or '贵金属数据格式错误'}, status=400)
                        return
                    self._json(result, status=status, no_store=True)
                return
            if path == '/api/metals/refresh' and method == 'POST':
                self._json(metals.refresh(), no_store=True)
                return
            if path == '/api/appearance':
                changes = None
                if method == 'POST':
                    try:
                        changes = json.loads(body())
                    except ValueError:
                        changes = None
                    if not isinstance(changes, dict) or not changes or any(
                        value not in APPEARANCE_VALUES.get(key, ()) for key, value in changes.items()
                    ):
                        self._json({'ok': False, 'error': '外观偏好格式错误'}, status=400)
                        return
                try:
                    with open(APPEARANCE_FILE, encoding='utf-8') as f:
                        current = json.load(f)
                except FileNotFoundError:
                    current = None
                # The HTTP server processes requests serially, so initialization and merging
                # see the result of the previous write, including writes through the CGI.
                if changes is not None and (current is None or parsed.query != 'initialize=1'):
                    current = {**DEFAULT_APPEARANCE, **(current or {}), **changes}
                    tmp = APPEARANCE_FILE + '.tmp'
                    with open(tmp, 'w', encoding='utf-8') as f:
                        json.dump(current, f)
                    os.replace(tmp, APPEARANCE_FILE)
                self._json({'ok': True, 'data': current}, no_store=True)
                return

            if path == '/api/load' and method == 'GET':
                if os.path.exists(CSV_FILE):
                    with open(CSV_FILE, 'r', encoding='utf-8') as f:
                        content = f.read()
                    revision = hashlib.sha256(content.encode('utf-8')).hexdigest()
                    log(f"API_LOAD_OK {len(content)} chars, {content.count(chr(10))} lines")
                    self.send_response(200)
                    self.send_header('X-Ledger-Revision', revision)
                    self.send_header('Cache-Control', 'no-store')
                    self.send_header('Content-Type', 'text/csv; charset=utf-8')
                    self.send_header('Access-Control-Allow-Origin', '*')
                    b = content.encode('utf-8')
                    self.send_header('Content-Length', str(len(b)))
                    self.end_headers()
                    self.wfile.write(b)
                else:
                    log("API_LOAD_EMPTY no file")
                    self._json({'ok': True, 'empty': True}, revision=hashlib.sha256(b'').hexdigest())
                return

            if path == '/api/save' and method == 'POST':
                try:
                    b = body()
                    data = json.loads(b)
                except Exception as e:
                    log(f"API_SAVE_PARSE_ERROR {e}")
                    data = {}
                if not isinstance(data, dict):
                    self._json({'ok': False, 'error': '请求格式错误'}, status=400)
                    return
                current = ''
                if os.path.exists(CSV_FILE):
                    with open(CSV_FILE, 'r', encoding='utf-8') as f:
                        current = f.read()
                revision = hashlib.sha256(current.encode('utf-8')).hexdigest()
                if data.get('revision') != revision:
                    self._json({'ok': False, 'error': '账本版本已变化，请刷新后重试'}, status=409)
                    return
                content = data.get('content', '')
                if not isinstance(content, str) or not content.strip():
                    log("API_SAVE_EMPTY_CONTENT")
                    self._json({'ok': False, 'error': '内容为空'})
                    return
                members_changed = metals.save_ledger(current, content, data.get('memberRename'))
                log(f"API_SAVE_OK {len(content)} chars")
                metal_response = metals.response() if members_changed else None
                self._json({'ok': True, 'revision': hashlib.sha256(content.encode('utf-8')).hexdigest(),
                            'metals': metal_response['data'] if metal_response else None,
                            'metalHistory': metal_response['history'] if metal_response else None})
                return

            if path == '/api/devices/photo':
                if method == 'GET':
                    qs = urllib.parse.parse_qs(parsed.query)
                    pid = (qs.get('id') or [''])[0]
                    try:
                        content, mime = devices_store.photo_bytes(pid)
                    except (ValueError, FileNotFoundError):
                        self._json({'ok': False, 'error': '照片不存在'}, status=404, no_store=True)
                        return
                    self._binary(content, mime)
                    return
                if method == 'POST':
                    try:
                        payload = json.loads(body())
                    except ValueError:
                        payload = None
                    if not isinstance(payload, dict):
                        self._json({'ok': False, 'error': '请求格式错误'}, status=400, no_store=True)
                        return
                    try:
                        action = payload.get('action')
                        if action == 'add':
                            state = devices_store.add_photo(payload.get('id'), payload.get('photo'))
                        elif action == 'remove':
                            state = devices_store.remove_photo(payload.get('id'), payload.get('photoId'))
                        else:
                            raise ValueError('未知照片操作')
                    except ValueError as err:
                        self._json({'ok': False, 'error': str(err)}, status=400, no_store=True)
                        return
                    self._json({'ok': True, 'data': state}, no_store=True)
                    return

            if path == '/api/devices/backup' and method == 'GET':
                self._json({'ok': True, 'data': devices_store.backup()}, no_store=True)
                return

            if path == '/api/devices/import' and method == 'POST':
                try:
                    payload = json.loads(body())
                except ValueError:
                    payload = None
                if not isinstance(payload, dict):
                    self._json({'ok': False, 'error': '请求格式错误'}, status=400, no_store=True)
                    return
                try:
                    state = devices_store.import_backup(payload)
                except ValueError as err:
                    self._json({'ok': False, 'error': str(err)}, status=400, no_store=True)
                    return
                self._json({'ok': True, 'data': state}, no_store=True)
                return

            if path == '/api/devices' and method == 'GET':
                loaded = devices_store.load()
                if loaded is not None:
                    self._json({'ok': True, 'data': loaded})
                else:
                    log("API_DEVICES_EMPTY no file")
                    self._json({'ok': True, 'data': None})
                return

            if path == '/api/devices' and method == 'POST':
                b = body()
                try:
                    payload = json.loads(b)
                except Exception as e:
                    log(f"API_DEVICES_PARSE_ERROR {e}")
                    self._json({'ok': False, 'error': '数据格式错误'})
                    return
                try:
                    devices_store.save(payload)
                except ValueError as err:
                    log("API_DEVICES_BAD_SHAPE")
                    self._json({'ok': False, 'error': str(err)})
                    return
                log(f"API_DEVICES_SAVE_OK {len(b)} chars, {len(payload['devices'])} devices")
                self._json({'ok': True})
                return

            log(f"API_404 {method} {path}")
            self._json({'ok': False, 'error': 'API not found'})
        except Exception as e:
            import traceback
            log(f"API_EXCEPTION {path}: {traceback.format_exc()}")
            self._json({'ok': False, 'error': str(e)}, status=500 if path.startswith('/api/metals') or path.startswith('/api/auth/') or path.startswith('/api/devices/') or path == '/api/appearance' else 200)


if __name__ == '__main__':
    import socketserver
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(('0.0.0.0', PORT), Handler) as httpd:
        log(f"LISTENING on 0.0.0.0:{PORT}")
        httpd.serve_forever()
