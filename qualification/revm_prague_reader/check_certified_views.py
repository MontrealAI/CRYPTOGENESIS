"""Compare REVM with the installed EELS worker on the same certified vault state."""

from argparse import ArgumentParser
from contextlib import closing, nullcontext
from hashlib import file_digest
import json
from pathlib import Path
from subprocess import Popen
import sys
from tempfile import TemporaryFile
from time import perf_counter_ns
from unittest.mock import patch

from cryptogenesis.wallet import read_json
from qualification.native_history import NativeHistory, seal_reader
from qualification.prague_live_launcher import operator_launcher
from qualification.unified_network import StandardCrypto
from sovereign_compute import evm, prague_state_execution as issued


def cases(artifacts, report):
    operations = [
        ('asset', 'totalSupply()', []),
        ('asset', 'balanceOf(address)', ['alice']),
        ('asset', 'balanceOf(address)', ['vault']),
        ('asset', 'allowance(address,address)', ['alice', 'vault']),
        ('vault', 'asset()', []),
        ('vault', 'decimals()', []),
        ('vault', 'totalAssets()', []),
        ('vault', 'totalSupply()', []),
        ('vault', 'balanceOf(address)', ['alice']),
        ('vault', 'allowance(address,address)', ['alice', 'delegate']),
        ('vault', 'previewDeposit(uint256)', [128 * 10**36]),
        ('vault', 'previewMint(uint256)', [15 * 10**33]),
        ('vault', 'previewWithdraw(uint256)', [15 * 10**33]),
        ('vault', 'previewRedeem(uint256)', [128 * 10**36]),
    ]
    names = {'asset': 'QualificationAsset', 'vault': 'QualificationVault'}
    for target, signature, arguments in operations:
        if signature not in artifacts[names[target]]['selectors']:
            raise ValueError(f'compiled contract lacks the registered {target}.{signature}')
        selector = artifacts[names[target]]['selectors'][signature]
        words = ''.join(format(int(report['addresses'][value], 16) if isinstance(value, str) else value, '064x')
                        for value in arguments)
        yield target, signature, selector + words


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('archive', type=Path)
    parser.add_argument('checkpoint', type=Path)
    parser.add_argument('compilation', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    summary = json.loads((args.archive / 'report.json').read_bytes())
    pin = read_json(args.checkpoint)
    artifacts = json.loads(args.compilation.read_bytes())['artifacts']
    backend = StandardCrypto(memory_library='/usr/lib/x86_64-linux-gnu/libcrypto.so.3')
    with closing(NativeHistory(read_json(args.archive / 'genesis.json'), pin['chain_id'],
                               seal_reader(args.archive / 'seals'), backend=backend)) as history, TemporaryFile() as diagnostics:
        with operator_launcher(1):
            history.advance(pin['height'], pin['block_id'])
        state = history.ledger
        if state.state_commitment() != pin['state_root']:
            raise ValueError('the checkpoint does not bind the tested vault state')
        inputs = list(cases(artifacts, summary))

        def start_revm(_command, **options):
            options['stderr'] = diagnostics
            return Popen([str(binary)], **options)

        modes = ('stock-eels', 'supervised-eels', 'revm-static')
        observations = {name: [] for name in modes}
        discovered = {}
        for iteration in range(3):
            for mode in modes[iteration:] + modes[:iteration]:
                runner = (operator_launcher(1) if mode == 'supervised-eels' else
                          patch.object(issued, 'Popen', start_revm) if mode == 'revm-static' else nullcontext())
                before = perf_counter_ns()
                details = []
                with runner:
                    for target, signature, calldata in inputs:
                        address = summary['addresses'][target][2:]
                        code = state._state['compute']['evm'][address]['code']
                        try:
                            observed = issued.query(state, summary['roles']['alice'], address,
                                                    evm.code_commitment(code), calldata, gas=200_000)
                        except BaseException:
                            diagnostics.seek(0)
                            print(f'{mode} {target}.{signature}', file=sys.stderr)
                            print(diagnostics.read(4000).decode(errors='replace'), file=sys.stderr)
                            raise
                        details.append({'target': target, 'method': signature, 'receipt': observed})
                observations[mode].append(perf_counter_ns() - before)
                if mode in discovered and details != discovered[mode]:
                    raise ValueError(f'{mode} is not repeatable')
                discovered[mode] = details
        disagreements = [{name: discovered[name][index] for name in modes}
                         for index in range(len(inputs))
                         if any(discovered[name][index] != discovered[modes[0]][index] for name in modes[1:])]
        with binary.open('rb') as data:
            binary_hash = file_digest(data, 'sha256').hexdigest()
        result = {'verdict': 'PASS' if not disagreements else 'FAIL', 'checkpoint': pin,
                  'revm_binary_sha256': binary_hash, 'views': len(inputs), 'probe_runs_ns': observations,
                  'receipts': discovered, 'disagreements': disagreements}
        args.output.write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
        print(json.dumps({key: result[key] for key in ('verdict', 'views', 'probe_runs_ns', 'revm_binary_sha256')},
                         sort_keys=True))
        if disagreements:
            raise SystemExit(1)


if __name__ == '__main__':
    main()
