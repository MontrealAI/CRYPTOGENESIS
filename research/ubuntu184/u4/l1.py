"""One isolated Geth + Lighthouse BN + VC. No public RPC or recycled datadirs."""
import importlib.util
from pathlib import Path
import shutil
import subprocess
import sys
from time import monotonic_ns, sleep, time_ns

from contract import (ETH_PINS, NS, RUNGS, U1, W1, binding, check, encode, offers,
                      pin, read, sha, write)
import beacon
import eth_pilot


def module(name,path):
    spec = importlib.util.spec_from_file_location(name,path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def stage(work,n,cpus):
    from operations import eth_launcher
    # Use an isolated instance of the pinned U1 generator. Only its inputs widen.
    generator = module('generator',U1/'ethereum.py')
    generator.RUNGS = (n,)
    base = work/'stage/research'
    src, dest = base/'workload184',base/'stack'
    src.mkdir(parents=True)
    for path in generator.W1:
        shutil.copyfile(W1/path,src/path)
    rel = Path('qualification/erc4626_portability/geth-prague-system-alloc.json')
    target = base.parent/rel
    target.parent.mkdir(parents=True)
    shutil.copyfile(W1.parents[1]/rel,target)
    check(sha(target)=='5a79b3cfd610218e249892ac3dbcded3ae00621cde308f9779d47faff4f1e6e1','system allocation')
    generator.prepare(src,dest,n)
    # Exact W3 archive settings, including Geth init. Never edit a client.
    script = dest/'eth_net.py'
    source = eth_launcher(script.read_text(),cpus)
    for before, after in [
        ("geth = ['geth',", "geth = ['geth','--state.scheme','hash','--gcmode','archive','--history.transactions','0',"),
        ("[*lh,'bn',", "[*lh,'bn','--archive','--prune-payloads','false',")]:
        check(source.count(before)==1,'launcher drift')
        source = source.replace(before,after)
    compile(source,str(script),'exec')
    script.write_text(source)
    return script, module('gate',dest/'eth_gate.py'), {p:sha(dest/p) for p in generator.W1}


def roster(rows, ident, n):
    members = {}
    for r in rows:
        i,v = int(r['index']),r['validator']
        check(i not in members and r['status']=='active_ongoing' and v['slashed'] is False and
              int(v['effective_balance'])==32000000000, 'effective roster')
        beacon.hexdata(v['pubkey'],48)
        members[i] = v['pubkey']
    check(set(members)==set(range(n)) and len(set(members.values()))==n, 'roster cardinality')
    ordered = [members[i] for i in range(n)]
    public = ''.join(k[2:]+':01'+'00'*11+'ab'*20+':32000000000\n' for k in ordered)
    check(ident['active']==n and ident['peers']==0 and ident['network']==184184
          and ident['pins']['binaries']==ETH_PINS and
          ident['pins']['files']['validators.txt']==beacon.sha256(public.encode()).hexdigest(),
          'roster or build substitution')
    return ordered


def finalized(gate,path):
    obj = gate.cl(path)
    check(obj['finalized'] is True and obj['execution_optimistic'] is False,'optimistic or nonfinal')
    return obj['data']


def capture(gate, start, last):
    for slot in range(start,last+1):
        path = 'v2/beacon/blocks/'+str(slot)
        rec = gate.cl(path)
        check(rec['version'].lower()=='fulu' and rec['finalized'] is True and
              rec['execution_optimistic'] is False,'unfinalized history')
        yield rec['data']


def trial(work, out, cfg, cell, gate, launcher_pins, alive, phase):
    import private_run as p
    from plan import ROLES,deliver
    import equiv
    import equiv_proofs
    import equiv_storage
    net = work/'net'
    w = p.local()
    keys = [w.eth.account.from_key(k) for k in read(work/'actors/test-keys.json')]
    addrs = [k.address for k in keys]
    send = p.submitter(w,keys)
    ident = gate.identity(net)
    def wait(predicate,seconds=420):
        stop = monotonic_ns()+seconds*NS
        while monotonic_ns()<stop:
            alive()
            try:
                cp = gate.checkpoint()
                if predicate(cp):
                    return cp
            except gate.Pending:
                pass
            sleep(.25)
        raise TimeoutError('EL and CL checkpoint')
    first = wait(lambda cp:cp['epoch']>=2)
    job = cell['kind']!='payment'
    opening,contract = first['height'],None
    meta = dict(first=first,addresses=addrs,launch=launcher_pins)
    if job:
        tx = send(0,0,equiv.deployment(w,addrs),'deploy')
        dep = p.success(w,tx)
        opening = dep.blockNumber
        wait(lambda cp:cp['height']>=opening)
        check(dep.blockHash==w.eth.get_block(opening).hash,'deployment reorg')
        contract = equiv.contract(w,dep.contractAddress)
        meta.update(deployment=tx,contract=contract.address)
    assets = addrs+([contract.address] if job else [])
    pre = wait(lambda cp:cp['height']>=opening)
    meta.update(opening=opening,initial=equiv_proofs.capture(w,assets,opening))
    path = 'v1/beacon/states/'+str(pre['slot'])+'/'
    meta['roster'] = finalized(gate,path+'validators')
    members = roster(meta['roster'],ident,cfg['n'])
    check(beacon.genesis_roster(members)==ident['genesis']['genesis_validators_root'],
          'genesis registry mismatch')
    sync = list(map(int,finalized(gate,path+'sync_committees')['validators']))
    chain = dict(identity=ident,pre=pre,sync=sync,addresses=addrs)
    service_pids = read(net/'pids.json')
    pids = [service_pids[k] for k in ('el','bn','vc')]
    check({p.name for p in (net/'validators').iterdir() if p.is_dir() and p.name.startswith('0x')}==
          set(members),'VC roster')
    write(out/'binding.json',binding(cfg,cell,members,chain,pids))
    genesis = int(ident['genesis']['genesis_time'])
    epoch = int((time_ns()//NS-genesis)//64)+2
    meta['epoch'] = epoch
    rows = offers(cell['kind'],cell['repeat'])
    tasks = {}
    eth_pilot.pause_until(monotonic_ns()+(genesis+(epoch-1)*64)*NS-time_ns())
    phase('idle')
    sleep(64)
    phase('service')
    zero = monotonic_ns()
    check(abs(time_ns()-(genesis+epoch*64)*NS)<NS, 'service alignment')
    cut = cell['interval_s']*NS
    draining = False
    next_cp = 0
    # Single dispatch thread serializes actor nonces. No receipt wait on the offer path.
    while True:
        alive()
        now = monotonic_ns()-zero
        if now>=cut and not draining:
            phase('drain')
            draining=True
        check(now<cut+300*NS,'drain timeout')
        if draining and all('final_ns' in r for r in rows):
            break
        changed=False
        for r in rows:
            if r['due_ns']>now or 'included_ns' in r:
                continue
            if 'sent_ns' not in r:
                r.update(sent_ns=monotonic_ns()-zero,txs=[],heights=[],offchain_ns=0)
                tasks[r['id']] = ([(i,v,fn,None) for i,_,fn,v in equiv.steps(contract,*p.args_for(r))]
                                    if job else [(ROLES.index(r['actor']),r['amount'],None,addrs[ROLES.index(r['to'])])])
            actions = tasks[r['id']]
            if len(r['txs'])>len(r['heights']):
                reply = gate.el('eth_getTransactionReceipt',r['txs'][-1])
                if reply is None:
                    continue
                check(int(reply['status'],16)==1,'execution reverted')
                r['heights'].append(int(reply['blockNumber'],16))
                changed=True
                if len(r['heights'])==1 and r['kind']=='paid':
                    r['offchain_ns']=deliver(r)
            if not actions:
                r['included_ns']=monotonic_ns()-zero
                continue
            r['txs'].append(send(*actions.pop(0)))
            changed=True
        if now>=next_cp and any('included_ns' in r and 'final_ns' not in r for r in rows):
            next_cp=now+NS//4
            try:
                cp=gate.checkpoint()
                for r in rows:
                    if 'included_ns' in r and 'final_ns' not in r and r['heights'][-1]<=cp['height']:
                        r.update(checkpoint=cp,final_ns=monotonic_ns()-zero)
                        changed=True
            except gate.Pending:
                pass
        if changed:
            p.save(work/'partial.json',rows)
        sleep(.025)
    phase('readback')
    write(out/'rows.json',rows)
    end = epoch+cell['interval_s']//64
    last = max(end,max(r['checkpoint']['epoch'] for r in rows))
    # Two complete extra epochs for the signed child link and delayed inclusion.
    post = wait(lambda cp:cp['epoch']>=last)
    wait(lambda cp:cp['epoch']>=post['epoch']+2)
    check(gate.identity(net)==ident and service_pids==read(net/'pids.json'), 'service changed')
    check(roster(finalized(gate,f"v1/beacon/states/{post['slot']}/validators"),ident,cfg['n'])==members,
          'validator drift')
    meta['terminal'] = post
    meta['final'] = equiv_proofs.capture(w,assets,post['height'])
    if job:
        meta['storage'] = equiv_storage.capture_jobs(w,meta['final'],contract.address,rows)
    write(out/'execution.json',meta)
    txs = eth_pilot.expected_actions(rows)
    if job:
        txs[meta['deployment']]=opening
    calls = {m:{tx:gate.el(m,tx) for tx in txs} for m in ('eth_getTransactionByHash','eth_getTransactionReceipt')}
    blocks = [gate.el('eth_getBlockByNumber',hex(h),False) for h in range(first['height'],post['height']+1)]
    write(out/'inclusion.json',dict(blocks=blocks,calls=calls))
    with (out/'beacon.jsonl').open('xb') as f:
        for rec in capture(gate,pre['slot'],post['slot']+64):
            f.write(encode(rec)+b'\n')
    alive()


def run(work,out,cfg,cell,bins,phase):
    import private_run as p
    script,gate,pins = stage(work,cfg['n'],cfg['limits']['logical_cpus'])
    p.prepare(work/'actors')
    net = work/'net'
    with (work/'launcher.log').open('xb') as f:
        proc = subprocess.Popen([sys.executable,'-I','-B',str(script),str(bins),
                                str(work/'actors/fund.json'),str(net)],cwd=work,stdout=f,stderr=subprocess.STDOUT)
        def alive():
            check(proc.poll() is None, 'stack stopped')
        try:
            until = monotonic_ns()+180*NS
            while monotonic_ns()<until:
                alive()
                if (net/'pins.json').exists():
                    try:
                        gate.cl('v1/node/syncing')
                        gate.el('eth_blockNumber')
                        break
                    except (OSError,ValueError):
                        pass
                sleep(.5)
            else:
                raise TimeoutError('stack startup')
            trial(work,out,cfg,cell,gate,pins,alive,phase)
        finally:
            if net.exists():
                (net/'STOP').touch()
            check(proc.wait(timeout=120)==0,'launcher exit')

def replay(out,cfg,cell):
    from contract import loads
    import equiv, equiv_storage, equiv_proofs
    import rlp
    from eth_utils import keccak
    from web3 import Web3
    from plan import ROLES
    import tempfile
    bound, rows = read(out/'binding.json'),read(out/'rows.json')
    meta, inc = read(out/'execution.json'),read(out/'inclusion.json')
    chain = bound['chain']
    a = meta['addresses']
    check(chain['addresses']==a and len(set(a))==len(a)==len(ROLES), 'actor roster')
    m = roster(meta['roster'],chain['identity'],cfg['n'])
    check(binding(cfg,cell,m,chain,bound['pids'])==bound, 'Ethereum binding')
    with tempfile.TemporaryDirectory() as tmp:
        check(stage(Path(tmp),len(m),cfg['limits']['logical_cpus'])[2]==meta['launch'],'generated launcher drift')
    first, post, opening = meta['first'],meta['terminal'],meta['opening']
    pre = chain['pre']
    check(meta['epoch']>=pre['head_slot']//32+2 and meta['epoch']<=pre['head_slot']//32+3,
          'service epoch drift')
    check(first['height']<=opening<=pre['height'] and pre['head_slot']<meta['epoch']*32,
          'stale opening or service')
    planned = offers(cell['kind'],cell['repeat'])
    for r,o in zip(rows,planned,strict=True):
        check(encode({k:r[k] for k in o})==encode(o) and
              r['sent_ns']<=r['included_ns']<=r['final_ns'] and
              pre['height']<min(r['heights'])<=max(r['heights'])<=r['checkpoint']['height']<=post['height'],
              'offer or receipt window')
    commands = eth_pilot.expected_actions(rows)
    job = cell['kind']!='payment'
    if job:
        check(meta['deployment'] not in commands and opening>first['height'],'deployment')
        commands[meta['deployment']]=opening
    else:
        check(first['height']==opening,'payment opening')
    calls,blocks = inc['calls'],inc['blocks']
    eth_pilot.check_chain(blocks,calls,commands,first,post)
    txs,receipts = calls['eth_getTransactionByHash'],calls['eth_getTransactionReceipt']
    def block(height):
        check(first['height']<=height<=post['height'],'EL range')
        return blocks[height-first['height']]
    def cost(tx):
        return int(receipts[tx]['gasUsed'],16)*int(receipts[tx]['effectiveGasPrice'],16)
    cp_list = [pre,post]+[r['checkpoint'] for r in rows]
    for cp in cp_list:
        check(block(cp['height'])['hash']==cp['execution_hash'],'checkpoint fork')
    assets = a+([meta['contract']] if job else [])
    balances = equiv_proofs.verify(meta['initial'],block(opening)['hash'])
    expected = dict.fromkeys(a,10**21)
    if job:
        t = txs[meta['deployment']]
        ctor = equiv.artifact()['creation'].removeprefix('0x')+''.join(x[2:].lower().zfill(64) for x in a[:4])
        address = keccak(rlp.encode([bytes.fromhex(a[0][2:]),0]))[-20:]
        check(t['input'].lower()=='0x'+ctor.lower() and t['from'].lower()==a[0].lower()
              and t['to'] is None and int(t['nonce'],16)==int(t['value'],16)==0
              and bytes.fromhex(meta['contract'][2:])==address,'deployment mismatch')
        expected[a[0]]-=cost(meta['deployment'])
        expected[meta['contract']]=0
        c = Web3().eth.contract(address=meta['contract'],abi=equiv.artifact()['abi'])
        equiv_storage.verify_jobs(meta['final'],meta['storage'],c.address,rows)
        check(keccak(bytes.fromhex(meta['storage']['runtime'][2:]))==
              bytes.fromhex(meta['initial']['accounts'][-1]['codeHash'][2:]), 'opening runtime')
    check(balances==expected and list(balances)==assets, 'opening proof')
    for r in rows:
        actor,recipient = (a[ROLES.index(r[k])] for k in ('actor','to'))
        actions = [(actor,recipient,r['amount'],'0x')]
        if job:
            steps = equiv.steps(c,r['id'],r['amount'],r['spec'],r['evidence'],r['verdict'],r['kind']=='refund')
            actions = [(a[i],c.address,val,fn._encode_transaction_data()) for i,_,fn,val in steps]
        previous=(-1,-1)
        for txid,(sender,dest,value,data) in zip(r['txs'],actions,strict=True):
            tx=txs[txid]
            pos=(int(tx['blockNumber'],16),int(tx['transactionIndex'],16))
            check(pos>previous and tx['from'].lower()==sender.lower() and tx['to'].lower()==dest.lower()
                  and int(tx['value'],16)==value and tx['input']==data,'signed action mismatch')
            expected[sender]-=cost(txid)
            previous=pos
        expected[actor]-=r['amount']
        expected[recipient]+=r['amount']
    check(equiv_proofs.verify(meta['final'],post['execution_hash'])==expected,'fees, balances or escrow')
    window = range(meta['epoch'],meta['epoch']+cell['interval_s']//64)
    with (out/'beacon.jsonl').open('rb') as f:
        verified = beacon.verify(bound,(loads(line) for line in f),window,cp_list)
    # These are required canonical inclusions. Unincluded broadcasts cannot
    # be proven from the chain and get no additional credit.
    expected_duties=dict(proposals=32*len(window),attestations=len(m)*len(window),
                         sync=len(set(chain['sync']))*32*len(window))
    check(expected_duties==verified['duties'],'wrong signed service totals')
    verified['duties']={k:dict(assigned=v,performed=v,included=v)
                        for k,v in expected_duties.items()}
    return dict(verified,rows=rows,tip=post['execution_hash'],height=post['height'],
                balances=expected,terminal_escrow=0)
