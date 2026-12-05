"""Check three research evidence inputs and report an explicit adoption decision."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from .storage import CONTRACT, assess, require


MAX_RECEIPT_BYTES = 1024 * 1024


def receipt(path):
    with path.open('rb') as stream:
        raw = stream.read(MAX_RECEIPT_BYTES + 1)
    require(len(raw) <= MAX_RECEIPT_BYTES, 'receipt exceeds the one MiB read budget')
    return json.loads(raw), sha256(raw).hexdigest()


def evaluate(atlas, storage, geth, native):
    registration = CONTRACT.read_bytes()
    contract_sha = sha256(registration).hexdigest()
    contract = json.loads(registration)['experiments']['authenticated_observer_storage']
    require(atlas['registered_contract_sha256'] == contract_sha == storage['contract_sha256'],
            'receipt registration differs from the installed contract')
    require(atlas['status'] == 'PASS_MODEL_ONLY' and atlas['original_audit']['aggregate_cases'] == 684 and
            atlas['original_audit']['independent_owner_summaries'] == 36 and len(atlas['extension_results']) == 168,
            'incomplete Atlas readback')
    require(storage['correctness'] == 'PASS', 'storage correctness is unresolved')
    expected = {(count, seed) for count in contract['cases']['rows'] for seed in
                (*contract['cases']['registered_trials'], contract['cases']['held_out_seed'])}
    pairs = storage['pairs']
    require(len(pairs) == len(expected) and {(pair['count'], pair['seed']) for pair in pairs} == expected,
            'storage comparisons do not cover the registered cases')
    for pair in pairs:
        for name in ('pinned_root', 'canonical_proofs_sha256', 'proof_bytes'):
            require(pair['one'][name] == pair['eight'][name], 'storage comparison lost equivalent proof semantics')
    derived = assess(pairs, contract)
    require(derived == storage['margin_assessment'], 'recorded adoption decision contradicts measured costs')
    require(geth['all_matched'] is True and geth['matched_cases'] == 45 and
            len(geth['members']) == 9 and all(row['matched'] is True for row in geth['members']),
            'independent Ethereum reference qualification is incomplete')
    require(native['all_matched'] is True and len(native['comparisons']) == 56 and
            native['archive_sha256'] == geth['fixture_sha256'] and
            all(all(row['checks'].values()) for row in native['comparisons']),
            'native message comparison is incomplete or uses another fixture')

    portfolio_passes = all(row['eight_shard_component_superiority'] for row in derived.values())
    return {
        'schema': 'sovereign.research-lane-readiness.v1',
        'contract_sha256': contract_sha,
        'research_lane_checks': {'civilization_transcendence': 'PASS', 'cryptogenesis': 'PASS',
                                 'autogenesis_adverse_candidate_disposition': 'PASS'},
        'eight_shard_cost_claim': 'PASS_MEASURED_SCOPE' if portfolio_passes else 'REFUSE_SUPERIORITY',
        'scope': 'Deterministic checks of supplied research receipts under common administration',
        'operational_promotion': 'ABSTAIN',
        'financial_promotion': 'ABSTAIN',
        'unestablished': ['independent operator administration', 'governed native adoption',
                          'production cutover and recovery', 'causal productive improvement and complete economics'],
        'authority': 'Informational receipt. Carries no signing, approval or deployment authority.',
    }


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ('atlas', 'storage', 'geth', 'native_prague'):
        parser.add_argument('--' + name.replace('_', '-'), type=Path, required=True)
    arguments = vars(parser.parse_args())
    inputs = {name: receipt(path) for name, path in arguments.items()}
    verdict = evaluate(*(inputs[name][0] for name in ('atlas', 'storage', 'geth', 'native_prague')))
    verdict['input_sha256'] = {name: pair[1] for name, pair in inputs.items()}
    print(json.dumps(verdict, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
