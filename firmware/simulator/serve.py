"""Serve the web simulator locally (WebAssembly cannot load from file://).

    python firmware/simulator/serve.py [port] [--no-browser] [--host ADDR]

Regenerates manifest.json, serves the firmware/ folder with caching off (edit a .py
file and reload the page), and opens http://localhost:<port>/simulator/.
--host 0.0.0.0 listens on all interfaces, for a container (`docker run -p`); the default is
127.0.0.1, this machine only.
"""
import http.server
import os
import sys
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'tools'))
import make_manifest  # noqa: E402

PORT = next((int(a) for a in sys.argv[1:] if a.isdigit()), 8000)
HOST = sys.argv[sys.argv.index('--host') + 1] if '--host' in sys.argv[:-1] else '127.0.0.1'
ROOT = os.path.abspath(os.path.join(HERE, '..'))


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = dict(http.server.SimpleHTTPRequestHandler.extensions_map,
                          **{'.mjs': 'text/javascript', '.wasm': 'application/wasm', '.webp': 'image/webp',
                             '.py': 'text/plain; charset=utf-8'})

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def do_GET(self):
        if self.path.split('?')[0].endswith('/manifest.json'):
            make_manifest.build()                       # always current
        super().do_GET()

    def log_message(self, fmt, *args):
        pass


make_manifest.build()
url = 'http://localhost:%d/simulator/' % PORT
with http.server.ThreadingHTTPServer((HOST, PORT), Handler) as httpd:
    print('S100 simulator at', url, '(Ctrl+C to stop)')
    if '--no-browser' not in sys.argv:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
