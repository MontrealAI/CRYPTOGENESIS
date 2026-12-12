"""Start one fresh accelerated valueless local Ethereum PoS benchmark stack."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import signal
import subprocess
import time
import uuid

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from py_ecc.bls import G2ProofOfPossession as BLS

PINS = {
    'geth': '0abd10aa1ade75ef4caab7a18cfd2a5b3cdc8ba2ef2acdba5a3bf749ffb406a2',
    'lighthouse': 'eb3ed7ad91762d86609b393372eebb57c95e8e76a389105ce5431a9217dae5b5',
    'eth-genesis-state-generator': 'd51298508f16cd75a600488526dccdda3b66f5a853cf5572922df168adc31585',
    'mainnet.yaml': '5b19524c7ce889478f682f77cc15778f3ec6b1f61dbbff404574336495993c95',
}
SYSTEM = Path(__file__).resolve().parents[2]/'qualification/erc4626_portability/geth-prague-system-alloc.json'
FEE = "0x" + "ab"*20
CHAIN = 184184
COUNT = 64


def sha(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def make_validator(root):
    """One new private fixture validator and encrypted EIP-2335 keystore."""
    key = BLS.KeyGen(secrets.token_bytes(32))
    pub = BLS.SkToPk(key).hex()
    password = secrets.token_hex(32)
    salt, iv = secrets.token_bytes(32), secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 262144, 32)
    enc = Cipher(algorithms.AES(derived[:16]), modes.CTR(iv)).encryptor()
    msg = enc.update(key.to_bytes(32, 'big')) + enc.finalize()
    keystore = dict(version=4, uuid=str(uuid.uuid4()), path="", pubkey=pub, crypto={
        'kdf': dict(function='pbkdf2', params=dict(dklen=32, c=262144, prf='hmac-sha256', salt=salt.hex()), message=''),
        'checksum': dict(function='sha256', params={}, message=hashlib.sha256(derived[16:] + msg).hexdigest()),
        'cipher': dict(function='aes-128-ctr', params=dict(iv=iv.hex()), message=msg.hex())})
    target = root/'validators'/('0x'+pub)
    target.mkdir(parents=True)
    (target/'voting-keystore.json').write_text(json.dumps(keystore))
    (root/'secrets'/('0x'+pub)).write_text(password)
    return pub + ':01' + '00'*11 + FEE[2:] + ':32000000000\n'


def config(root, bins, fund):
    if sha(SYSTEM) != '5a79b3cfd610218e249892ac3dbcded3ae00621cde308f9779d47faff4f1e6e1':
        raise ValueError('wrong system contracts')
    alloc = json.loads(SYSTEM.read_text())['alloc']
    for address, entry in json.loads(fund.read_text()).items():
        addr = address[2:].lower()
        if (not re.fullmatch(r'0x[0-9a-fA-F]{40}', address) or addr in alloc
                or addr == FEE[2:] or entry != {'balance': '1000000000000000000000'}):
            raise ValueError('invalid TEST prefund')
        alloc[addr] = entry
    (root/'secrets').mkdir()
    (root/'validators.txt').write_text(''.join(make_validator(root) for _ in range(COUNT)))
    (root/'jwt').write_text(secrets.token_hex(32))
    now = int(time.time())
    chain = {k+'Block': 0 for k in 'homestead eip150 eip155 eip158 byzantium constantinople petersburg istanbul muirGlacier berlin london arrowGlacier grayGlacier mergeNetsplit'.split()}
    chain.update(chainId=CHAIN, terminalTotalDifficulty=0, shanghaiTime=0, cancunTime=0, pragueTime=0, osakaTime=0,
                 depositContractAddress='0x00000000219ab540356cbb839cbe05303d7705fa',
                 blobSchedule={name:dict(target=t,max=m,baseFeeUpdateFraction=n)
                               for name,t,m,n in [('cancun',3,6,3338477),('prague',6,9,5007716),('osaka',6,9,5007716)]})
    genesis = dict(config=chain, timestamp=hex(now), gasLimit=hex(60000000),
                   difficulty='0x0', baseFeePerGas=hex(10**9), alloc=alloc)
    (root/'genesis.json').write_text(json.dumps(genesis))
    cfg = (bins/'mainnet.yaml').read_text()
    values = dict(CONFIG_NAME="'workload184'", GENESIS_DELAY=18, MIN_GENESIS_TIME=now,
                  TERMINAL_TOTAL_DIFFICULTY=0, MIN_GENESIS_ACTIVE_VALIDATOR_COUNT=COUNT,
                  SECONDS_PER_SLOT=2, SLOT_DURATION_MS=2000, SECONDS_PER_ETH1_BLOCK=2,
                  DEPOSIT_CHAIN_ID=CHAIN, DEPOSIT_NETWORK_ID=CHAIN)
    for i, fork in enumerate('GENESIS ALTAIR BELLATRIX CAPELLA DENEB ELECTRA FULU'.split()):
        values[fork+'_FORK_VERSION'] = f'0x{i:02x}018418'
        if i:
            values[fork+'_FORK_EPOCH'] = 0
    for key, val in values.items():
        cfg, count = re.subn(r'^'+key+r':.*$', f'{key}: {val}', cfg, flags=re.MULTILINE)
        if count != 1:
            raise ValueError(key)
    (root/'config.yaml').write_text(cfg)
    (root/'deposit_contract_block.txt').write_text('0')
    (root/'boot_enr.yaml').write_text('[]')


def start(root, bins):
    processes = {}
    def run(name, args, wait=False):
        with (root/(name+'.log')).open('wb') as file:
            p = subprocess.Popen([str(bins/args[0]), *args[1:]], cwd=root, stdout=file, stderr=subprocess.STDOUT)
        processes[name] = p
        if wait and p.wait():
            raise RuntimeError(name+' failed')
    try:
        run('gen', ['eth-genesis-state-generator','beaconchain','--eth1-config','genesis.json',
                    '--config','config.yaml','--additional-validators','validators.txt','--state-output','genesis.ssz'], True)
        geth = ['geth','--datadir','el','--cache','256']
        run('init', [*geth,'init','genesis.json'], True)
        run('el', [*geth,'--networkid',str(CHAIN),'--syncmode','full','--maxpeers','0','--nodiscover',
                   '--nat','none','--ipcdisable','--http','--http.addr','127.0.0.1','--http.port','18545',
                   '--http.api','eth,net,web3','--authrpc.addr','127.0.0.1','--authrpc.port','18551',
                   '--authrpc.jwtsecret','jwt','--miner.gaslimit','60000000'])
        lh = ['lighthouse','--testnet-dir',str(root),'--datadir',str(root),'--logfile-max-number','0','--log-color=false']
        run('bn', [*lh,'bn','--execution-endpoint','http://127.0.0.1:18551','--execution-jwt','jwt',
                   '--http','--http-address','127.0.0.1','--http-port','15052','--listen-address','127.0.0.1',
                   '--port','19000','--disable-upnp','--disable-enr-auto-update','--target-peers','0',
                   '--allow-insecure-genesis-sync','--disable-optimistic-finalized-sync'])
        run('vc', [*lh,'vc','--beacon-nodes','http://127.0.0.1:15052','--init-slashing-protection',
                   '--suggested-fee-recipient',FEE])
        (root/'pids.json').write_text(json.dumps({k:p.pid for k,p in processes.items() if k in ('el','bn','vc')}))
        hashes = {name:sha(root/name) for name in ('config.yaml','genesis.json','genesis.ssz','validators.txt')}
        (root/'pins.json').write_text(json.dumps(dict(files=hashes, binaries=PINS)))
        while not (root/'STOP').exists():
            for name, p in processes.items():
                if name in ('el','bn','vc') and p.poll() is not None:
                    raise RuntimeError(name+' stopped')
            time.sleep(1)
    finally:
        for p in reversed(list(processes.values())):
            if p.poll() is None:
                p.terminate()
                p.wait(timeout=30)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bins', type=Path)
    parser.add_argument('fund', type=Path)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    for path, pin in PINS.items():
        if sha(args.bins/path) != pin:
            raise ValueError('pin mismatch: '+path)
    args.root.mkdir()
    os.environ.update(GOMAXPROCS='2', RAYON_NUM_THREADS='2', TOKIO_WORKER_THREADS='2', NO_PROXY='127.0.0.1,localhost')
    config(args.root, args.bins, args.fund)
    start(args.root.resolve(), args.bins.resolve())


if __name__ == '__main__':
    main()
