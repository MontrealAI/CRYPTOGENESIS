"""Reconcile a separately pinned private ownership review to the exact native Genesis candidate."""

from argparse import ArgumentParser
from hmac import compare_digest
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cryptogenesis import codec, ledger, wallet
from qualification import founding_genesis_readback


SCHEMA = 'sovereign.genesis-ownership-and-funding-review.v1'
COMMITMENT = re.compile('[0-9a-f]{96}:[0-9a-f]{96}')
OWNERSHIP_BASES = {'direct', 'custody-for-established-beneficiaries', 'discretionary-reserve'}


def require_commitment(value, label):
    if type(value) is not str or not COMMITMENT.fullmatch(value):
        raise ValueError(f'{label} needs a commitment to retained evidence')


def verify(genesis, proposal, review, expected_review, topology, record, expected_ownership_review,
           *, test_genesis=None):
    """Verify exact account bindings and declared funding coverage without using private keys."""
    _, native = founding_genesis_readback.review_candidate(
        genesis, proposal, review, expected_review, topology, test_genesis=test_genesis,
    )
    ledger._object(record, {'schema', 'genesis_review', 'allocations', 'financial_assessment',
                            'financial_disposition', 'funding'},
                   'private Genesis ownership review')
    require_commitment(expected_ownership_review, 'independently retained ownership review')
    commitment = codec.digest(SCHEMA, record)
    if (record['schema'] != SCHEMA or record['genesis_review'] != native['review']
            or not compare_digest(commitment, expected_ownership_review)):
        raise ValueError('ownership review differs from the independently retained review or native candidate')

    accounts = review['allocation_accounts']
    allocations = ledger._object(record['allocations'], accounts.keys(), 'ownership review allocations')
    for role, account in accounts.items():
        entry = ledger._object(allocations[role], {'account', 'basis', 'ownership', 'custody', 'control'},
                               'ownership review allocation')
        if entry['account'] != account:
            raise ValueError(f'ownership review account differs for {role}')
        if type(entry['basis']) is not str or entry['basis'] not in OWNERSHIP_BASES:
            raise ValueError(f'unsupported ownership basis for {role}')
        for field in ('ownership', 'custody', 'control'):
            require_commitment(entry[field], field)

    require_commitment(record['financial_assessment'], 'financial assessment')
    if type(record['funding']) is not list:
        raise ValueError('funding must list independently reviewed obligations')
    disposition = 'covered-material-liabilities' if record['funding'] else 'no-material-liability'
    if record['financial_disposition'] != disposition:
        raise ValueError('funding schedule differs from the reviewed financial disposition')
    positions = set()
    for line in record['funding']:
        entry = ledger._object(line, {'payer', 'currency', 'due_minor', 'authorized_minor', 'available_minor',
                                      'evidence'}, 'reviewed funding position')
        require_commitment(entry['payer'], 'liable party')
        require_commitment(entry['evidence'], 'funding position')
        currency = entry['currency']
        if type(currency) is not str or not re.fullmatch('[A-Z]{3}', currency) or currency == 'SOV':
            raise ValueError('funding positions require an external currency code')
        position = entry['payer'], currency
        if position in positions:
            raise ValueError('combine obligations and secured liquidity for the same party and currency')
        positions.add(position)
        due, authorized, available = (ledger._integer(entry[field], label=field) for field in
                                       ('due_minor', 'authorized_minor', 'available_minor'))
        if due > min(authorized, available):
            raise ValueError('declared material liabilities exceed authorized funding or available liquidity')

    return {'schema': 'sovereign.genesis-ownership-review-receipt.v1', 'ownership_review': commitment,
            'allocation_bindings_checked': len(accounts), 'funding_positions_checked': len(positions),
            'legal_ownership_verified': False, 'activation_checked': False}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('candidate_directory', type=Path, help='protected Genesis candidate directory')
    parser.add_argument('record', type=Path, help='protected independent ownership and funding review')
    parser.add_argument('--expected-review', required=True, help='independently retained native review commitment')
    parser.add_argument('--expected-ownership-review', required=True, help='independently retained private review commitment')
    args = parser.parse_args(argv)
    root = args.candidate_directory
    try:
        review = wallet.read_json(root / 'genesis-review.json')
        test_genesis = wallet.read_json(root / 'test-genesis.json') if 'test_chain_id' in review else None
        candidate = wallet.read_json(root / 'candidate.json')
        result = verify(candidate['genesis'], wallet.read_json(root / 'proposal.json'), review,
                        args.expected_review, root / 'topology.json', wallet.read_json(args.record),
                        args.expected_ownership_review, test_genesis=test_genesis)
    except (OSError, TypeError, ValueError, KeyError, AttributeError, OverflowError):
        parser.exit(2, 'Genesis ownership and funding review did not verify. Inspect protected inputs locally.\n')
    print(codec.canonical(result).decode())


if __name__ == '__main__':
    main()
