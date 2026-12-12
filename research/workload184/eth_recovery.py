"""One post-run, same-host, clean stop and restart of this disposable PoS stack."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
from eth_gate import checkpoint, el, identity, Pending, require
from eth_net import PINS, sha, FEE


def projection(doc, cp):
    """Observe the finalized participant and escrow state apart from validator rewards."""
    rows = {}
    for address in [*doc['addresses'], *(r['contract'] for r in doc['runs'])]:
        proof = el('eth_getProof',address,[],hex(cp['height']))
        rows[address] = [proof[k] for k in ('nonce','balance','storageHash','codeHash')]
    for run in doc['runs']:
        require(int(rows[run['contract']][1],16) == 0, 'escrow not empty')
    return hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest()


def recover(root, bins, doc, output):
    # Only the launcher for this newly created root watches STOP. No signal is
    # sent to an existing pid. This process stops only its own replacement stack.
    require(not (root/'STOP').exists() and not output.exists(), 'already stopped or measured')
    require(all(sha(bins/k) == v for k,v in PINS.items()), 'wrong binary')
    pids = json.loads((root/'pids.json').read_text())
    require(set(pids) == {'bn','el','vc'}, 'wrong process set')
    for role,pid in pids.items():
        target = Path('/proc')/str(pid)
        require((target/'cwd').resolve() == root, 'wrong workspace')
        name = 'geth' if role == 'el' else 'lighthouse'
        require((target/'exe').resolve() == (bins/name).resolve(), 'unexpected client')
    require(identity(root) == doc['gate']['identity'], 'unrecognized private fixture')
    before = checkpoint()
    require(before['height'] >= doc['terminal']['height'], 'run not finalized')
    expected = projection(doc,before)
    report = dict(before=before, participant_state_sha256=expected)
    t0 = time.monotonic_ns()
    elapsed = lambda: time.monotonic_ns()-t0
    (root/'STOP').touch(exist_ok=False)
    while any((Path('/proc')/str(pid)).exists() for pid in pids.values()):
        require(elapsed() < 35*10**9, 'clean shutdown exceeded 35s')
        time.sleep(.05)
    report['stopped_ns'] = elapsed()
    for path in ['el/geth/chaindata','beacon','validators/slashing_protection.sqlite','jwt']:
        require((root/path).exists(), 'missing durable state')
    stack = []
    def client(role, args):
        with (root/('restart-'+role+'.log')).open('xb') as out:
            stack.append(subprocess.Popen([str(bins/args[0]),*args[1:]],cwd=root,stdout=out,stderr=subprocess.STDOUT))
    try:
        client('el', ['geth','--datadir','el','--cache','256','--networkid','184184','--syncmode','full',
                      '--maxpeers','0','--nodiscover','--nat','none','--ipcdisable','--http','--http.addr','127.0.0.1',
                      '--http.port','18545','--http.api','eth,net,web3','--authrpc.addr','127.0.0.1',
                      '--authrpc.port','18551','--authrpc.jwtsecret','jwt','--miner.gaslimit','60000000'])
        lh = ['lighthouse','--testnet-dir',str(root),'--datadir',str(root),'--logfile-max-number','0','--log-color=false']
        client('bn', [*lh,'bn','--execution-endpoint','http://127.0.0.1:18551','--execution-jwt','jwt',
                      '--http','--http-address','127.0.0.1','--http-port','15052','--listen-address','127.0.0.1',
                      '--port','19000','--disable-upnp','--disable-enr-auto-update','--target-peers','0',
                      '--allow-insecure-genesis-sync','--disable-optimistic-finalized-sync'])
        # No --init-slashing-protection on restart. Existing protection is required.
        client('vc', [*lh,'vc','--beacon-nodes','http://127.0.0.1:15052','--suggested-fee-recipient',FEE])
        while elapsed() < 180*10**9:
            require(all(p.poll() is None for p in stack), 'replacement stack stopped')
            try:
                if 'identity_ns' not in report:
                    require(identity(root) == doc['gate']['identity'], 'genesis or roster drift')
                    report['identity_ns'] = elapsed()
                cp = checkpoint()
            except (OSError,Pending):
                time.sleep(.25)
                continue
            require(cp['height'] >= before['height'], 'finality regressed')
            if cp['head_height'] > before['head_height'] and 'head_ns' not in report:
                old = el('eth_getBlockByNumber',hex(before['height']),False)
                require(old['hash'] == before['execution_hash'] and projection(doc,cp) == expected,
                        'checkpoint or participant state changed')
                report.update(head_ns=elapsed(), first_head=cp)
                print('resumed',report['head_ns'],flush=True)
            if 'head_ns' in report and cp['height'] > before['height']:
                require(projection(doc,cp) == expected, 'post-restart participant state changed')
                report.update(checkpoint_ns=elapsed(),after=cp)
                with output.open('x') as file:
                    json.dump(report,file,indent=2,sort_keys=True)
                    file.write('\n')
                print('advanced',report['checkpoint_ns'],flush=True)
                while not (root/'END-RESTART').exists():
                    require(all(p.poll() is None for p in stack), 'replacement stack stopped')
                    time.sleep(.5)
                return
            time.sleep(.25)
        raise TimeoutError('no new checkpoint within restart budget')
    finally:
        for p in reversed(stack):
            if p.poll() is None:
                p.terminate()
                p.wait(timeout=30)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for field in ('root','bins','eth_json','out'):
        p.add_argument(field,type=Path)
    args = p.parse_args()
    os.umask(0o077)
    os.environ.update(GOMAXPROCS='2', RAYON_NUM_THREADS='2', TOKIO_WORKER_THREADS='2', NO_PROXY='127.0.0.1,localhost')
    recover(args.root.resolve(),args.bins.resolve(),json.loads(args.eth_json.read_bytes()),args.out)
