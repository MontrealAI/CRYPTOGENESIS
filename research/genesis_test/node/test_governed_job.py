"""Private TEST only. Generate fixtures with job_followup.py --export NEW.

Run with PYTHONPATH=. python3 research/genesis_test/node/test_governed_job.py NEW
SHA256_OF_PINS_JSON. Requires CHROMIUM=path-to-browser or Playwright Chromium, Playwright and Wallet's locked browser
dependencies in wallet-adapters/browser. This test never releases keys.
"""
import argparse
import json
import os
import subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from cryptogenesis.codec import canonical, loads
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger

HERE = Path(__file__).resolve().parent
WALLET = HERE.parents[2] / 'wallet-adapters/browser'


class Reader(StandardCrypto):
    def sign(self, *args, **kwargs):
        raise RuntimeError('unexpected signing')
    generate = sign


def require(ok, message):
    if not ok:
        raise ValueError(message)


def native(folder, trusted):
    started = perf_counter_ns()
    raw = (folder / 'pins.json').read_bytes()
    require(sha256(raw).hexdigest() == trusted, 'wrong independently retained pin')
    pins = loads(raw)
    proof = (folder / 'jobs.jsonl').read_bytes()
    rounds = (folder / 'rounds.jsonl').read_bytes()
    require(max(len(proof), len(rounds)) <= 16 * 1024 * 1024, 'proof size')
    genesis, _, *blocks = proof.splitlines()
    receipts = rounds.splitlines()
    require(len(blocks) == len(receipts) == pins['height'] == 11, 'length mismatch')
    chain = StandardNativeLedger(loads(genesis), Reader())
    require(chain.chain_id == pins['chain'], 'wrong chain')
    for height, (body, receipt) in enumerate(zip(blocks, receipts, strict=True), 1):
        seal = loads(receipt)
        require(canonical(seal['native_block']) == body, 'different wallet proof')
        chain = verify_certified(chain, seal)
        if height == 1:
            obligation = canonical(chain.state['compute']['jobs'])
        if height == 2:
            require(obligation == canonical(chain.state['compute']['jobs']), 'changed obligation')
    require(chain.tip == pins['tip'] and chain.state_commitment() == pins['root'], 'wrong terminal checkpoint')
    require(pins['balances'] == {k: v['balance'] for k, v in chain.state['accounts'].items()}, 'wrong balances')
    return perf_counter_ns() - started


def refusals(lines):
    # Test the signatures themselves, outside the signed block body.
    for label, line, path in [
        ('finality', 2, ['certificate']),
        ('governor', 3, ['body', 'transactions', 0, 'approvals']),
        ('storage reviewer', 3, ['body', 'transactions', 0, 'proof']),
        ('worker', 4, ['body', 'transactions', 0, 'signatures']),
        ('job reviewer', 5, ['body', 'transactions', 0, 'signatures']),
        ('sponsor', 6, ['body', 'transactions', 0, 'signatures']),
    ]:
        obj = loads(lines[line].encode())
        sig = obj
        for key in path:
            sig = sig[key]
        if 'ml-dsa-65' not in sig:
            sig = next(iter(sig.values()))
        value = sig['ml-dsa-65']
        sig['ml-dsa-65'] = ('A' if value[0] != 'A' else 'B') + value[1:]
        yield label, [*lines[:line], canonical(obj).decode(), *lines[line + 1:]]
    yield 'truncation', lines[:-1]
    yield 'duplicate settlement', [*lines, lines[-1]]
    yield 'reordered receipt', [*lines[:3], lines[4], lines[3], *lines[5:]]
    yield 'changed rights', [lines[0], lines[1].replace('sponsor-0', 'sponsor-1'), *lines[2:]]


def browser(folder, trusted):
    from playwright.sync_api import sync_playwright

    with TemporaryDirectory() as temp, sync_playwright() as runner:
        bundle = Path(temp) / 'jobs.js'
        subprocess.run([WALLET / 'node_modules/.bin/esbuild', HERE / 'job_wallet.mjs', '--bundle',
                        '--platform=browser', '--global-name=Jobs', '--outfile=' + str(bundle)], check=True)
        instance = runner.chromium.launch(executable_path=os.environ.get('CHROMIUM'))
        page = instance.new_page(offline=True)
        requests = []
        page.on('request', lambda r: requests.append(r.url))
        page.add_script_tag(path=bundle)
        pins = (folder / 'pins.json').read_text()
        proof = (folder / 'jobs.jsonl').read_text()

        def verify(raw, pin):
            return page.evaluate('''([text, pins, hash]) => {
                try {return Jobs.verifyJobs(text,pins,hash)}
                catch (error) {return {refused:error.message}}
            }''', [raw, pins, pin])

        started = perf_counter_ns()
        result = verify(proof, trusted)
        wall = perf_counter_ns() - started
        require(result.get('tip') == json.loads(pins)['tip'], str(result))
        rejected = {}
        for name, data in refusals(proof.splitlines()):
            verdict = verify('\n'.join(data) + '\n', trusted)
            require('refused' in verdict, name)
            rejected[name] = verdict['refused']
        for name, pin in [('wrong pin', '0' * 64), ('missing pin', '')]:
            verdict = verify(proof, pin)
            require(verdict.get('refused') == 'pin', name)
            rejected[name] = verdict['refused']
        require(not requests, 'network request')
        version = instance.version
        instance.close()
        return dict(result=result, chromium=version, browser_ns=wall, refused=rejected, requests=0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    parser.add_argument('trusted')
    args = parser.parse_args()
    recovery = native(args.directory, args.trusted)
    print(json.dumps(dict(native_recovery_ns=recovery, **browser(args.directory, args.trusted)), indent=2))
