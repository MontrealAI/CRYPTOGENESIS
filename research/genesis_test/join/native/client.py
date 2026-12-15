"""Playwright drives the static application. No transaction or signing endpoints."""
import contextlib, functools, http.server, os, threading
from playwright.sync_api import sync_playwright

class Static(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass

@contextlib.contextmanager
def browser():
    with http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Static,directory='web')) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                b=p.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--disable-gpu'])
                page=b.new_page()
                page.on('console',lambda msg:print(msg.text[:200],flush=True))
                page.goto('http://127.0.0.1:%s/'%server.server_port)
                yield page,b.version
                b.close()
        finally:
            server.shutdown()
