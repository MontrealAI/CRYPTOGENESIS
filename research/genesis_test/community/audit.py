"""Signer-free, two-path replay of a bounded four-seat TEST history.
No provision, network I/O, credentials or claim of independent administration.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import tempfile
import time
from zipfile import ZipFile

from cryptogenesis import archive, browser_access, codec, crypto, history, submission, wallet, wallet_network
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger

HERE = Path(__file__).resolve().parent
BASE = 'ff996f8a32c4fb0895e0dbe1550b5af57a729a9bc577428a13031ceb6c679b61'
ROUNDS = '503e7730418593ced259d3cbfb4f0ca8d084490c9ffcfdf9fc6074318b3a9ec1'
BEFORE = '0cf6cbcef6e6c1eaebc999adfcf3885640bcbdabcfbb90c1936c558881a693c2'
CHANGE = '8f4db2a999f2406336d162b4780baae76e7b5baf5e96040f4a53f5c9051ee0da'
AFTER = 'd7841de6dd52a3ce70111be77fa14699f8054e28c931451dbded4517f6602f76'


def sha(raw):
    return sha256(raw).hexdigest()


def require(test, label):
    if not test:
        raise ValueError(label)


def deny(*args, **kwargs):
    raise RuntimeError('signing or generation forbidden')


def audit(root, pins, now):
    StandardCrypto.sign = crypto.OpenSSLCrypto.sign = crypto.OpenSSLCrypto.generate = deny
    backend = StandardCrypto()
    def read(name):
        return wallet.read_json(root/name)
    profile = read('profile.json')
    require(wallet_network.inspect_profile(profile,pins['profile'])=='research', 'profile')
    chain = StandardNativeLedger(profile['genesis'],backend)
    require(browser_access.test_network(chain) and chain.chain_id==pins['chain'] and
            chain.genesis['native_asset']==dict(symbol='TEST',decimals=0) and
            chain.genesis['validator_membership']=='fixed-cardinality-replacement-v1' and
            len(chain.genesis['governors'])==4 and profile['minimum_height']==1,'TEST scope')
    wp, digest = profile['witness_policy'], profile['witness_pin']
    head = read('head.json')
    require(sha(codec.canonical(head))==pins['head'] and
            sha(codec.canonical(read('1.json')))==pins['first'],'checkpoint')
    tip, keys = history.authenticate(wp,digest,head,at_unix=now,minimum_height=3)
    require(tip['height']<=64,'height')
    anchors = []
    for h in range(1,tip['height']+1):
        cp = read(f'{h}.json')
        anchor, _ = history.authenticate(wp,digest,cp,at_unix=cp['statement']['issued_at'],
                        minimum_height=h,previous=anchors[-1] if anchors else None)
        require(anchor['height']==h and anchor['issued_at']<=tip['issued_at'],'receipt sequence')
        anchors.append(anchor)
    require(anchors[-1]['block_id']==tip['block_id'] and anchors[-1]['state_root']==tip['state_root'],'tip')
    path = root/'history.jsonl'
    require(path.stat().st_size<=64*1024*1024 and sha(path.read_bytes())==pins['history'],'archive')
    final = archive.verify_archive(path,expected_chain_id=chain.chain_id,expected_tip=tip['block_id'],
            crypto=backend,observe_state=history._observes_history(keys,*anchors))
    require(final.height==tip['height'] and final.state_commitment()==tip['state_root'],'native replay')
    rows = path.read_bytes().splitlines()
    require(len(rows)==final.height+2,'archive length')
    old = set(chain.state['validators'])
    out, inc, returning = (pins[k] for k in ('outgoing','incoming','returning'))
    require(len(old)==4 and {out,returning}<=old and out!=returning and inc not in old,'roles')
    seen, duties, any_votes, swaps = {}, {}, {}, []
    expected = old
    fees = chain.genesis['native_fees']['collector']
    supply = sum(a['balance'] for a in chain.genesis['accounts'].values())
    for h in range(1,final.height+1):
        seal = read(f'seal-{h}.json')
        block = seal['native_block']
        require(codec.canonical(block)==rows[h],'round and archive differ')
        previous = chain.state
        chain = verify_certified(chain,seal,witness_keys=keys)
        pre = set(seal['precommits']['signatures'])
        cert = set(block['certificate'])
        duties[h], any_votes[h] = pre & cert, pre | cert
        require(chain.height==h and chain.tip==anchors[h-1]['block_id'] and any_votes[h]<=expected,'authority')
        items = block['body']['transactions']
        require(1<=len(items)<=4,'batch')
        expected_balances = {k:a['balance'] for k,a in previous['accounts'].items()}
        for tx in items:
            txid = submission.transaction_id(tx)
            require(txid not in seen,'duplicate')
            body = tx['body']
            seen[txid] = h, body
            for label in ('before','change','after'):
                if txid==pins[label]:
                    original = dict(certificate=block['certificate'],packet=dict(
                        schema=submission.SETTLEMENT_SCHEMA,id=txid,blocks=[block['body']],checkpoint=read(f'{h}.json')))
                    require((root/(label+'.json')).read_bytes()==codec.canonical(original),'receipt: '+label)
            if body['kind']=='replace_validator':
                payload = body['payload']
                require(len(items)==1 and txid==pins['change'] and payload['outgoing']==out
                        and payload['incoming']==inc and out in chain.state['retired_validators']
                        and out in duties[h] and previous['accounts']==chain.state['accounts'],'handover')
                require(sha(codec.canonical(payload['policy'])+b'\n')==pins['entrant'],'entrant file')
                expected = (old-{out})|{inc}
                swaps.append(h)
            else:
                require(body['kind'] in ('sponsor_account','transfer'),'unsupported action')
                p = body['payload']
                grant = body['kind']=='sponsor_account'
                require('fee_sponsor' not in p and p['fee']==(14 if grant else 9),'expected fee')
                if grant:
                    require(p['account'] not in expected_balances and body['actor']=='sponsor'
                            and p['amount']==100,'grant')
                    expected_balances[p['account']] = 0
                expected_balances[body['actor']] -= p['amount']+p['fee']
                expected_balances[p['account' if grant else 'to']] += p['amount']
                expected_balances[fees] += p['fee']
        actual = {k:a['balance'] for k,a in chain.state['accounts'].items()}
        require(actual==expected_balances and sum(actual.values())==supply,'balance or fee accounting')
        require(set(chain.state['validators'])==expected,'changed cardinality')
        print('h',h,'precommit + certificate',sorted(duties[h]),'fees collected',chain.state['accounts'][fees]['balance'])
    require(len(swaps)==1 and chain.tip==final.tip and chain.state_commitment()==tip['state_root'],'dual replay')
    first, last = (seen[pins[k]][0] for k in ('before','after'))
    require(first<swaps[0]<last and out in duties[first] and inc in duties[last],'payment duties')
    for name in ('before','after'):
        h, body = seen[pins[name]]
        p = body['payload']
        require(body['kind']=='transfer' and p['fee']==9 and p['amount']>0 and 'fee_sponsor' not in p
                and body['actor']!=p['to'] and not {body['actor'],p['to']} & {fees,'sponsor'},'payment')
        print(name,pins[name],h,p['amount'],'TEST, fee',p['fee'])
    a,b,c = pins['duty_heights']
    require(1<=a<b<c<=final.height and returning in duties[a] & duties[c]
            and returning not in any_votes[b],'duty gap')
    print('PASS TEST history, duties and one replacement',chain.chain_id,chain.tip,tip['state_root'])
    print('A gap in votes proves neither disconnect nor independence. Require operator and witness records.')


def historical(root):
    base, extra = HERE.parent/'seat-h7.zip', HERE/'h7-rounds.zip'
    require(sha(base.read_bytes())==BASE and sha(extra.read_bytes())==ROUNDS,'archive pin')
    with ZipFile(base) as z, ZipFile(extra) as rounds:
        rows = z.read('history.jsonl').splitlines()
        for name in ['profile.json','history.jsonl',*(f'{i}.json' for i in range(1,8))]:
            (root/name).write_bytes(z.read(name))
        for h in range(1,8):
            block = codec.loads(rows[h])
            seal = codec.loads(rounds.read(f'round-{h}.json'))
            wallet.write_json(root/f'seal-{h}.json',dict(seal,native_block=block,candidates=[block['body']]))
        for name in ('before.json','after.json'):
            (root/name).write_bytes(z.read(name))
        block = codec.loads(rows[5])
        boundary = dict(certificate=block['certificate'],packet=dict(schema=submission.SETTLEMENT_SCHEMA,
            id=CHANGE,blocks=[block['body']],checkpoint=codec.loads(z.read('5.json'))))
        (root/'change.json').write_bytes(codec.canonical(boundary))
        (root/'head.json').write_bytes(z.read('7.json'))
        dep = codec.loads(z.read('deployment.json'))
        cp = codec.loads(z.read('7.json'))
        pins = dict(chain=dep['chain_id'],profile=dep['profile_pin'],head=sha(codec.canonical(cp)),
            history=sha(z.read('history.jsonl')),before=BEFORE,after=AFTER,change=CHANGE,
            first='551a1d5bde530b8ca7bc2d5fa576a2626db827b7da58a45eae97143013cbdad7',
            returning='validator-2',outgoing='validator-3',incoming='validator-4',duty_heights=[3,4,7],
            entrant='3cfb6ca6d9e27b4374e94c09144074073e688d0bc4ee55713397c9d56b470d5d')
    print('ARCHIVED LOCAL TEST · one administrator · historical verification time')
    return pins,cp['statement']['issued_at']


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--historical',action='store_true')
    mode.add_argument('--pilot',nargs=2,metavar=('DIRECTORY','INDEPENDENT_MANIFEST_SHA256'))
    args = parser.parse_args()
    if args.historical:
        with tempfile.TemporaryDirectory() as temp:
            pins, at = historical(Path(temp))
            audit(Path(temp),pins,at)
    else:
        directory, digest = args.pilot
        root = Path(directory)
        wire = (root/'pilot.json').read_bytes()
        require(sha(wire)==digest,'manifest')
        pins = codec.loads(wire)
        binding = (root/'binding.json').read_bytes()
        require(sha(binding)==pins['binding'],'binding')
        config = codec.loads(binding)
        require(config['schema']=='community-test-1' and
                config['source']=='f1451c5747db481977bc0b1bf2aac89130108ad7' and
                config['wheel']=='ddc362a25a0e2c180ce6591ddffa03506b5bedab456c450f81e862fdd58aaaff' and
                config['assets']['app.js']==(HERE/'APP.sha256').read_text().split()[0] and
                config['worker']==sha((HERE/'worker.py').read_bytes()) and
                config['edge']==sha((HERE/'edge.py').read_bytes()) and
                config['wallet_source']==sha((HERE/'app.mjs').read_bytes()) and
                all(config[k]==pins[k] for k in ('chain','profile','first')),'deployment identity')
        audit(root,pins,int(time.time()))
