# -*- coding: utf-8 -*-
"""带 CORS 的本地文件服务，供浏览器页面上下文 fetch 注入文件用。"""
import http.server
import socketserver
import os
import sys

PORT = 8931
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # YuProject


class CORSHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', '*')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    # 接收浏览器反向推送的转换结果: POST /upload/<name>
    def do_POST(self):
        if self.path.startswith('/upload/'):
            name = os.path.basename(self.path[len('/upload/'):])
            dest = os.path.join(ROOT, 'models', name)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            length = int(self.headers.get('Content-Length', 0))
            with open(dest, 'wb') as f:
                f.write(self.rfile.read(length))
            self.send_response(200)
            self.send_header('Content-Type', 'text/plain')
            self.end_headers()
            self.wfile.write(b'saved ' + name.encode())
            print(f'[saved] {dest} ({length} bytes)')
        else:
            self.send_response(404)
            self.end_headers()


if __name__ == '__main__':
    os.chdir(ROOT)
    with socketserver.ThreadingTCPServer(('0.0.0.0', PORT), CORSHandler) as httpd:
        print(f'CORS server on 0.0.0.0:{PORT}, root={ROOT}')
        httpd.serve_forever()
