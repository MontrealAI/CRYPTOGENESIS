"""Offline binding and private TEST wallet worker. No HTTP listener or validator credentials."""
import argparse
import base64
import fcntl
import hashlib
from importlib.metadata import distribution
import json
import os
from pathlib import Path
import re
import socket
import socketserver
import sqlite3
import struct
import tempfile
import time
from types import SimpleNamespace
from urllib.parse import urlsplit

from cryptogenesis import archive, browser_access, codec, history, history_renewal as renewal
from cryptogenesis import ledger, submission, wallet, wallet_network, wallet_sdk, wallet_enrollment as enrollment
from cryptogenesis.wallet_storage import private_directory
from qualification.intake_bridge import IntakeClient
from qualification.sovereign_key_recovery.reference import candidate_account_id
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger

HERE = Path(__file__).resolve().parent
WHEEL = 'ddc362a25a0e2c180ce6591ddffa03506b5bedab456c450f81e862fdd58aaaff'
SOURCE = 'f1451c5747db481977bc0b1bf2aac89130108ad7'
APP = '876620807add911e04385d8e4c57102ea5201532435790ae82bfdf9876330e0a'
CRYPTO = StandardCrypto()
MAX_HEIGHT = 64


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def runtime():
    check(distribution('wasmtime').version=='51.0.0', 'wrong Wasmtime')
    dist = distribution('cryptogenesis-omega')
    d = json.loads(dist.read_text('direct_url.json') or '{}')
    check(dist.version == '3.3.3' and d['archive_info']['hashes']['sha256'] == WHEEL, 'wrong wheel')


def origin(url):
    parsed = urlsplit(url)
    check(re.fullmatch(r'https://[a-z0-9.-]+(?::[1-9][0-9]{0,4})?', url)
          and parsed.hostname and parsed.port != 0, 'exact HTTPS origin required')
    return url


def identified(feed, pin, first_hash):
    profile = wallet.read_json(feed/'profile.json')
    check(wallet_network.inspect_profile(profile, pin) == 'research', 'TEST only')
    g = profile['genesis']
    initial = StandardNativeLedger(g, CRYPTO)
    check(browser_access.test_network(initial) and g['native_asset'] == {'symbol':'TEST','decimals':0}
          and 'founder_authority' not in g and g['validator_membership']=='fixed-cardinality-replacement-v1'
          and len(g['validators']) == len(g['governors']) == 4 and profile['minimum_height'] == 1
          and g['native_fees']['transfer'] == 9 and g['native_fees']['registration'] == 14
          and {'sponsor','recipient'} <= set(g['accounts']), 'unsupported TEST profile')
    first = wallet.read_json(feed/'1.json')
    check(sha(codec.canonical(first)) == first_hash, 'wrong initial checkpoint')
    a, _ = history.authenticate(profile['witness_policy'], profile['witness_pin'], first,
                                at_unix=first['statement']['issued_at'], minimum_height=1)
    check(a['height']==1 and a['issued_at'] <= int(time.time()), 'invalid origin')
    return profile, first


def bind(feed, pin, first_hash, gateway, site, bundle, issuer, out):
    runtime()
    profile, first = identified(feed, pin, first_hash)
    check(re.fullmatch('[0-9a-f]{64}',issuer), 'issuer digest')
    check(origin(gateway) != origin(site), 'separate the API and site')
    js = bundle.read_bytes()
    check(sha(js) == APP, 'unexpected browser JS')
    static = out/'static'
    out.mkdir(mode=0o700)
    static.mkdir()
    (static/'app.js').write_bytes(js)
    (static/'style.css').write_bytes((HERE.parent/'style.css').read_bytes())
    sri = base64.b64encode(hashlib.sha256(js).digest()).decode()
    for file, lang in [('index.html','en'), ('fr.html','fr')]:
        template = (HERE.parent/'index.html').read_text()
        markup = (template.replace('@lang',lang).replace('@pin',pin).replace('@gateway',gateway)
                  .replace('@first',first['statement']['block_id'])
                  .replace('<title>', f'<meta name="checkpoint" content="{first_hash}">\n<title>')
                  .replace('<script defer',f'<script integrity="sha256-{sri}" defer')
                  .replace('PRIVATE TEST','TEST').replace('TEST PRIVÉ','TEST'))
        check('name="checkpoint"' in markup and 'integrity="sha256-' in markup, 'template')
        (static/file).write_text(markup)
    record = dict(schema='community-test-1', source=SOURCE, wheel=WHEEL, chain=profile['chain_id'],
                  first=first_hash, profile=pin, origin=site, gateway=gateway, issuer=issuer,
                  wallet_source=sha((HERE/'app.mjs').read_bytes()),
                  worker=sha(Path(__file__).read_bytes()), edge=sha((HERE/'edge.py').read_bytes()),
                  assets={f.name:sha(f.read_bytes()) for f in static.iterdir()})
    wallet.write_json(out/'binding.json', record)
    return sha((out/'binding.json').read_bytes())


class Backend:
    def __init__(self, feed, state, keys, binding, pin, *, init=False, read_only=False):
        runtime()
        wire = binding.read_bytes()
        check(sha(wire) == pin, 'binding')
        b = codec.loads(wire)
        check(b['schema']=='community-test-1' and b['worker']==sha(Path(__file__).read_bytes())
              and b['source']==SOURCE and b['wheel']==WHEEL and b['assets']['app.js']==APP
              and b['edge']==sha((HERE/'edge.py').read_bytes())
              and b['wallet_source']==sha((HERE/'app.mjs').read_bytes()), 'deployment')
        self.pin = pin
        self.feed = feed
        self.profile, self.first = identified(feed, b['profile'], b['first'])
        check(b['chain'] == self.profile['chain_id'], 'chain')
        self.state = state
        self.trust = state/'trust'
        if init:
            state.mkdir(mode=0o700)
            (state/'retained').mkdir(mode=0o700)
        private_directory(state, 'private worker state required', create=False)
        self.lock = (state/'lock').open('a')
        fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not init:
            for path in ['pool/pool.sqlite','retained/1.json','trust/trust.json'] + ([] if read_only else ['faucet/enrollment.sqlite']):
                check((state/path).is_file(), 'incomplete volume')
            check(wallet.read_json(state/'identity.json') == {'binding':pin,'read_only':read_only}, 'state binding')
        self.pool = submission.TransactionPool(state/'pool', b['chain'])
        self.read_only = read_only
        if not read_only:
            self.faucet(keys,b)
        self.head = None
        self.refresh(init=init)
        if not init:
            renewal.audit(self.trust,self.state/'history.jsonl',self.profile['witness_pin'])
        if init:
            wallet.write_json(state/'identity.json', {'binding':pin,'read_only':read_only})

    def faucet(self,keys,b):
        self.keys = {n:wallet.load_wallet(keys/n, CRYPTO) for n in ('sponsor','issuer')}
        check(ledger.make_policy(self.keys['sponsor'].values()) ==
              self.profile['genesis']['accounts']['sponsor']['policy'], 'sponsor')
        issuer = ledger.make_policy(self.keys['issuer'].values())
        check(sha(codec.canonical(issuer)) == b['issuer'], 'issuer')
        policy = dict(schema=enrollment.POLICY, chain_id=b['chain'], sponsor='sponsor', issuer=issuer,
                      amount=100, fee_limit=14, budget=16*114, valid_until=MAX_HEIGHT)
        self.broker = enrollment.SponsoredEnrollment(self.state/'faucet', policy, enrollment.policy_pin(policy),
                                                    self.pool, self.fragments)

    def fragments(self, chain, request, approved):
        return [wallet_sdk._fragment(chain, request, approved, key, 'authorize')
                for key in self.keys['sponsor'].values()]

    def refresh(self, *, init=False):
        head = wallet.read_json(self.feed/'head.json')
        now = int(time.time())
        if self.head == head:
            self.current()
            return
        policy, witness = self.profile['witness_policy'], self.profile['witness_pin']
        tip, keys = history.authenticate(policy, witness, head, at_unix=now, minimum_height=1)
        check(tip['height'] <= MAX_HEIGHT, 'pilot height limit')
        old_height = 0
        if not init:
            current = renewal._read_state(self.trust/renewal.STATE_NAME, CRYPTO)
            check(current['policy']==policy, 'trust policy changed')
            old_height = current['anchor']['height']
            check(tip['height']>=old_height, 'rollback')
        anchors, bundles = [], []
        for h in range(1, tip['height']+1):
            record = wallet.read_json(self.feed/f'{h}.json')
            a, _ = history.authenticate(policy, witness, record, at_unix=record['statement']['issued_at'],
                                        previous=anchors[-1] if anchors else None, minimum_height=h)
            check(a['height'] == h and a['issued_at'] <= tip['issued_at'], 'incorrect receipt time or height')
            dest = self.state/'retained'/f'{h}.json'
            if h <= old_height or dest.exists():
                check(record == wallet.read_json(dest), 'original receipt changed')
            bundles.append(record)
            anchors.append(a)
        check(bundles[0]==self.first and anchors[-1]['block_id']==tip['block_id'] and
              anchors[-1]['state_root']==tip['state_root'], 'wrong witnessed branch')
        blocks, index = [], {}
        observe = history._observes_history(keys, *anchors)
        def visit(chain, block):
            observe(chain, block)
            if block is None:
                return
            items = block['body']['transactions']
            check(1 <= len(items) <= 4, 'unsupported batch')
            for tx in items:
                kind = tx['body']['kind']
                check(kind in ('transfer','sponsor_account') or
                      (kind == 'replace_validator' and len(items)==1), 'unsupported operation')
                ident = submission.transaction_id(tx)
                check(ident not in index, 'duplicate identity')
                index[ident] = chain.height
            retained = self.state/'retained'/f'block-{chain.height}.json'
            if chain.height <= old_height or retained.exists():
                check(block == wallet.read_json(retained), 'retained block changed')
            blocks.append(block)

        # Copy once. Replay and protected advancement must see exactly the same bytes.
        with tempfile.TemporaryDirectory(dir=self.state) as tmp:
            archive_file = Path(tmp)/'history.jsonl'
            with (self.feed/'history.jsonl').open('rb') as stream:
                data = stream.read(64*1024*1024+1)
            check(len(data)<=64*1024*1024, 'oversize history')
            archive_file.write_bytes(data)
            chain = archive.verify_archive(archive_file, expected_chain_id=self.profile['chain_id'],
                expected_tip=tip['block_id'], observe_state=visit, crypto=CRYPTO)
            check(chain.height == tip['height'] and chain.state_commitment()==tip['state_root'], 'tip')
            for i, bundle in enumerate(bundles,1):
                dest = self.state/'retained'/f'{i}.json'
                block = self.state/'retained'/f'block-{i}.json'
                if not block.exists():
                    wallet.write_json(block,blocks[i-1])
                if not dest.exists():
                    wallet.write_json(dest, bundle)
            if init:
                renewal.bootstrap(self.trust, archive_file, policy, witness, head, at_unix=int(time.time()))
            else:
                # A cold restart at the identical checkpoint consumes no renewal slot.
                if current['anchor']!=tip or current['valid_until']!=head['statement']['valid_until']:
                    renewal.advance(self.trust, archive_file, head, at_unix=int(time.time()))
            os.replace(archive_file, self.state/'history.jsonl')
        self.chain, self.blocks, self.index, self.original, self.head = chain, blocks, index, bundles, head
        self.current()

    def current(self):
        pin = renewal.retained_checkpoint(self.trust)
        check(pin['chain_id']==self.chain.chain_id and pin['block_id']==self.chain.tip
              and pin['height']==self.chain.height and int(time.time())<self.head['statement']['valid_until'],
              'stale view')

    def pump(self, intake):
        check(not self.read_only, 'read-only verification')
        self.refresh()
        def snapshot(pin):
            check(pin['height']==self.chain.height and pin['block_id']==self.chain.tip, 'relay floor')
            return self.chain,self.blocks
        return self.pool.drive_native(snapshot, intake.offer, self.trust)

    def request(self, route, raw):
        if route == '/profile' and not raw:
            return self.profile
        if route == '/anchor' and not raw:
            return self.first
        self.refresh()
        if not raw:
            if route == '/head':
                return self.head
            m = re.fullmatch(r'/bodies/([1-9][0-9]?)/([1-4])\?certified=1', route)
            if m:
                height, n = map(int,m.groups())
                check(n <= height <= self.chain.height, 'page')
                return self.blocks[height-n:height][::-1]
            check(re.fullmatch('/proof/[0-9a-f]{64}', route), 'unknown route')
            tx = route[7:]
            h = self.index.get(tx)
            if not h:
                pending = self.pool.receipt(tx)
                return {'state':'queued' if pending and pending['state']=='queued' else 'unknown'}
            block = self.blocks[h-1]
            return dict(certificate=block['certificate'], packet=dict(schema=submission.SETTLEMENT_SCHEMA,
                        id=tx, blocks=[block['body']], checkpoint=self.original[h-1]))
        data = codec.loads(raw)
        if route == '/accounts':
            ledger._object(data, {'accounts'})
            names = data['accounts']
            check(type(names) is list and all(type(n) is str for n in names), 'accounts')
            return submission.browser_checkpoint(self.chain,self.head,names)
        check(not self.read_only, 'read-only verification')
        if route == '/send':
            check(data['body']['kind']=='transfer' and data['approvals']=={} and data['proof']=={}
                  and data['body']['actor'] != 'sponsor' and 'fee_sponsor' not in data['body']['payload'], 'transfer')
            prior = self.pool.receipt(submission.transaction_id(data))
            if prior:
                return prior
            check(self.chain.height < MAX_HEIGHT, 'session complete')
            return self.pool.submit(data,self.chain)
        check(route in ('/fund','/quote'), 'unknown route')
        ledger._object(data, {'card'} if route=='/quote' else {'card','request','proofs'})
        card = data['card']
        keys = {n:SimpleNamespace(algorithm=n,public_key=v) for n,v in card['policy']['keys'].items()}
        check(candidate_account_id(self.chain.chain_id,keys)==card['account'], 'address')
        check(self.chain.height < MAX_HEIGHT or card['account'] in self.chain.state['accounts'], 'session complete')
        grant = dict(schema=enrollment.GRANT, policy=self.broker.pin, card=card['fingerprint'],
                     valid_until=MAX_HEIGHT)
        signed = dict(statement=grant, signatures=wallet.sign_message(
            CRYPTO,self.keys['issuer'],enrollment.grant_message(grant)))
        if route == '/fund':
            return self.broker.enroll(self.chain,card,signed,data['request'],data['proofs'])
        prior = self.broker.resume(self.chain,card,signed)
        if prior:
            return prior
        return {'request':self.broker.prepare(self.chain,card,signed)['request'],
                'view':submission.browser_checkpoint(self.chain,self.head,['sponsor'])}


class Requests(socketserver.StreamRequestHandler):
    def handle(self):
        self.request.settimeout(6)
        peer = self.request.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
        if struct.unpack('3i',peer)[1] != self.server.owner:
            return
        status, reply = 503, b'{}'
        try:
            size, = struct.unpack('!I',self.rfile.read(4))
            check(1 <= size <= 131200,'size')
            packet = self.rfile.read(size)
            check(len(packet)==size,'truncated frame')
            route, body = packet.split(b'\n',1)
            check(len(route)<=100 and len(body)<=131072,'oversize')
            reply = codec.canonical(self.server.backend.request(route.decode('ascii'),body))
            status = 200
        except submission.QueueFull:
            status = 429
        except submission.ConflictingNonce:
            status = 409
        except (history.HistoryError,submission.StaleView,sqlite3.Error,OSError):
            status = 503
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError,struct.error):
            status = 400
        self.wfile.write(struct.pack('!HI',status,len(reply))+reply)


class Local(socketserver.UnixStreamServer):
    def __init__(self, path, backend, owner):
        self.backend, self.owner = backend, owner
        super().__init__(str(path),Requests)
        path.chmod(0o660)

    def handle_error(self, request, client_address):
        print('Private request failed', flush=True)


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest='cmd',required=True)
    b = commands.add_parser('bind')
    for name in ('feed','js','out'):
        b.add_argument('--'+name,type=Path,required=True)
    for name in ('profile-pin','anchor-sha256','issuer-sha256','gateway','site'):
        b.add_argument('--'+name,required=True)
    for mode in ('init','serve'):
        s = commands.add_parser(mode)
        for name in ('feed','state','keys','binding'):
            s.add_argument('--'+name,type=Path,required=True)
        s.add_argument('--binding-sha256',required=True)
        if mode == 'serve':
            for name in ('socket','intake'):
                s.add_argument('--'+name,type=Path,required=True)
            for name in ('edge-uid','intake-uid'):
                s.add_argument('--'+name,type=int,required=True)
    a = p.parse_args()
    check(os.getuid()!=0,'unprivileged service account required')
    if a.cmd == 'bind':
        print(bind(a.feed,a.profile_pin,a.anchor_sha256,a.gateway,a.site,a.js,a.issuer_sha256,a.out))
        return
    backend = Backend(a.feed,a.state,a.keys,a.binding,a.binding_sha256,init=a.cmd=='init')
    if a.cmd == 'init':
        print('Initialized TEST', backend.chain.chain_id,backend.chain.height,backend.chain.tip)
        return
    check(a.socket.is_absolute() and len({os.getuid(),a.edge_uid,a.intake_uid,0})==4, 'separate service users')
    intake = IntakeClient(a.intake,a.intake_uid)
    with Local(a.socket,backend,a.edge_uid) as srv:
        try:
            srv.timeout = .25
            next_tick = 0
            while True:
                srv.handle_request()
                if time.monotonic() >= next_tick:
                    try:
                        backend.pump(intake)
                    except (ValueError, OSError, sqlite3.Error, TypeError, KeyError):
                        print('Witnessed state or private intake unavailable',flush=True)
                    next_tick = time.monotonic()+1
        finally:
            a.socket.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
