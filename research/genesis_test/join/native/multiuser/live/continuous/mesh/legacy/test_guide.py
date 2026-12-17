"""Run the real loopback guide, switching languages and resubmitting an old action."""
import re
import signal
import subprocess
import sys
import time
from http.client import HTTPConnection
from pathlib import Path


def exercise():
    proc = subprocess.Popen([sys.executable, Path(__file__).with_name('trial.py'), '--web'],
                            stderr=subprocess.PIPE, text=True)
    try:
        origin = proc.stderr.readline().strip().removesuffix('/en')
        assert origin.startswith('http://127.0.0.1:')
        def fetch(path, method='GET', code=200, site=origin):
            conn = HTTPConnection(origin[7:], timeout=5)
            try:
                conn.request(method, path, headers={'Origin': site})
                response = conn.getresponse()
                assert response.status == code, response.status
                return response.read().decode()
            finally:
                conn.close()
        for lang, n, text in [('en', 1, 'Claim 100 TEST'), ('fr', 2, 'Restaurer mon portefeuille'),
                              ('en', 3, 'Send 5 TEST'), ('fr', 4, 'Finalisé')]:
            for _ in range(240):
                page = fetch('/'+lang)
                if text in page:
                    break
                time.sleep(.5)
            assert text in page
            if n == 4:
                assert len(re.findall(r'<code>[0-9a-f]{64}</code>', page)) == 2
                assert '93 TEST' in page and '107 TEST' in page and '100 TEST' in page
                break
            action = f'/{lang}/{n}'
            assert f'action="{action}"' in page
            fetch(action, 'POST', 409, 'null')
            fetch(action, 'POST', 303)
            fetch(action, 'POST', 409)
        print('EN → FR → EN → FR • 3 actions • repeated and foreign-origin POST refused • 2 receipt IDs')
    finally:
        if proc.poll() is None:
            proc.send_signal(signal.SIGINT)
        _, log = proc.communicate(timeout=15)
        if proc.returncode not in (-signal.SIGINT, 130):
            print(log, file=sys.stderr)


if __name__ == '__main__':
    exercise()
