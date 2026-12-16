"""Single synthetic entitlement, pinned before admission. No external ledger input."""
import sqlite3
from contextlib import closing, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

from cryptogenesis import certified_time, ledger, wallet
from cryptogenesis.codec import loads
from port import c, digest, policy
from proof_mirror import raw, require

REWARD = 100


def account(record):
    # Independent of wallet, portal instance and credential rotation.
    return 'legacy-' + digest(dict(domain='legacy-slot-TEST-v1', chain=record['chain'],
                                   slot=record['slot']))[:48]


def grant(chain, record, public):
    require(chain.chain_id == record['chain'] and chain.genesis['native_asset'] ==
            dict(symbol='TEST', decimals=0), 'Wrong TEST history')
    return chain.transaction('sponsor_account', 'sponsor',
                             dict(account=account(record), amount=REWARD, policy=public))


def challenge(record, body):
    return b'GENESIS-LEGACY/recognize/TEST/v1\0' + raw(dict(record=record, body=body))


def request(chain, record, holder, keys):
    body = grant(chain, record, policy(keys))
    return dict(body=body, recognition=holder.sign(challenge(record, body)).hex(),
                proof=wallet.sign_message(c, keys, ledger.proof_message(body)))


def reserve(db, bank, record, req):
    """Commit one exact signed envelope before replying. Never re-sign a retry."""
    body = req['body']
    public = body['payload']['policy']
    owner = account(record)
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(record['holder'])).verify(
            bytes.fromhex(req['recognition']), challenge(record, body))
    except InvalidSignature as exc:
        raise ValueError('Unrecognized holder') from exc
    with closing(sqlite3.connect(db, timeout=30)) as con, con:
        con.execute('PRAGMA synchronous=FULL')
        con.execute('BEGIN IMMEDIATE')
        con.execute('CREATE TABLE IF NOT EXISTS grants (owner TEXT PRIMARY KEY, item BLOB NOT NULL)')
        row = con.execute('SELECT item FROM grants WHERE owner=?', (owner,)).fetchone()
        if row:
            item = loads(row[0])
            require(item['body'] == body and item['proof'] == req['proof'], 'Already reserved')
            return item
        require(body == grant(bank.current, record, public), 'Unexpected grant')
        bank.current._authorize(public, req['proof'], ledger.proof_message(body),
                                bank.current.state['retired_families'], all_keys=True)
        item = ledger.envelope(body, wallet.sign_message(c, bank.keys['sponsor'],
                                                       ledger.tx_message(body)), proof=req['proof'])
        certified_time.preview_at_head(bank.current, [item])
        con.execute('INSERT INTO grants VALUES (?,?)', (owner, raw(item)))
        return item


@contextmanager
def portal(admit):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            self.connection.settimeout(10)
            try:
                n = int(self.headers.get('Content-Length', '0'))
                require(self.path == '/claim' and 0 < n <= 131072 and
                        self.headers.get('Content-Type') == 'application/json', 'Bad request')
                data = raw(admit(loads(self.rfile.read(n))))
            except (TypeError, KeyError, ValueError):
                self.send_error(409)
                return
            self.send_response(200)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()
