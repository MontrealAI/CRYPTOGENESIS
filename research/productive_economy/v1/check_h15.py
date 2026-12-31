"""Independent TEST-Y signature, linkage and transfer verification, Python 3.12 + Node 24."""
import base64
from hashlib import sha384, sha3_384
import json
from pathlib import Path
import subprocess
from review import ROOT, orders, sha, require, identity, inspect_archive, review

# Python preserves the full integer range before Node sees a canonical byte string.
def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()


def digest(tag, value):
    message = b'CRYPTOGENESIS/digest/v1\0' + tag.encode() + b'\0' + canonical(value)
    return sha384(message).hexdigest() + ':' + sha3_384(message).hexdigest()


VERIFY = """
const c = require('node:crypto');
const decode = s => Buffer.from(s, 'base64');
let total = 0;
for (let [label,der,sig,msg] of JSON.parse(require('node:fs').readFileSync(0,'utf8'))) {
  const key=c.createPublicKey({key:decode(der),format:'der',type:'spki'});
  if(key.asymmetricKeyType!==label) throw Error('signature family');
  const raw=decode(msg), signature=decode(sig);
  if(!c.verify(null,raw,{key,context:Buffer.from('CRYPTOGENESIS-v1')},signature)) throw Error('signature invalid '+label+' '+total);
  signature[0]^=1;
  if(c.verify(null,raw,{key,context:Buffer.from('CRYPTOGENESIS-v1')},signature)) throw Error('alteration accepted');
  total++;
}
console.log(total);
"""


def replay(records):
    work = orders()
    require(set(records) == set(work['files']), 'inventory')
    parsed = {}
    for name, data in records.items():
        require(identity(data) == work['files'][name], 'inventory identity')
        parsed[name] = json.loads(data)
        require(canonical(parsed[name]) == data, 'canonical bytes')
    genesis = parsed['genesis.json']
    chain = tip = digest('genesis', genesis)
    require(sha(records['genesis.json']) == '49ce73f064d7d091480c608ddfe9df3eef92f33809baa9b979b5b449544f89a8', 'origin')
    require(sha(records['witness-15']) == 'fc7e5ecedb24e8252e6f1070ba6ebd0ac124a1d9edbd43cdaf682513e34dc9c4', 'anchor')
    require(sum(v['balance'] for v in genesis['accounts'].values()) == 10**18, 'opening supply')
    checks = []
    nonces = {'builder': 0, 'founder': 0, 'visitor': 0}
    payments = []
    visitor = genesis['accounts']['visitor']['balance']
    def verify(policy, sigs, domain, value):
        require(policy['threshold'] == 2 and set(sigs) == set(policy['keys']) ==
                {'ml-dsa-65', 'slh-dsa-sha2-128f'}, 'dual family')
        message = base64.b64encode(domain.encode() + b'\0' + canonical(value)).decode()
        for label, sig in sigs.items():
            checks.append([label, policy['keys'][label], sig, message])
    for i in range(1, 16):
        block, witness = parsed[f'block-{i}'], parsed[f'witness-{i}']
        body = block['body']
        require(body['height'] == i and body['chain_id'] == chain and body['parent_hash'] == tip,
                'block link')
        tx, = body['transactions']
        t = tx['body']
        require(t['chain_id'] == chain and t['valid_until'] == i, 'transaction')
        domain = 'CRYPTOGENESIS/transaction/v1'
        actor = t['actor']
        if i == 1:
            require(actor == 'governance' and t['kind'] == 'test_mandate_action', 'mandate')
            policy = genesis['founder_authority']['policy']
            domain = 'SOVEREIGN/v888/isolated-test-mandate/1\0["holder","founding-holder"]\0' + domain
        else:
            require(t['nonce'] == nonces[actor] and t['policy_version'] == 1, 'nonce')
            nonces[actor] += 1
            policy = genesis['accounts'][actor]['policy']
        verify(policy, tx['signatures'], domain, t)
        if t['kind'] == 'transfer':
            payload = t['payload']
            payments.append(dict(id=sha(canonical(tx)), height=i, actor=actor, **payload))
            if payload['to'] == 'visitor':
                visitor += payload['amount']
            if actor == 'visitor':
                visitor -= payload['amount'] + payload['fee']
            require(visitor >= 0, 'visitor insolvency')
        require(len(block['certificate']) == 3 and len(witness['proof']) == 2, 'quorums')
        for member, sigs in block['certificate'].items():
            verify(genesis['validators'][member], sigs, 'CRYPTOGENESIS/finality/v1', body)
        tip = digest('block', body)
        require(witness['claim'] == dict(chain=chain, tip=tip, height=i, state_root=body['state_root']),
                'witness binding')
        for member, sigs in witness['proof'].items():
            verify(genesis['constitutional_test']['witnesses'][member], sigs,
                   'SOVEREIGN/v888/isolated-test-checkpoint/1', witness['claim'])
    n = int(subprocess.check_output(['node', '-e', VERIFY], input=canonical(checks)))
    require(n == 180 and visitor == 8135 and len(payments) == 5, 'final historical totals')
    return dict(scope='TEST-Y signatures, commitments and visitor transfers only. No VM replay or freshness claim.',
                chain=chain, tip=tip, work_commit=work['commit'], signatures_verified=n,
                altered_refused=n, height=15, visitor_atoms=visitor, transfers=payments)


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--from-ranges', type=Path, help='verify restored deliveries instead of public/')
    args = p.parse_args()
    work = orders()
    if args.from_ranges:
        records = {}
        for batch, names in work['batches'].items():
            file, = (args.from_ranges / batch).glob('records.*')
            review(batch, file)
            records.update(inspect_archive(file.read_bytes(), {n: work['files'][n] for n in names}))
    else:
        records = {n: (ROOT / 'public' / n).read_bytes() for n in work['files']}
    print(json.dumps(replay(records), indent=2, sort_keys=True))
