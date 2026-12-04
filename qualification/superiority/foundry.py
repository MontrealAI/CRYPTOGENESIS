"""Compare Foundry reads against prior and candidate checkpoint RPC views."""

from argparse import ArgumentParser
from contextlib import contextmanager
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.request import build_opener, ProxyHandler, Request

from cryptogenesis.codec import canonical
from cryptogenesis.wallet import read_json
from qualification.prague_scale import AUTHOR, alias
from sovereign_compute import prague_rpc


@contextmanager
def listener(module, view):
    received = []
    original = view.dispatch

    def capture(raw):
        message = json.loads(raw)
        received.append({'method': message['method'], 'params': message.get('params', [])})
        return original(raw)

    view.dispatch = capture
    with module.LoopbackRPC(0, view) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}', received
        finally:
            server.shutdown()
            thread.join(timeout=5)
            view.dispatch = original


def rpc(url, method, *params):
    opener = build_opener(ProxyHandler({}))
    request = Request(url, data=canonical({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': list(params)}),
                      headers={'Content-Type': 'application/json'})
    with opener.open(request, timeout=15) as response:
        return json.load(response)


def open_baseline(source, expected):
    if sha256(source.read_bytes()).hexdigest() != expected:
        raise ValueError('baseline RPC module SHA-256 mismatch')
    spec = spec_from_file_location('sovereign_compute.qualification_prior_prague_rpc', source)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_probe(module, cast, genesis, directory, head, cwd):
    view = module.load_view(genesis, directory / 'seals', head)
    actor = '0x' + alias(view.chain, AUTHOR)
    vault = '0x' + read_json(directory / 'checkpoints.json')['vault']
    with listener(module, view) as (url, captured):
        old = rpc(url, 'eth_getTransactionCount', actor, 'latest')
        forbidden = rpc(url, 'eth_sendRawTransaction', '0x')
        result = run([str(cast), 'call', vault, 'deposits(address)(uint256)', actor, '--from', actor,
                      '--rpc-url', url, '--gas-limit', '200000', '--gas-price', '0', '--legacy'],
                     capture_output=True, cwd=cwd, text=True, timeout=45)
        if forbidden.get('error', {}).get('code') != -32601:
            raise ValueError('read-only RPC unexpectedly accepted a transaction submission')
    return {'nonce_read': old, 'write_refused': True, 'typed_call': {'exit': result.returncode,
            'stdout': result.stdout.strip().replace(url, 'LOOPBACK'), 'stderr': result.stderr.strip().replace(url, 'LOOPBACK')},
            'requests': captured}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('history', type=Path)
    parser.add_argument('retained_head', type=Path)
    parser.add_argument('cast', type=Path)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('--baseline-sha256', required=True)
    args = parser.parse_args()
    base = open_baseline(args.baseline, args.baseline_sha256)
    head = read_json(args.retained_head)
    genesis = read_json(args.history / 'genesis.json')
    cast = args.cast.resolve()
    with TemporaryDirectory() as cwd:
        before = run_probe(base, cast, genesis, args.history, head, cwd)
        after = run_probe(prague_rpc, cast, genesis, args.history, head, cwd)
    print(json.dumps({'certified_head': head, 'cast_sha256': sha256(cast.read_bytes()).hexdigest(),
                      'baseline_rpc_sha256': args.baseline_sha256, 'baseline': before, 'candidate': after},
                     indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
