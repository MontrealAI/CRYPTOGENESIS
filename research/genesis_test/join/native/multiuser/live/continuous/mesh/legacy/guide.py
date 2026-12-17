"""One local rehearsal, rendered server-side. Only the current action can advance it."""
from contextlib import contextmanager
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from string import Template
import sys
from threading import Condition, Thread

PAGE = Template(Path(__file__).with_name('guide.html').read_text())
LABELS = [('Claim 100 TEST', 'Réclamer 100 TEST'), ('Restore my wallet', 'Restaurer mon portefeuille'),
          ('Send 5 TEST', 'Envoyer 5 TEST')]


class Guide:
    def __init__(self):
        self.lock = Condition()
        self.log = []
        self.step_id = 0
        self.waiting = False
        self.result = None

    def step(self, en, fr, confirm):
        with self.lock:
            self.log.append((en, fr))
            if confirm:
                self.step_id += 1
                self.waiting = True
                self.lock.wait_for(lambda: not self.waiting)

    def advance(self, n):
        with self.lock:
            if not self.waiting or n != str(self.step_id):
                return False
            self.waiting = False
            self.lock.notify_all()
            return True

    def finish(self, report):
        with self.lock:
            self.result = report
            print('Ctrl+C · Close / Fermer', file=sys.stderr, flush=True)
            self.lock.wait_for(lambda: False)

    def render(self, fr):
        def tr(en, french):
            return french if fr else en
        with self.lock:
            i = self.step_id
            done = bool(self.result)
            busy = not self.waiting and not done
            lang = 'fr' if fr else 'en'
            timeline = ''.join(f'<li>{escape(row[fr])}</li>' for row in self.log[1:])
            action = ''
            if self.waiting:
                action = (f'<form method="post" action="/{lang}/{i}">'
                          f'<button>{LABELS[i-1][fr]} &nbsp; →</button></form>')
            if busy:
                action = '<p role="status">◌ &nbsp; ' + tr('Verifying…', 'Vérification…') + '</p>'
            if done:
                for key, title in [('claim', tr('Claim', 'Récompense')), ('payment', tr('Payment', 'Paiement'))]:
                    tx = self.result[key]['tx']
                    action += f'<details><summary>{title} · #{self.result[key]["height"]}</summary><code>{tx}</code></details>'
            return PAGE.substitute(lang=lang, other='en' if fr else 'fr',
                refresh='<meta http-equiv="refresh" content="2">' if busy else '',
                title=tr('Claim once.<br>Verify anywhere.', 'Une seule demande.<br>Vérifiable partout.'),
                subtitle=tr('One local simulation. Synthetic identity. TEST has no monetary value.',
                            'Simulation locale. Identité fictive. TEST sans valeur monétaire.'),
                note=tr('This trial uses temporary wallets on this computer. Never enter a real key.',
                        'Cet essai utilise des portefeuilles temporaires sur cet ordinateur. Ne saisissez aucune clé réelle.'),
                phase=tr('Finalized', 'Finalisé') if done else f'{i} / 3', timeline=timeline, action=action)


@contextmanager
def guided(enabled, fr):
    if not enabled:
        yield None
        return
    guide = Guide()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.headers.get('Host') != host or self.path not in ('/en', '/fr'):
                return self.send_error(404)
            page = guide.render(self.path == '/fr').encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Security-Policy',
                             "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'")
            self.send_header('Content-Length', str(len(page)))
            self.end_headers()
            self.wfile.write(page)

        def do_POST(self):
            if (self.headers.get('Host') != host or self.headers.get('Origin') != 'http://'+host or
                    self.path[:4] not in ('/fr/', '/en/') or not guide.advance(self.path[4:])):
                return self.send_error(409)
            self.send_response(303)
            self.send_header('Location', self.path[:3])
            self.end_headers()

    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        host = f'127.0.0.1:{server.server_port}'
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            print('http://'+host+('/fr' if fr else '/en'), file=sys.stderr, flush=True)
            yield guide
        finally:
            server.shutdown()
            thread.join()
