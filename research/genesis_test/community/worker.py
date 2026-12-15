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
import time
from types import SimpleNamespace
from urllib.parse import urlsplit

from cryptogenesis import browser_access, codec, history, history_renewal as renewal
from cryptogenesis import ledger, submission, wallet, wallet_network, wallet_sdk, wallet_enrollment as enrollment
from cryptogenesis.wallet_storage import private_directory
from qualification.intake_bridge import IntakeClient
from qualification.sovereign_key_recovery.reference import candidate_account_id
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger

HERE = Path(__file__).resolve().parent
WHEEL = 'ddc362a25a0e2c180ce6591ddffa03506b5bedab456c450f81e862fdd58aaaff'
SOURCE = 'f1451c5747db481977bc0b1bf2aac89130108ad7'
APP = '7ece55802f873e3b46cc4e396aed556fd8eeba790136175ca56a15df4947c964'
CHECKER = '19c7edc5e8be9b47eb150acdba2e1e5533cc141cad3068cc6f29a48e1fc17578'
CRYPTO = StandardCrypto()
MAX_INTEGER = 2**63-1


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
          and parsed.hostname and not parsed.hostname.endswith(".") and parsed.port not in (0,443), 'exact HTTPS origin required')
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
    if 'native_compute' in g:
        # Only the native ordinary Job profile mirrored by the browser. No
        # admission of VM calls, delegated operations or sponsored fees.
        check(set(g)=={'protocol','accounts','validators','governors','retirement_rule','round_protocol',
                       'name','validator_membership','launch_profile','native_asset','native_fees','native_compute'}
              and set(g['native_fees'])=={'collector','transfer','registration'}
              and set(g['native_compute'])=={'profile','base_fee','fuel_price'}
              and g['native_compute']['profile']=='sovereign-native-compute-valueless-v1',
              'unsupported Job profile')
    first = wallet.read_json(feed/'1.json')
    check(sha(codec.canonical(first)) == first_hash, 'wrong initial checkpoint')
    a, _ = history.authenticate(profile['witness_policy'], profile['witness_pin'], first,
                                at_unix=first['statement']['issued_at'], minimum_height=1)
    check(a['height']==1 and a['issued_at'] <= int(time.time()), 'invalid origin')
    return profile, first


def bind(feed, pin, first_hash, gateway, site, bundle, issuer, out, daily=100, alternate=None):
    runtime()
    profile, first = identified(feed, pin, first_hash)
    check(type(daily) is int and 1<=daily<=10000,'grant allowance')
    check(re.fullmatch('[0-9a-f]{64}',issuer), 'issuer digest')
    check(origin(gateway) != origin(site), 'separate the API and site')
    if alternate:
        check(origin(alternate) not in (site,gateway), 'distinct backup origin')
    js = bundle.read_bytes()
    check(sha(js) == APP, 'unexpected browser JS')
    checker = bundle.with_name('checker-template.html').read_bytes()
    check(sha(checker) == CHECKER, 'unexpected offline verifier')
    trust = codec.canonical(dict(profile=profile, first=first))
    check(len(trust) <= 2**21, 'checkpoint file size')
    static = out/'static'
    out.mkdir(mode=0o700)
    static.mkdir()
    (static/'app.js').write_bytes(js)
    (static/'trust.json').write_bytes(trust)
    verifier = checker.decode().replace('@@TRUST@@', sha(trust)).replace('@@PROFILE@@', pin)
    (static/'verify-payment.html').write_text(verifier)
    (static/'style.css').write_bytes((HERE.parent/'style.css').read_bytes()+b'\n'+(HERE/'wallet.css').read_bytes())
    sri = base64.b64encode(hashlib.sha256(js).digest()).decode()
    for file, lang in [('index.html','en'), ('fr.html','fr')]:
        template = (HERE.parent/'index.html').read_text()
        markup = (template.replace('@lang',lang).replace('@pin',pin).replace('@gateway',gateway)
                  .replace('@first',first['statement']['block_id'])
                  .replace('<title>', f'<meta name="wallet-origin" content="{site}">\n'
                           f'<meta name="alternate" content="{alternate or ""}">\n<title>')
                  .replace('<title>', f'<meta name="checkpoint" content="{first_hash}">\n<title>')
                  .replace('<script defer',f'<script integrity="sha256-{sri}" defer')
                  .replace('PRIVATE TEST','TEST').replace('TEST PRIVÉ','TEST'))
        check('name="checkpoint"' in markup and 'integrity="sha256-' in markup, 'template')
        (static/file).write_text(markup)
    record = dict(schema='community-test-2', source=SOURCE, wheel=WHEEL, chain=profile['chain_id'],
                  first=first_hash, profile=pin, grants_per_day=daily, origin=site, gateway=gateway, issuer=issuer,
                  wallet_source=sha((HERE/'app.mjs').read_bytes()),
                  worker=sha(Path(__file__).read_bytes()), edge=sha((HERE/'edge.py').read_bytes()),
                  assets={f.name:sha(f.read_bytes()) for f in static.iterdir()})
    if alternate:
        # Same static assets and trust roots. Distinct worker, volume, API and role.
        record['alternate'] = alternate
        backup = dict(record, gateway=alternate, alternate=None, payments_only=True,
                      issuer=None, grants_per_day=0)
        wallet.write_json(out/'payments.json',backup)
    wallet.write_json(out/'binding.json', record)
    return sha((out/'binding.json').read_bytes())


class Backend:
    def __init__(self, feed, state, keys, binding, pin, *, init=False, read_only=False):
        runtime()
        wire = binding.read_bytes()
        check(sha(wire) == pin, 'binding')
        b = codec.loads(wire)
        check(b['schema']=='community-test-2' and b['worker']==sha(Path(__file__).read_bytes())
              and b['source']==SOURCE and b['wheel']==WHEEL and b['assets']['app.js']==APP
              and b['edge']==sha((HERE/'edge.py').read_bytes())
              and b['wallet_source']==sha((HERE/'app.mjs').read_bytes()), 'deployment')
        self.payments_only = b.get('payments_only',False)
        if self.payments_only:
            check(keys is None and b['issuer'] is None and b['grants_per_day']==0,'no sponsor on alternate')
        self.pin = pin
        self.feed = feed
        self.profile, self.first = identified(feed, b['profile'], b['first'])
        check(b['chain'] == self.profile['chain_id'], 'chain')
        self.state = state
        self.trust = state/'trust'
        if not read_only and not self.payments_only:
            check(keys is not None, 'primary needs sponsor custody')
        if init:
            state.mkdir(mode=0o700)
            (state/'retained').mkdir(mode=0o700)
        private_directory(state, 'private worker state required', create=False)
        self.lock = (state/'lock').open('a')
        fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not init:
            for path in ['pool/pool.sqlite','retained/1.json','trust/trust.json'] + ([] if read_only or self.payments_only else ['faucet/enrollment.sqlite']):
                check((state/path).is_file(), 'incomplete volume')
            check(wallet.read_json(state/'identity.json') == {'binding':pin,'read_only':read_only}, 'state binding')
        self.pool = submission.TransactionPool(state/'pool', b['chain'])
        self.read_only = read_only
        if not read_only and not self.payments_only:
            self.faucet(keys,b)
        self.head = None
        self.refresh(init=init)
        if init:
            wallet.write_json(state/'identity.json', {'binding':pin,'read_only':read_only})

    def faucet(self,keys,b):
        self.keys = {n:wallet.load_wallet(keys/n, CRYPTO) for n in ('sponsor','issuer')}
        check(ledger.make_policy(self.keys['sponsor'].values()) ==
              self.profile['genesis']['accounts']['sponsor']['policy'], 'sponsor')
        issuer = ledger.make_policy(self.keys['issuer'].values())
        check(sha(codec.canonical(issuer)) == b['issuer'], 'issuer')
        policy = dict(schema=enrollment.POLICY, chain_id=b['chain'], sponsor='sponsor', issuer=issuer,
                      amount=100, fee_limit=14, budget=MAX_INTEGER, valid_until=MAX_INTEGER)
        self.broker = enrollment.SponsoredEnrollment(self.state/'faucet', policy, enrollment.policy_pin(policy),
                                                    self.pool, self.fragments)

        # Count new reservations atomically with enrollment, including across
        # restart. The signed sponsor still needs its actual TEST balance.
        conn = self.broker._connect()
        try:
            conn.executescript('''
                CREATE TABLE IF NOT EXISTS grants(account TEXT PRIMARY KEY, day INTEGER NOT NULL);
                CREATE INDEX IF NOT EXISTS grants_by_day ON grants(day);
                CREATE TABLE IF NOT EXISTS allowance(daily INTEGER NOT NULL);
                CREATE TRIGGER IF NOT EXISTS reserve_daily AFTER INSERT ON enrollment
                BEGIN
                    SELECT CASE WHEN (SELECT COUNT(*) FROM grants WHERE day>=unixepoch()/86400)
                         >= (SELECT daily FROM allowance)
                         THEN RAISE(ABORT,'daily TEST allowance reached') END;
                    INSERT INTO grants VALUES (NEW.account,unixepoch()/86400);
                END;
            ''')
            conn.execute('INSERT INTO allowance SELECT ? WHERE NOT EXISTS (SELECT 1 FROM allowance)',
                         (b['grants_per_day'],))
            check([v[0] for v in conn.execute('SELECT daily FROM allowance')]==[b['grants_per_day']]
                  and not conn.execute('SELECT account FROM enrollment EXCEPT SELECT account FROM grants').fetchone(),
                  'grant accounting')
        finally:
            conn.close()

    def fragments(self, chain, request, approved):
        return [wallet_sdk._fragment(chain, request, approved, key, 'authorize')
                for key in self.keys['sponsor'].values()]

    def audit_retained(self, record):
        # Verify every persisted head against the independently replayed block at
        # that height. Walk backwards, with constant proof memory, even after
        # many same-tip renewals. This adapter never changes witness policy.
        digest = record['evidence_digest']
        newer = None
        when = record['last_verified_at']
        renewal._verify_record_evidence(self.trust,record,when,CRYPTO)
        while digest is not None:
            row = renewal._read_evidence(self.trust,digest)
            check(row['policy']==record['policy'] and row['renewal'] is None and
                  row['verified_at']<=when, 'unexpected witness revision')
            when = row['verified_at']
            a,_ = history.authenticate(row['policy'],self.profile['witness_pin'],row['checkpoint'],
                                        at_unix=when,minimum_height=1)
            check(a['height']<=self.chain.height and
                  self.original[a['height']-1]['statement']['block_id']==a['block_id'] and
                  self.original[a['height']-1]['statement']['state_root']==a['state_root'],'retained ancestry')
            if newer is None:
                check(a==record['anchor'],'retained head')
            else:
                history._check_previous(newer,a)
            newer = a
            digest = row['prior_evidence']
        check(newer is not None,'no history')

    def refresh(self, *, init=False):
        head = wallet.read_json(self.feed/'head.json')
        if self.head == head:
            self.current()
            return
        policy, witness = self.profile['witness_policy'], self.profile['witness_pin']
        now = int(time.time())
        old = None if init else renewal._read_state(self.trust/renewal.STATE_NAME,CRYPTO)
        if old:
            check(old['policy']==policy and old['last_verified_at']<=now,'policy or clock rollback')
            if self.head:
                check(history.retained_anchor(self.head['statement'])==old['anchor'],'changed protected floor')
        tip, keys = history.authenticate(policy,witness,head,at_unix=now,
                previous=old['anchor'] if old else None,minimum_height=1)
        cold = self.head is None
        if cold:
            chain = StandardNativeLedger(self.profile['genesis'],CRYPTO)
            history._observes_history(keys)(chain,None)
            blocks, bundles, index = [], [], {}
        else:
            chain = self.chain.fork()
            blocks, bundles, index = self.blocks.copy(), self.original.copy(), self.index.copy()
        start = chain.height
        floor = old['anchor']['height'] if old else 0
        previous = history.retained_anchor(bundles[-1]['statement']) if bundles else None
        for h in range(start+1,tip['height']+1):
            record = wallet.read_json(self.feed/f'{h}.json')
            block = wallet.read_json(self.feed/f'block-{h}.json')
            a,_ = history.authenticate(policy,witness,record,at_unix=record['statement']['issued_at'],
                                        previous=previous,minimum_height=h)
            check(a['height']==h and a['issued_at']<=tip['issued_at'],'invalid receipt height or time')
            if h==1:
                check(record==self.first,'changed initial checkpoint')
            for name, value in ((f'{h}.json',record),(f'block-{h}.json',block)):
                dest = self.state/'retained'/name
                if h<=floor or dest.exists():
                    check(wallet.read_json(dest)==value,'missing or altered original')
            chain.commit(block)
            history._observes_history(keys,a)(chain,block)
            items = block['body']['transactions']
            check(1<=len(items)<=4,'unsupported batch')
            for tx in items:
                kind = tx['body']['kind']
                # chain.commit above verified authority, fees and all native transitions.
                # This is read-only history admission. /send stays transfer-only.
                if kind=='compute':
                    payload=tx['body']['payload']
                    check('native_compute' in self.profile['genesis'] and
                          set(payload)=={'action','input','fee'} and
                          payload['action'] in {'job_commission','job_submit','job_review','job_dispute',
                                                'job_accept','job_settle','job_cancel','job_refund'},
                          'unsupported Job action')
                else:
                    check(kind in ('transfer','sponsor_account') or
                          (kind=='replace_validator' and len(items)==1),'unsupported operation')
                ident = submission.transaction_id(tx)
                check(ident not in index,'duplicate transaction')
                index[ident] = h
            blocks.append(block)
            bundles.append(record)
            previous = a
        check(chain.height==tip['height'] and chain.tip==tip['block_id'] and
              chain.state_commitment()==tip['state_root'],'conflicting head')
        if old:
            check(bundles[floor-1]['statement']['block_id']==old['anchor']['block_id'],'different branch')
        # Flush originals before publishing a new trust record. A torn write is
        # recoverable only with identical authenticated bytes.
        for h in range(start+1,tip['height']+1):
            for name,value in ((f'{h}.json',bundles[h-1]),(f'block-{h}.json',blocks[h-1])):
                dest = self.state/'retained'/name
                if not dest.exists():
                    wallet.write_json(dest,value)
        if cold and old:
            self.chain,self.original = chain,bundles
            self.audit_retained(old)
        verified = int(time.time())
        check(now<=verified<head['statement']['valid_until'],'checkpoint expired during read')
        with renewal._state_lock(self.trust) as directory:
            path = directory/renewal.STATE_NAME
            if init:
                check(not path.exists(),'already initialized')
                evidence = renewal._evidence(policy,head,None,verified,None)
                record = renewal._record(policy,tip,1,verified,head['statement']['valid_until'],
                    codec.digest('history-verification-evidence',evidence))
            else:
                check(renewal._read_state(path,CRYPTO)==old,'concurrent trust change')
                record,evidence,_,_,_ = renewal._prepare_advance(directory,head,CRYPTO,
                    at_unix=verified,new_policy=None,renewal=None,minimum_height=None)
            check(record['anchor']==tip,'anchor mismatch')
            if init or old['anchor']!=tip or old['valid_until']!=record['valid_until']:
                check(renewal._save_evidence(directory,evidence)==record['evidence_digest'],'evidence')
                wallet.write_json(path,record,replace=not init)
        self.chain,self.blocks,self.index,self.original,self.head = chain,blocks,index,bundles,head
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

    def open_intake(self):
        if (self.state/'PAUSE').exists():
            raise submission.StaleView('operator paused new intake')

    def grants_paused(self):
        return self.payments_only or (self.state/'PAUSE_GRANTS').exists() or (self.state/'PAUSE').exists()

    def request(self, route, raw):
        if route == '/profile' and not raw:
            return self.profile
        if route == '/anchor' and not raw:
            return self.first
        self.refresh()
        if not raw:
            if route == '/availability':
                # Informational only. No quote, grant reservation or new signer call.
                status = 'paused'
                if not self.read_only and not self.grants_paused():
                    conn = self.broker._connect()
                    try:
                        left, = conn.execute('SELECT daily - (SELECT COUNT(*) FROM grants '
                                             'WHERE day>=unixepoch()/86400) FROM allowance').fetchone()
                    finally:
                        conn.close()
                    balance = self.chain.state['accounts']['sponsor']['balance']
                    status = 'accepting' if left > 0 and balance >= 114 else 'limited'
                return dict(faucet=status, chain=self.chain.chain_id)
            match = re.fullmatch(r'/round/([1-9][0-9]{0,18})', route)
            if match:
                # Public material only. Require the exact native block this worker
                # accepted. Observers still verify all phase and witness signatures.
                height = int(match[1])
                check(height <= self.chain.height, 'round not witnessed')
                seal = wallet.read_json(self.feed/f'seal-{height}.json')
                check(seal['native_block'] == self.blocks[height-1], 'round differs')
                return dict(seal=seal, checkpoint=self.original[height-1])
            if route == '/head':
                return self.head
            m = re.fullmatch(r'/bodies/([1-9][0-9]{0,18})/([1-4])\?certified=1', route)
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
            txid = submission.transaction_id(data)
            # A second gateway may have no local submission record. Never enqueue
            # a certified transfer again. Clients still verify its full receipt.
            if txid in self.index:
                return dict(id=txid,state='included')
            prior = self.pool.receipt(txid)
            if prior:
                return prior
            self.open_intake()
            return self.pool.submit(data,self.chain)
        check(route in ('/fund','/quote'), 'unknown route')
        if self.grants_paused():
            raise submission.StaleView('grants paused')
        ledger._object(data, {'card'} if route=='/quote' else {'card','request','proofs'})
        card = data['card']
        keys = {n:SimpleNamespace(algorithm=n,public_key=v) for n,v in card['policy']['keys'].items()}
        check(candidate_account_id(self.chain.chain_id,keys)==card['account'], 'address')

        grant = dict(schema=enrollment.GRANT, policy=self.broker.pin, card=card['fingerprint'],
                     valid_until=MAX_INTEGER)
        signed = dict(statement=grant, signatures=wallet.sign_message(
            CRYPTO,self.keys['issuer'],enrollment.grant_message(grant)))

        prior = self.broker.resume(self.chain,card,signed)
        if prior:
            return prior
        self.open_intake()
        if route == '/fund':
            try:
                return self.broker.enroll(self.chain,card,signed,data['request'],data['proofs'])
            except sqlite3.IntegrityError as exc:
                if 'daily TEST allowance' in str(exc):
                    raise submission.QueueFull('grant allowance') from exc
                raise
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
    b.add_argument('--alternate')
    b.add_argument('--grants-per-day',type=int,required=True)
    for name in ('profile-pin','anchor-sha256','issuer-sha256','gateway','site'):
        b.add_argument('--'+name,required=True)
    for mode in ('init','serve'):
        s = commands.add_parser(mode)
        s.add_argument('--keys',type=Path)
        for name in ('feed','state','binding'):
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
        print(bind(a.feed,a.profile_pin,a.anchor_sha256,a.gateway,a.site,a.js,a.issuer_sha256,a.out,a.grants_per_day,a.alternate))
        if a.alternate:
            print('payments-only',sha((a.out/'payments.json').read_bytes()))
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
