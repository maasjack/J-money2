"""Exercise the installed CGI against an isolated backend, never NAS data."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

root = Path(__file__).resolve().parents[1]
source_version = json.loads((root / 'goldnest/app/www/version.json').read_text())['version']
package_path = Path(sys.argv[1]) if len(sys.argv) > 1 else root / f'dist/goldnest-{source_version}-arm.fpk'
with tempfile.TemporaryDirectory() as directory:
    stage = Path(directory)
    with tarfile.open(package_path) as package:
        manifest = dict(line.split('=', 1) for line in package.extractfile('manifest').read().decode().splitlines())
        manifest = {k.strip(): v.strip() for k, v in manifest.items()}
        payload = package.extractfile('app.tgz').read()
        assert hashlib.md5(payload).hexdigest() == manifest['checksum']
        with tarfile.open(fileobj=io.BytesIO(payload)) as app:
            app.extractall(stage)
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    server = subprocess.Popen([sys.executable, str(stage / 'server/server.py'), '--port', str(port), '--data-dir', str(stage / 'data')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    def request(path, data=None, token=None, ip='192.168.1.20'):
        body = json.dumps(data, ensure_ascii=False).encode() if data is not None else b''
        env = dict(os.environ, REQUEST_URI='/cgi/ThirdParty/goldnest/index.cgi' + path, REQUEST_METHOD='POST' if data is not None else 'GET', CONTENT_LENGTH=str(len(body)), CONTENT_TYPE='application/json', TRIM_SERVICE_PORT=str(port), REMOTE_ADDR=ip)
        if token:
            env['HTTP_X_GOLDNEST_TOKEN'] = token
        result = subprocess.run([str(stage / 'ui/index.cgi')], env=env, input=body, capture_output=True, check=True)
        headers, content = result.stdout.split(b'\r\n\r\n', 1)
        return dict(line.split(': ', 1) for line in headers.decode().split('\r\n')), content

    def direct_json(path, data=None, token=None):
        body = json.dumps(data).encode() if data is not None else None
        headers = {'Content-Type': 'application/json'}
        if token:
            headers['X-Goldnest-Token'] = token
        req = Request(f'http://127.0.0.1:{port}{path}', body, headers)
        try:
            response = urlopen(req, timeout=5)
        except HTTPError as error:
            return error.code, None
        with response:
            assert response.headers.get('Cache-Control') == 'no-store'
            return response.status, json.load(response)

    def direct_appearance(data=None, token=None):
        status, payload = direct_json('/api/appearance', data=data, token=token)
        return status, payload['data'] if payload else None

    try:
        for _ in range(100):
            try:
                with socket.create_connection(('127.0.0.1', port), timeout=.1): break
            except OSError: time.sleep(.05)
        entry = json.loads((stage / 'ui/config').read_text())['.url']['goldnest.Application']
        assert entry['title'] == '金窝'
        assert entry['protocol'] == '' and entry['port'] == ''
        assert entry['type'] == 'iframe' and entry['url'] == '/cgi/ThirdParty/goldnest/index.cgi/'
        headers, content = request('/')
        version = manifest['version']
        assert manifest['appname'] == 'goldnest' and manifest['display_name'] == '金窝'
        assert headers['Status'].startswith('200') and f'content="{version}"'.encode() in content
        assert request('/favicon.svg')[0]['Status'].startswith('200')
        assert request('/favicon.ico')[0]['Status'].startswith('200')
        assert json.loads(request('/version.json')[1])['version'] == version
        assert request('/api/load')[0]['Status'].startswith('401')
        assert json.loads(request('/api/auth/status')[1])['pinSet'] is False
        setup_headers, setup_body = request('/api/auth/setup', {'pin': '2580'})
        assert setup_headers['Status'].startswith('200')
        token = json.loads(setup_body)['token']
        assert request('/api/load', token=token, ip='10.0.0.5')[0]['Status'].startswith('401')
        other_token = json.loads(request('/api/auth/verify', {'pin': '2580'}, ip='10.0.0.5')[1])['token']
        assert request('/api/load', token=other_token, ip='10.0.0.5')[0]['Status'].startswith('200')
        direct_token = direct_json('/api/auth/verify', {'pin': '2580'})[1]['token']

        revision = request('/api/load', token=token)[0]['X-Ledger-Revision']
        csv = 'id,date,account,balance\n1,2026-11-07,测试,123\n'
        assert json.loads(request('/api/save', {'content': csv, 'revision': revision}, token=token)[1])['ok']
        assert request('/api/load', token=token)[1].decode() == csv
        assert request('/api/save', {'content': 'stale', 'revision': revision}, token=token)[0]['Status'].startswith('409')
        devices = {'devices': [{'id': 'test', 'name': '测试设备'}]}
        assert json.loads(request('/api/devices', devices, token=token)[1])['ok']
        assert json.loads(request('/api/devices', token=token)[1])['data'] == devices
        assert request('/../manifest', token=token)[0]['Status'].startswith('404')
        print('PASS packaged CGI: PIN gate, network scope, page/version, UTF-8 ledger save/load, revision conflict, devices save/load, path rejection and checksum')

        appearance_path = '/api/appearance'
        appearance_file = stage / 'data/appearance.json'
        assert direct_appearance(token=direct_token) == (200, None)
        assert json.loads(request(appearance_path, token=token)[1])['data'] is None
        assert not appearance_file.exists()
        saved = {'style': 'paper', 'mode': 'dark'}
        assert json.loads(request(appearance_path + '?initialize=1', saved, token=token)[1])['data'] == saved
        assert direct_appearance(token=direct_token) == (200, saved)
        assert json.loads(request(appearance_path + '?initialize=1', {'mode': 'light'}, token=token)[1])['data'] == saved
        assert direct_appearance({'style': 'clarity'}, token=direct_token) == (200, {'style': 'clarity', 'mode': 'dark'})
        assert direct_appearance({'mode': 'automatic'}, token=direct_token) == (400, None)
        assert direct_appearance({'style': 'paper', 'devices': []}, token=direct_token) == (400, None)
        saved = {'style': 'clarity', 'mode': 'light'}
        assert json.loads(request(appearance_path, {'mode': 'light'}, token=token)[1])['data'] == saved
        assert direct_appearance(token=direct_token) == (200, saved)
        assert json.loads(appearance_file.read_text()) == saved
        assert request('/api/load', token=token)[1].decode() == csv
        assert json.loads(request('/api/devices', token=token)[1])['data'] == devices
        print('PASS packaged appearance: shared between both entries, initializes once, validates and merges changes, persists separately')

        metal_response = json.loads(request('/api/metals', token=token)[1])
        assert metal_response['ok'] and metal_response['data']['items'] == []
        metal_revision = metal_response['data']['revision']
        item = {'name': '测试手镯', 'material': 'Au999', 'weight': '30.125', 'holder': '', 'cost': None, 'purchaseDate': '2020-05-01'}
        headers, body = request('/api/metals', {'revision': metal_revision, 'action': 'upsert', 'item': item}, token=token)
        assert headers['Status'].startswith('200')
        saved_response = json.loads(body)
        saved_metal = saved_response['data']
        assert saved_response['history'][0] == {'date': '2020-05-01', 'cents': 0, 'missing': 1}
        assert saved_metal['items'][0]['name'] == item['name']
        with urlopen(Request(f'http://127.0.0.1:{port}/api/metals', headers={'X-Goldnest-Token': direct_token})) as response:
            direct_metal = json.load(response)
            assert direct_metal['data']['items'] == saved_metal['items']
            assert direct_metal['history'] == saved_response['history']
        assert request('/api/metals', {'revision': metal_revision, 'action': 'delete', 'id': saved_metal['items'][0]['id']}, token=token)[0]['Status'].startswith('409')
        assert (stage / 'data/metals/metals.json').is_file()
        assert request('/api/load', token=token)[1].decode() == csv

        jpeg_bytes = b'\xff\xd8\xff\xe0' + b'\x00' * 64 + b'\xff\xd9'
        jpeg_b64 = base64.b64encode(jpeg_bytes).decode('ascii')
        p_headers, p_body = request('/api/metals', {'revision': saved_metal['revision'], 'action': 'photo-add', 'id': saved_metal['items'][0]['id'], 'photo': {'type': 'image/jpeg', 'data': jpeg_b64}}, token=token)
        assert p_headers['Status'].startswith('200')
        photo_id = json.loads(p_body)['data']['items'][0]['photos'][0]['id']
        img_headers, img_body = request('/api/metals/photo?id=' + photo_id, token=token)
        assert img_headers['Status'].startswith('200') and img_headers['Content-Type'] == 'image/jpeg' and img_body == jpeg_bytes
        backup_data = json.loads(request('/api/metals/backup', token=token)[1])['data']
        assert backup_data['photoFiles'][photo_id] == jpeg_b64
        print('PASS packaged metals: CGI and direct access share per-item records, purchase-date history, photos and backup, revision conflicts and NAS persistence')

        dp_headers, dp_body = request('/api/devices/photo', {'action': 'add', 'id': 'test', 'photo': {'type': 'image/jpeg', 'data': jpeg_b64}}, token=token)
        assert dp_headers['Status'].startswith('200')
        dev_photo_id = json.loads(dp_body)['data']['devices'][0]['photos'][0]['id']
        d_img_headers, d_img_body = request('/api/devices/photo?id=' + dev_photo_id, token=token)
        assert d_img_headers['Status'].startswith('200') and d_img_headers['Content-Type'] == 'image/jpeg' and d_img_body == jpeg_bytes
        dev_backup = json.loads(request('/api/devices/backup', token=token)[1])['data']
        assert dev_backup['photoFiles'][dev_photo_id] == jpeg_b64
        rm_headers, rm_body = request('/api/devices/photo', {'action': 'remove', 'id': 'test', 'photoId': dev_photo_id}, token=token)
        assert rm_headers['Status'].startswith('200') and json.loads(rm_body)['data']['devices'][0]['photos'] == []
        assert request('/api/devices/photo?id=' + dev_photo_id, token=token)[0]['Status'].startswith('404')
        imp_headers, imp_body = request('/api/devices/import', dev_backup, token=token)
        assert imp_headers['Status'].startswith('200') and len(json.loads(imp_body)['data']['devices'][0]['photos']) == 1
        assert request('/api/devices/photo?id=' + dev_photo_id, token=token)[1] == jpeg_bytes
        print('PASS packaged devices: CGI photo add/fetch/remove, backup with photoFiles and import restore')
    finally:
        server.terminate()
        server.wait()
