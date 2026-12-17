"""GENESIS LEGACY ∞ • single-host synthetic TEST, no external endpoints."""
import argparse
import json
import lzma
import os
import secrets
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptogenesis import certified_time, ledger, wallet
from network import Network
from port import c, digest, fresh, policy, transaction_id
from proofs import receipt, respond, restore
from proof_mirror import cid, raw, require, publish
from recognition import account, grant, portal, reserve
from wallet_test_client import expect_refusal

HERE = Path(__file__).resolve().parent


def post(port, req, status=200):
    client = HTTPConnection('127.0.0.1', port, timeout=35)
    try:
        client.request('POST', '/claim', raw(req), {'Content-Type': 'application/json'})
        response = client.getresponse()
        require(response.status == status, f'Unexpected portal status {response.status}')
        if status == 200:
            return json.loads(response.read())
    finally:
        client.close()


def offline(port):
    try:
        post(port, {})
    except ConnectionRefusedError:
        return
    raise ValueError('Portal still listening')


def mesh(anchor, final=False):
    publish(Path('target.json'), raw(anchor))
    args = ['node', str(HERE/'discover.mjs')] + (['--final'] if final else [])
    return json.loads(subprocess.check_output(args, timeout=200))


@contextmanager
def client():
    with subprocess.Popen([sys.executable, HERE/'wallet_test_client.py', 'restore'],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
        def exchange(value):
            p.stdin.write(raw(value) + b'\n')
            p.stdin.flush()
            line = p.stdout.readline()
            require(line, 'Restored wallet stopped')
            return json.loads(line)
        try:
            yield exchange
            require(p.wait(timeout=10) == 0, 'Wallet exit')
        finally:
            if p.poll() is None:
                p.kill()


def run(net, args, output, guide=None):
    def say(en, fr, confirm=False):
        print(fr if args.fr else en, file=sys.stderr, flush=True)
        if guide:
            guide.step(en, fr, confirm)
        elif confirm and args.interactive:
            input('Entrée pour continuer · Ctrl+C pour quitter ' if args.fr else
                  'Press Enter to continue · Ctrl+C to quit ')

    bank = net.bank
    say('GENESIS LEGACY ∞   •   Local rehearsal · valueless TEST',
        'GENESIS LEGACY ∞   •   Répétition locale · TEST sans valeur')
    origin = net.certify(bank.pay('alice', 'bob', 1))
    # Pin a fictitious earlier membership before the applicant can choose a wallet.
    prior = Ed25519PrivateKey.generate()
    record = dict(chain=origin['pins']['chain'], slot=secrets.token_hex(32),
                  holder=prior.public_key().public_bytes_raw().hex())
    password = secrets.token_urlsafe(32)
    say('Claim 100 TEST with a synthetic identity?', 'Réclamer 100 TEST avec une identité fictive ?', True)
    first = json.loads(subprocess.check_output([sys.executable, HERE/'wallet_test_client.py', 'claim'],
                       input=raw(dict(anchor=origin, password=password, record=record,
                                      credential=prior.private_bytes_raw().hex())), timeout=90))
    del prior
    req = first['claim']
    owner = account(record)
    db = Path('reservations.sqlite')
    # The test authority enrolled exactly one synthetic holder out of band.
    def admit(body):
        return reserve(db, bank, record, body)

    with portal(admit) as port:
        post(port, dict(req, recognition='00'*64), 409)
        post(port, dict(req, proof={}), 409)
        with ThreadPoolExecutor(2) as pool:
            one, two = pool.map(lambda _: post(port, req), range(2))
        require(one == two, 'Ambiguous claim')
        post(port, first['alternate'], 409)
        claim = net.certify(one)
        require(post(port, req) == one, 'Lost confirmation')
        doc, _, rows = restore(Path('survivor'), claim)
        ticket = dict(owner=owner, policy=digest(req['body']['payload']['policy']),
                      tx=transaction_id(one), chain=record['chain'])
        reward = receipt(doc, rows, ticket)
    offline(port)
    require(admit(req) == one, 'Reopened reservation mismatch')
    expect_refusal(lambda: certified_time.preview_at_head(bank.current, [one]))
    # Fresh nonce and fresh wallet cannot create the same account a second time.
    other = fresh()
    body = grant(bank.current, record, policy(other))
    duplicate = ledger.envelope(body, wallet.sign_message(c, bank.keys['sponsor'], ledger.tx_message(body)),
                                proof=wallet.sign_message(c, other, ledger.proof_message(body)))
    expect_refusal(lambda: certified_time.preview_at_head(bank.current, [duplicate]))
    db.unlink()
    del first, req, admit, record
    say('Certified at #2 · Portal offline. Recover on a clean client?',
        'Récompense certifiée au bloc 2 · Portail fermé. Restaurer le portefeuille ?', True)
    # Make the current balance observably different from the historical receipt.
    target = net.certify(bank.pay('alice', owner, 7))
    offline(port)
    with client() as exchange:
        nonce = exchange(dict(anchor=target, password=password))['nonce']
        paths = mesh(target)
        answer = respond(bank, target, nonce)
        verified = exchange(answer)['verified']
        require(verified == dict(receipt=reward, height=3, balance=107), 'Balance mismatch')
        say('Direct + relay verified · Reward 100 TEST · Balance 107 TEST at #3',
            'Preuves directe et relayée vérifiées · Récompense 100 TEST · Solde 107 TEST au bloc 3')
        say('Send 5 TEST to Bob? Fee 9 TEST · Remaining 93 TEST',
            'Envoyer 5 TEST à Bob ? Frais de 9 TEST · Solde prévu de 93 TEST', True)
        payment = exchange(dict(to='bob', amount=5, fee=9))
        final = net.certify(payment['item'])
        final_path = mesh(final, True)
        result = exchange(final)
    offline(port)
    doc, _, rows = restore(Path('final-reader'), final)
    require(receipt(doc, rows, ticket) == reward and rows[-1]['ids'] == [payment['tx']]
            and result['settlement'] == rows[-1]['settlements'][0] and result['balance'] == 93
            and rows[-1]['accounts'][owner] == [93, 1] and rows[-1]['accounts']['bob'] == [106, 0]
            and rows[-1]['accounts']['fees'][0] == 41
            and all(sum(v[0] for v in row['accounts'].values()) == 10000 for row in rows), 'Accounting')
    say('Finalized at #4 · 93 TEST · Original claim verified again',
        'Paiement finalisé au bloc 4 · 93 TEST · Reçu initial vérifié à nouveau')
    report = dict(scope='loopback / synthetic / valueless TEST', physical_field=False,
                  anchor=final, claim=reward, paths=paths, current_at_recovery=verified,
                  payment=dict(result, tx=payment['tx'], receipt=cid(
                      raw(doc['receipts'][-1])), transport=final_path),
                  admissions=dict(concurrent=2, signed_envelopes=1, post_commit_retry=True,
                                  registration_count=1, portal_connection_refused=True),
                  checks=['historical signature', 'new wallet proof', 'competing wallet', 'native replay',
                          'fresh nonce duplicate account', 'wrong password', 'damaged backup',
                          'wrong receipt ID', 'wrong challenge', 'expired answer', 'one witness',
                          'previous checkpoint'], fees=41, total=10000)
    if output:
        import hashlib
        archive = lzma.compress(raw(doc))
        report['archive_sha256'] = hashlib.sha256(archive).hexdigest()
        report['live_proof_sha256'] = hashlib.sha256(raw(dict(nonce=nonce, answer=answer))).hexdigest()
        output.mkdir(mode=0o700)
        # Public synthetic graph only. No entitlement record, proof of recognition or wallet backup.
        publish(output/'history.json.xz', archive)
        publish(output/'head.json', raw(dict(nonce=nonce, answer=answer)))
        publish(output/'result.json', (json.dumps(report, indent=2, sort_keys=True)+'\n').encode())
    if guide:
        guide.finish(report)
    else:
        print(json.dumps(report, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fr', action='store_true')
    parser.add_argument('--interactive', action='store_true')
    parser.add_argument('--web', action='store_true')
    parser.add_argument('--evidence', type=Path, help='New directory for public TEST proofs')
    args = parser.parse_args()
    require(__debug__, 'Run without -O')
    output = args.evidence.absolute() if args.evidence else None
    from guide import guided
    with guided(args.web, args.fr) as guide, tempfile.TemporaryDirectory() as d:
        os.chdir(d)
        net = Network()
        try:
            run(net, args, output, guide)
        finally:
            net.close()
