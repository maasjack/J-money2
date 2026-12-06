#!/usr/bin/env python3
"""Same-origin fnOS entry; proxy only this application's HTTP routes."""
import http.client
import http.cookies
import os
import sys
from urllib.parse import urlsplit

PREFIX = '/cgi/ThirdParty/goldnest/index.cgi'

def main():
    uri = urlsplit(os.environ.get('REQUEST_URI', PREFIX + '/'))
    path = uri.path
    if path == PREFIX or path.startswith(PREFIX + '/'):
        path = path[len(PREFIX):] or '/'
    else:
        path = os.environ.get('PATH_INFO', '/')
    if path == '/':
        path = '/pages/index.html'
    method = os.environ.get('REQUEST_METHOD', 'GET')
    allowed = {
        '/pages/index.html', '/version.json', '/favicon.svg', '/favicon.ico', '/apple-touch-icon.png',
        '/api/auth/status', '/api/auth/setup', '/api/auth/verify', '/api/auth/change', '/api/auth/forget-devices',
        '/api/load', '/api/save', '/api/devices', '/api/devices/photo', '/api/devices/backup', '/api/devices/import', '/api/appearance',
        '/api/metals', '/api/metals/refresh', '/api/metals/photo', '/api/metals/backup',
    }
    if path not in allowed or method not in {'GET', 'POST'}:
        sys.stdout.write('Status: 404 Not Found\r\nContent-Type: text/plain\r\n\r\nNot Found')
        return
    connection = http.client.HTTPConnection('127.0.0.1', int(os.environ.get('TRIM_SERVICE_PORT', '9080')), timeout=30)
    try:
        length = int(os.environ.get('CONTENT_LENGTH') or '0')
        body = sys.stdin.buffer.read(length) if length else None
        headers = {'Content-Type': os.environ.get('CONTENT_TYPE', 'application/json')}
        token = os.environ.get('HTTP_X_GOLDNEST_TOKEN', '').strip()
        if not token:
            raw_cookie = os.environ.get('HTTP_COOKIE', '')
            if raw_cookie:
                cookie = http.cookies.SimpleCookie()
                try:
                    cookie.load(raw_cookie)
                    if 'goldnest_token' in cookie:
                        token = cookie['goldnest_token'].value.strip()
                except http.cookies.CookieError:
                    pass
        if token:
            headers['X-Goldnest-Token'] = token
        forwarded = os.environ.get('HTTP_X_FORWARDED_FOR', '').split(',')[0].strip()
        client_ip = forwarded or os.environ.get('HTTP_X_REAL_IP', '').strip() or os.environ.get('REMOTE_ADDR', '').strip()
        if client_ip:
            headers['X-Goldnest-Client-IP'] = client_ip
        user_agent = os.environ.get('HTTP_USER_AGENT', '').strip()
        if user_agent:
            headers['User-Agent'] = user_agent
        connection.request(method, path + ('?' + uri.query if uri.query else ''), body=body, headers=headers)
        response = connection.getresponse()
        data = response.read()
        output = [f'Status: {response.status} {response.reason}', f'Content-Length: {len(data)}', 'Cache-Control: no-store']
        for key in ('Content-Type', 'X-Ledger-Revision'):
            value = response.getheader(key)
            if value is not None:
                output.append(f'{key}: {value}')
        sys.stdout.buffer.write(('\r\n'.join(output) + '\r\n\r\n').encode() + data)
    except (OSError, ValueError, http.client.HTTPException):
        sys.stdout.write('Status: 502 Bad Gateway\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n金窝服务暂不可用，请确认应用已启动。')
    finally:
        connection.close()

if __name__ == '__main__':
    main()
