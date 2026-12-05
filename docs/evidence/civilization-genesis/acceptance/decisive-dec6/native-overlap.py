"""Run the frozen three-Job extension on a fresh, valueless native fixture."""
from contextlib import closing
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
from time import perf_counter_ns
from unittest.mock import patch

import qualification
from cryptogenesis import ledger, sdk, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_network import StandardCrypto
from sovereign_compute import native_sdk
from sovereign_compute import prague_state_execution as execution

root, suite_root, issued, out = map(Path, sys.argv[1:])
assert Path(execution.__file__).is_relative_to(issued)
sys.path.insert(0, str(suite_root / 'qualification/agijobmanager_head_to_head/acceleration'))
qualification.__path__ = [*qualification.__path__, str(suite_root / "qualification")]
from fresh_fixture import build
from qualification.agijobmanager_head_to_head import native_lifecycle as lane

compiler_lab = Path('/tmp/sovereign-geth-refresh.n3SnnS')
contract_repo = Path('/tmp/sovereign-geth-app.uc8HDk')
module_file = suite_root / 'sovereign_compute/prague_worker_supervisor.py'
specification = importlib.util.spec_from_file_location('local_research_supervisor', module_file)
module = importlib.util.module_from_spec(specification)
specification.loader.exec_module(module)
manifest_sha = '7890ad000a545b3cbd362b9e8a5e92b77aac3ba7aaf330f634a6680f08a6961b'
new_plan = lane.checked_json(root / 'concurrent-plan.json', manifest_sha)
new_geth = root / 'geth-osaka-overlap-2/applied.json'
provider = Path('/usr/lib/x86_64-linux-gnu/libcrypto.so.3')
assert sha256(provider.read_bytes()).hexdigest() == 'a4e00ad0bb09d820ba5c41672567e965d4ca03153f7842751ef243355a569805'
crypto = StandardCrypto(memory_library=provider)
out.mkdir(mode=0o700)
start = perf_counter_ns()

with module.PragueWorkerSupervisor(issued, specification=execution.specification(), dependencies=execution.dependencies()) as supervisor, patch.object(execution, 'Popen', supervisor.start_guest):
    frozen, geth = lane.references()
    public = out / 'public'
    genesis, fixture, binding = build(public, crypto, 'overlap-applied', contract_repo, compiler_lab/'build',
                                      compiler_lab/'bin/solc', compiler_lab/'deps/node_modules')
    initial_supply = sdk.native_supply(fixture.ledger)['total']
    opening = lane.Reader(fixture.ledger, binding)
    lane.opening_checks(opening, frozen)
    prior = lane.unsigned_calls(opening, frozen, geth)
    native_points = opening.addresses | {"manager": opening.manager, "token": opening.token}
    old_geth_points = geth['roles'] | {'manager': geth['manager'], 'token': geth['token']}
    old_steps = lane.geth_steps(frozen['workload'], geth)
    signed_rows = []
    def certify(call):
        parent = fixture.ledger
        body = call['body']
        assert parent.transaction('compute', body['actor'], body['payload'], valid_for=1) == body
        signatures = wallet.sign_message(parent.crypto, fixture.keys[body['actor']], ledger.tx_message(body))
        assert set(signatures) == set(ledger.PQ_ONLY_ALGORITHMS)
        packet = ledger.envelope(body, signatures)
        fixture.include(packet, timestamp=call['certified_unix'])
        seal = fixture.seals.pop()
        current = fixture.ledger
        wallet.write_json(public/'seals'/f'{current.height:08d}.json', seal)
        return parent, current, seal['native_block']

    for call, reference in zip(prior, old_steps, strict=True):
        previous, current, block = certify(call)
        signed_rows.append(lane.verify_call(previous, current, block, call, native_points, old_geth_points, reference))
    native_base = prior[0]['certified_unix']
    geth_base = int(old_steps[0]['unix'])
    observed_baseline = lane.terminal_checks(lane.Reader(fixture.ledger, binding), frozen,
                                             geth['terminal'], native_base, geth_base)
    assert fixture.ledger.height == 43
    wallet.write_json(public/'baseline-terminal.json', state_head(fixture.ledger))
    assert observed_baseline['supply_micro_units'] == 840000000
    print('Certified original 28 signed application calls', flush=True)

    raw = new_geth.read_bytes()
    fresh_report_sha = sha256(raw).hexdigest()
    fresh_report = json.loads(raw)
    assert fresh_report['status'] == 'PASS_LOCAL_APPLICATION_CONTINUATION'
    latest = fresh_report['continuation']
    assert latest['completed_jobs'] == len(new_plan['jobs']) == len(set(job['id'] for job in new_plan['jobs'])) == 3
    references = latest['rows']
    new_geth_points = fresh_report['original']['roles'] | {'manager': fresh_report['original']['manager'],
                                                        'token': fresh_report['original']['token']}
    schedule = []
    jobs = new_plan['jobs']
    for job in jobs:
        schedule.append(('employer', 'createJob(string,uint256,uint256,string)',
                         (job['spec'], job['payout_micro_units'], new_plan['assignment_timeout_seconds'], 'Scoped multi-Job qualification'), None))
    for job in jobs: schedule.append(('agent', 'applyForJob(uint256,string,bytes32[])', (job['id'], '', []), None))
    for job in jobs: schedule.append(('agent', 'requestJobCompletion(uint256,string)', (job['id'], job['delivery']), None))
    for review in new_plan['reviewers']:
        for job in jobs: schedule.append((review, 'validateJob(uint256,string,bytes32[])', (job['id'], '', []), None))
    first = jobs[0]['id']
    schedule.extend([('reviewer1', 'finalizeJob(uint256)', (first,), 'InvalidState()'),
                     ('agent', 'acceptJob(uint256)', (first,), 'NotAuthorized()')])
    for job in jobs: schedule.append(('employer', 'acceptJob(uint256)', (job['id'],), None))
    schedule.append(('employer', 'acceptJob(uint256)', (first,), 'InvalidState()'))
    descriptors = [{'role': role, 'signature': signature, 'arguments': list(args), 'refusal': refusal}
                   for role, signature, args, refusal in schedule]
    wallet.write_json(public/'extension-plan.json', {'freeze_sha256': manifest_sha,
        'geth_report_sha256': fresh_report_sha, 'opening': state_head(fixture.ledger), 'calls': descriptors})
    matches = []

    for index, ((role, signature, args, refuse), reference) in enumerate(zip(schedule, references, strict=True), 1):
        parent = fixture.ledger
        reader = lane.Reader(parent, binding)
        method = signature.split('(', 1)[0]
        assert role == reference['role'] and method == reference['method'] and list(args) == reference['params']
        assert int(refuse is None) == reference['status']
        payload = native_sdk.proposal(parent, reader.actors[role], 'evm_call', {
            'to': reader.manager, 'code': reader.codes[reader.manager], 'data': lane.calldata(signature, args),
            'gas': lane.GAS_LIMIT, 'value': 0})['payload']
        call = {'role': role, 'label': role + ' ' + method, 'refusal': refuse,
                'body': parent.transaction('compute', reader.actors[role], payload, valid_for=1),
                'certified_unix': parent.state['certified_time']['timestamp'] + 1,
                'geth_transaction_gas': int(reference['signed']['gasUsed'])}
        previous, current, block = certify(call)
        receipt = lane.verify_call(previous, current, block, call, native_points, new_geth_points, reference['signed'])
        reader = lane.Reader(current, binding)
        state = {'balances': {name: str(reader.balance(address)) for name, address in
                              (reader.addresses | {'manager': reader.manager}).items()},
                 'liabilities': {name: str(value) for name, value in reader.liabilities().items()},
                 'supply': str(reader.one('totalSupply()', target=reader.token))}
        assert state == reference['state'], f'Application state disagrees at stage {index}: {call["label"]}'
        if index == len(jobs) * 2:
            assert int(state["liabilities"]["lockedEscrow"]) == int(latest["max_open_escrow"])
            for job in jobs:
                result = reader.read('getJobCore(uint256)', ['address', 'address', *(['uint256'] * 3), *(['bool'] * 3), 'uint8'], (job['id'],))
                assert lane.address(result[1]) == reader.addresses['agent'] and not result[5]
        row = {'index': index, 'native_height': current.height, 'native_block_id': current.tip,
               'geth_block_hash': reference['signed']['block'], 'state': state, 'receipt': receipt}
        wallet.write_json(out/f'extension-{index:02d}.json', row)
        matches.append(row)
        print('matched', index, current.height, call['label'], flush=True)

    for index, job in enumerate(jobs, new_plan['starting_next_completion_token']):
        assert lane.address(reader.one('ownerOf(uint256)', 'address', (index,))) == reader.addresses['employer']
        assert reader.one('tokenURI(uint256)', 'string', (index,)) == job['delivery']
    assert reader.one('nextJobId()') == 5 and reader.one('nextTokenId()') == 4
    assert reader.one('challengePeriodAfterApproval()') == frozen['workload']['post_approval_challenge_seconds']
    assert reader.one('completionReviewPeriod()') == frozen['workload']['completion_review_seconds']
    assert reader.one('totalSupply()', target=reader.token) == 840000000 and not any(reader.liabilities().values())
    terminal = state_head(fixture.ledger)
    assert sdk.native_supply(fixture.ledger)['total'] == initial_supply
    wallet.write_json(public/'terminal.json', terminal)
    with closing(NativeHistory(genesis, terminal['chain_id'], seal_reader(public/'seals'), retain_blocks=False, backend=crypto)) as replay:
        replay.advance(terminal['height'], terminal['block_id'])
        assert state_head(replay.ledger) == terminal
        cold = lane.Reader(replay.ledger, binding)
        assert cold.one('nextTokenId()') == 4 and not any(cold.liabilities().values())
    wallet.write_json(out/'result.json', {'status': 'PASS_FRESH_NATIVE_AND_GETH_LOCAL_APP_STATE_CONTINUATION',
        'plan_sha256': manifest_sha, 'fresh_geth_receipt_sha256': fresh_report_sha,
        'replay_sha256': sha256(canonical(terminal)).hexdigest(), 'native_terminal': terminal,
        'native_bound_runtime': execution.specification(), 'old_workload_calls': len(signed_rows),
        'extension_calls': len(matches), 'state_values_per_extension_checkpoint': 15,
        'overlapping_jobs': 3, 'same_manager': binding['manager'], 'keyless_cold_replay_verified': True,
        'terminal_state': matches[-1]['state'], 'elapsed_nanoseconds': perf_counter_ns() - start,
        'scope': 'Local valueless original certificates and three simultaneously assigned Jobs. V5 runtime from issued RC.9 with historical experimental supervisor instrumentation. No production consensus service qualification.'})
    print('PASS_FRESH_NATIVE_AND_GETH_LOCAL_APP_STATE_CONTINUATION', terminal['height'], flush=True)
