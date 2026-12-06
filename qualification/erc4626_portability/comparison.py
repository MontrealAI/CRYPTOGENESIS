"""Run matched signed ERC-4626 lifecycles and replay the exact native archives."""

from argparse import ArgumentParser
from contextlib import ExitStack, contextmanager
import json
from pathlib import Path
import platform
import re
from statistics import median
import subprocess
from time import perf_counter_ns
from unittest.mock import patch

from qualification.prague_live_launcher import operator_launcher
from qualification.revm_prague_reader.qualification_broker import worker_session
from qualification.unified_network import StandardCrypto
from sovereign_compute import prague_state_execution as issued

from . import qualify
from .oracle import ceiling


MODES = ('stock', 'supervised', 'revm')
VARIANTS = ('standard', 'wide')
EFFECT = ('case', 'status', 'logs', 'quote', 'state')
RC12_SOURCE = '86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa'
RC12_WHEEL = '42e11f9d8785177619185d01a7aae1ece285920780accd10e08af76060533e39'
PRIOR_VAULT_SOURCE = '16e573a0e6b27df6156c424a1bf393824dde49e7'
PRIOR_REVM_SOURCE = 'f27df71a50ba12ee53c11e623b1f9b540b90057b'
REVM_WORKER_SHA256 = '182bf0e907d936e852c88143fbcf9cd8113ea99ae9d9ffdeded1e9ed0dd46400'


def wide_fixture(plan, source):
    """Retain the earlier wide-value plan's scale, delegation and integer rounding."""
    precision = 10 ** plan['asset_decimals']
    scale = 128 * 10**19
    withdrawal = 15 * 10**15 * precision
    plan['schema'] = 'sovereign.erc4626-wide-value-registration.v1'
    plan['initial_asset_supply'] *= scale
    for operation in plan['operations']:
        operation[4] = [value * scale if isinstance(value, int) else value for value in operation[4]]
    amounts = {op[0]: op[4] for op in plan['operations']}
    qualify.require(amounts['fund-bob'][1] == 128 * 10**18 * precision, 'Wide funding differs')
    amounts['delegate-shares'][1] = 16 * 10**15 * precision
    amounts['delegate-withdraw'][0] = withdrawal
    alice = amounts['seed-vault'][0]
    assets = alice + amounts['credit-earned-yield'][1]
    deposit = amounts['deposit-round-down'][0]
    minted = amounts['mint-round-up'][0]
    bob = deposit * (alice + 1) // (assets + 1)
    assets += deposit + ceiling(minted * (assets + deposit + 1), alice + bob + 1)
    burned = ceiling(withdrawal * (alice + bob + minted + 1), assets + 1)
    amounts['redeem-bob'][0] = bob + minted
    amounts['redeem-alice'][0] = alice - burned
    initial_mint = '_mint(msg.sender, 1_000_000);'
    qualify.require(source.count(initial_mint) == 1, 'Registered mint fixture differs')
    return source.replace(initial_mint, f"_mint(msg.sender, {plan['initial_asset_supply']});")


def register_variant(args, campaign, variant):
    inputs = campaign / 'inputs'
    inputs.mkdir(parents=True)
    registered = json.loads(qualify.PLAN_PATH.read_bytes())
    registered.update(native_source=RC12_SOURCE, native_wheel_sha256=RC12_WHEEL)
    fixture = (qualify.ROOT / 'QualificationVault.sol').read_text(encoding='utf-8')
    if variant == 'wide':
        fixture = wide_fixture(registered, fixture)
    (inputs / 'QualificationVault.sol').write_text(fixture, encoding='utf-8')
    qualify.record(inputs / 'protocol.json', registered)
    for name in ('compile.cjs', 'geth-prague-system-alloc.json'):
        (inputs / name).write_bytes((qualify.ROOT / name).read_bytes())
    compiled = campaign / 'compiled.json'
    subprocess.run(['node', str((inputs / 'compile.cjs').resolve()), str(args.toolchain.resolve()),
                    str(args.upstream.resolve()), str(compiled.resolve())], check=True, timeout=60)
    return qualify.Audit(json.loads(compiled.read_bytes()), inputs)


@contextmanager
def measured_engine(mode, worker):
    observations = {name: {'calls': 0, 'nanoseconds': 0} for name in ('mutating', 'read_only')}
    with ExitStack() as scope:
        if mode == 'supervised':
            scope.enter_context(operator_launcher(1))
            launcher = issued.Popen
            qualify.require(launcher.supervisor is not None, 'The supervised producer did not start')
        elif mode == 'revm':
            scope.enter_context(worker_session(worker, REVM_WORKER_SHA256))
        exchange = issued._exchange

        def timed(request, account, slot):
            kind = 'read_only' if request['static'] else 'mutating'
            start = perf_counter_ns()
            answer = exchange(request, account, slot)
            observations[kind]['calls'] += 1
            observations[kind]['nanoseconds'] += perf_counter_ns() - start
            return answer

        scope.enter_context(patch.object(issued, '_exchange', timed))
        yield observations
        if mode == 'supervised':
            qualify.require(not launcher.reported_fallback, 'Supervised EELS fell back to the stock worker')


def authenticate_wheel(wheel):
    qualify.require(qualify.hash_file(wheel) == RC12_WHEEL, 'The immutable RC.12 wheel pin differs')
    qualify.verify_installation(wheel)
    qualify.verify_installed_module(wheel, 'qualification.prague_supervised_broker')
    qualify.verify_installed_module(wheel, 'qualification.prague_worker_supervisor')


def archive_pins(root):
    public = root / 'native-public'
    return {'report_sha256': qualify.hash_file(public / 'report.json'),
            'checkpoint_sha256': qualify.hash_file(root / 'native-recipient-pin.json')}


def match_rows(native):
    reference = native['revm']
    for lane in MODES:
        for row, other in zip(native[lane]['rows'], reference['rows'], strict=True):
            qualify.require(all(row[field] == other[field] for field in EFFECT)
                            and row['receipt']['evm'] == other['receipt']['evm']
                            and row['receipt']['fee'] == other['receipt']['fee']
                            and row['receipt']['evm_meter'] == other['receipt']['evm_meter'],
                            f"{lane} differs at {row['case']}")
        qualify.require(native[lane]['supply'] == reference['supply'], 'Native supply differs across engines')


def run_variant(args, variant):
    campaign = args.output / variant
    audit = register_variant(args, campaign, variant)
    qualify.require(qualify.hash_file(args.geth) == audit.plan['geth_sha256'], 'The enrolled Geth binary differs')
    native, measurements = {}, {}
    ordering = MODES if variant == 'standard' else tuple(reversed(MODES))
    for mode in ordering:
        root = campaign / mode
        root.mkdir()
        started = perf_counter_ns()
        with measured_engine(mode, args.worker) as exchanges:
            native[mode] = qualify.execute_native(audit, root, backend=StandardCrypto(memory_library=args.libcrypto))
        measurements[mode] = {'signed_lifecycle_ns': native[mode]['elapsed_ns'],
                              'wall_ns_including_setup': perf_counter_ns() - started,
                              'phase_ns': native[mode]['phase_ns'], 'prague_exchange': exchanges}
    match_rows(native)
    geth = campaign / 'geth'
    geth.mkdir()
    started = perf_counter_ns()
    evm = qualify.execute_geth(audit, args.geth, geth)
    geth_wall = perf_counter_ns() - started
    qualify.replay_geth(audit, args.geth, geth)
    cold = json.loads((geth / 'geth-keyless.json').read_bytes())
    selected = native['revm']
    gas = []
    for row, other in zip(selected['rows'], evm['rows'], strict=True):
        qualify.require(all(row[key] == other[key] for key in EFFECT), f"Geth differs at {row['case']}")
        gas.append({'case': row['case'], 'native_message_gas': row['receipt']['evm']['gas_used'],
                    'geth_transaction_gas': int(other['receipt']['gasUsed'], 16)})
    qualify.require(cold['receipts'] == len(selected['rows']) and cold['terminal'] == selected['rows'][-1]['state'],
                    'The Geth keyless terminal accounting differs')
    return {'compiled_sha256': qualify.hash_file(campaign / 'compiled.json'),
            'protocol_sha256': qualify.hash_file(audit.plan_path), 'operation_count': len(gas),
            'native_certificates': selected['head']['height'], 'expected_refusals': sum(not r['status'] for r in selected['rows']),
            'native_supply_raw': selected['supply'], 'terminal': cold['terminal'], 'gas': gas,
            'production_measurements': measurements,
            'geth': {'version': evm['reference'], 'signed_lifecycle_ns': evm['elapsed_ns'],
                     'wall_ns_including_setup': geth_wall, 'keyless_recovery_ns': cold['elapsed_ns']},
            'archives': {mode: archive_pins(campaign / mode) for mode in MODES}}


def produce(args):
    qualify.require(re.fullmatch(r'[0-9a-f]{40}', args.source), 'Provide the exact harness source commit')
    args.output.mkdir(parents=True)
    variants = {variant: run_variant(args, variant) for variant in VARIANTS}
    report = {'schema': 'sovereign.erc4626.native-engine-comparison.v1', 'result': 'MATCHED_SIGNED_EFFECTS',
              'harness_source': args.source, 'runtime_source': RC12_SOURCE, 'wheel_sha256': RC12_WHEEL,
              'prior_vault_source': PRIOR_VAULT_SOURCE, 'revm_worker_source': PRIOR_REVM_SOURCE,
              'revm_worker_sha256': REVM_WORKER_SHA256, 'system': platform.platform(), 'python': platform.python_version(),
              'scope': 'Local valueless lifecycles with identical native authorization and certificates. Geth runs a separately signed local Prague chain.',
              'timing_note': 'Prague exchange timings overlap the native phases and include worker startup, IPC and execution.',
              'variants': variants}
    path = args.output / 'production.json'
    qualify.record(path, report)
    return {'production_sha256': qualify.hash_file(path), 'operations': {name: row['operation_count'] for name, row in variants.items()}}


def verify(args):
    report_path = args.output / 'production.json'
    qualify.require(qualify.hash_file(report_path) == args.production_sha256, 'Production report differs from its independently selected pin')
    report = json.loads(report_path.read_bytes())
    qualify.require(report['schema'] == 'sovereign.erc4626.native-engine-comparison.v1'
                    and report['runtime_source'] == RC12_SOURCE and report['revm_worker_sha256'] == REVM_WORKER_SHA256,
                    'The selected replay scope differs')
    args.result.mkdir(parents=True)
    results = {}
    for variant in VARIANTS:
        expected = report['variants'][variant]
        campaign = args.output / variant
        compiled = campaign / 'compiled.json'
        audit = qualify.Audit(json.loads(compiled.read_bytes()), campaign / 'inputs')
        qualify.require(qualify.hash_file(compiled) == expected['compiled_sha256']
                        and qualify.hash_file(audit.plan_path) == expected['protocol_sha256'], 'Retained fixture identity differs')
        archive = campaign / 'revm'
        qualify.require(archive_pins(archive) == expected['archives']['revm'], 'Native archive differs from its enrolled report and checkpoint')
        peer_results = {mode: [] for mode in MODES}
        pin = archive / 'native-recipient-pin.json'
        for trial in range(args.repetitions):
            offset = trial % len(MODES)
            for mode in MODES[offset:] + MODES[:offset]:
                observed = args.result / variant / mode / str(trial + 1)
                observed.mkdir(parents=True)
                started = perf_counter_ns()
                with measured_engine(mode, args.worker) as exchanges:
                    qualify.replay_native(audit, observed, archive / 'native-public', pin, libcrypto=args.libcrypto)
                elapsed = perf_counter_ns() - started
                cold = json.loads((observed / 'native-keyless.json').read_bytes())
                qualify.require(cold['receipts'] == expected['operation_count'] and cold['certificates'] == expected['native_certificates']
                                and cold['terminal'] == expected['terminal'] and cold['keyless'], 'Native verifier differs from the frozen effects')
                peer_results[mode].append({'wall_ns': elapsed, 'archive_replay_ns': cold['elapsed_ns'], 'prague_exchange': exchanges})
        results[variant] = {'verified_certificates': expected['native_certificates'], 'matched_receipts': expected['operation_count'],
                            'keyless': True, 'observations': peer_results,
                            'median_replay_ns': {mode: int(median(v['archive_replay_ns'] for v in rows))
                                                 for mode, rows in peer_results.items()}}
    out = {'status': 'VERIFIED_SAME_ARCHIVES', 'production_sha256': args.production_sha256, 'variants': results}
    qualify.record(args.result / 'comparison.json', out)
    return out


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ('wheel', 'worker', 'libcrypto'):
        parser.add_argument('--' + name, required=True, type=Path)
    modes = parser.add_subparsers(dest='mode', required=True)
    create = modes.add_parser('produce')
    create.add_argument('--source', required=True)
    for name in ('toolchain', 'upstream', 'geth'):
        create.add_argument('--' + name, required=True, type=Path)
    inspect = modes.add_parser('verify')
    inspect.add_argument('--production-sha256', required=True)
    inspect.add_argument('--result', required=True, type=Path)
    inspect.add_argument('--repetitions', type=int, choices=range(1, 6), default=3)
    for mode in (create, inspect):
        mode.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output = args.output.resolve()
    authenticate_wheel(args.wheel)
    print(json.dumps(produce(args) if args.mode == 'produce' else verify(args), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
