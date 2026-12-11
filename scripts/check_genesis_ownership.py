"""Reconcile a separately pinned private ownership review to the exact native Genesis candidate."""

from argparse import ArgumentParser
from datetime import date
from hmac import compare_digest
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cryptogenesis import codec, ledger, wallet
from qualification import founding_genesis_readback


SCHEMA = 'sovereign.genesis-ownership-and-funding-review.v1'
SHARED_FUNDING_SCHEMA = 'sovereign.genesis-ownership-and-funding-review.v2'
COMMITMENT = re.compile('[0-9a-f]{96}:[0-9a-f]{96}')
OWNERSHIP_BASES = {'direct', 'custody-for-established-beneficiaries', 'discretionary-reserve'}
POSITION_FIELDS = {'payer', 'currency', 'due_minor', 'authorized_minor', 'evidence'}


def require_commitment(value, label):
    if type(value) is not str or not COMMITMENT.fullmatch(value):
        raise ValueError(f'{label} needs a commitment to retained evidence')


def external_currency(value):
    if type(value) is not str or not re.fullmatch('[A-Z]{3}', value) or value == 'SOV':
        raise ValueError('funding requires an external currency code')
    return value


def review_date(value, label):
    if type(value) is not str or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value):
        raise ValueError(f'{label} must use YYYY-MM-DD')
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError(f'{label} must be a valid calendar date') from None


def position_terms(entry):
    require_commitment(entry['payer'], 'liable party')
    require_commitment(entry['evidence'], 'funding position')
    return (entry['payer'], external_currency(entry['currency']),
            ledger._integer(entry['due_minor'], label='due_minor'),
            ledger._integer(entry['authorized_minor'], label='authorized_minor'))


def check_individual_funding(funding):
    positions = set()
    for line in funding:
        entry = ledger._object(line, POSITION_FIELDS | {'available_minor'}, 'reviewed funding position')
        payer, currency, due, authorized = position_terms(entry)
        position = payer, currency
        if position in positions:
            raise ValueError('combine obligations and secured liquidity for the same party and currency')
        positions.add(position)
        if due > min(authorized, ledger._integer(entry['available_minor'], label='available_minor')):
            raise ValueError('declared material liabilities exceed authorized funding or available liquidity')


def check_shared_funding(funding, sources):
    """Charge each funding source across the whole reviewed schedule."""
    sources = ledger._object(sources, label='reviewed funding sources')
    capacity = {}
    evidence = set()
    for reference, line in sources.items():
        require_commitment(reference, 'funding source')
        source = ledger._object(line, {'currency', 'capacity_minor', 'available_from', 'available_through',
                                       'evidence'}, 'reviewed funding source')
        require_commitment(source['evidence'], 'funding source evidence')
        if source['evidence'] in evidence:
            raise ValueError('funding sources require distinct evidence entries')
        evidence.add(source['evidence'])
        first = review_date(source['available_from'], 'availability start')
        last = review_date(source['available_through'], 'availability end')
        if last < first:
            raise ValueError('funding availability ends before it starts')
        capacity[reference] = (external_currency(source['currency']), first, last,
                               ledger._integer(source['capacity_minor'], 1, label='capacity_minor'))

    positions = set()
    committed = dict.fromkeys(capacity, 0)
    for line in funding:
        entry = ledger._object(line, POSITION_FIELDS | {'due_on', 'draws'}, 'reviewed funding position')
        payer, currency, due, authorized = position_terms(entry)
        deadline = review_date(entry['due_on'], 'liability due date')
        position = payer, currency, deadline
        if position in positions:
            raise ValueError('combine obligations for the same party, currency and due date')
        positions.add(position)
        if not 0 < due <= authorized:
            raise ValueError('declared material liability must be positive and within authorized funding')
        draws = ledger._object(entry['draws'], label='funding draws')
        total = 0
        for reference, raw in draws.items():
            if reference not in capacity:
                raise ValueError('funding draw refers to an unknown source')
            source_currency, first, last, limit = capacity[reference]
            if source_currency != currency:
                raise ValueError('funding source currency differs from the liability currency')
            if not first <= deadline <= last:
                raise ValueError('funding source is unavailable on the liability due date')
            amount = ledger._integer(raw, 1, label='funding draw')
            committed[reference] += amount
            if committed[reference] > limit:
                raise ValueError('combined funding draws exceed the reviewed source capacity')
            total += amount
        if total != due:
            raise ValueError('funding draws must equal the declared liability')


def verify(genesis, proposal, review, expected_review, topology, record, expected_ownership_review,
           *, test_genesis=None, repository_release=None):
    """Verify exact account bindings and declared funding coverage without using private keys."""
    _, native = founding_genesis_readback.review_candidate(
        genesis, proposal, review, expected_review, topology, test_genesis=test_genesis,
        repository_release=repository_release,
    )
    ledger._object(record, label='private Genesis ownership review')
    schema = record.get('schema')
    if schema not in (SCHEMA, SHARED_FUNDING_SCHEMA):
        raise ValueError('unsupported private ownership review schema')
    fields = {'schema', 'genesis_review', 'allocations', 'financial_assessment',
              'financial_disposition', 'funding'}
    if schema == SHARED_FUNDING_SCHEMA:
        fields.add('funding_sources')
    ledger._object(record, fields, 'private Genesis ownership review')
    require_commitment(expected_ownership_review, 'independently retained ownership review')
    commitment = codec.digest(schema, record)
    if record['genesis_review'] != native['review'] or not compare_digest(commitment, expected_ownership_review):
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
    receipt = {'schema': 'sovereign.genesis-ownership-review-receipt.v1', 'ownership_review': commitment,
               'allocation_bindings_checked': len(accounts), 'funding_positions_checked': len(record['funding']),
               'legal_ownership_verified': False, 'activation_checked': False}
    if schema == SCHEMA:
        check_individual_funding(record['funding'])
    else:
        check_shared_funding(record['funding'], record['funding_sources'])
        receipt.update(schema='sovereign.genesis-ownership-review-receipt.v2',
                       funding_sources_checked=len(record['funding_sources']))
    return receipt


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('candidate_directory', type=Path, help='protected Genesis candidate directory')
    parser.add_argument('record', type=Path, help='protected independent ownership and funding review')
    parser.add_argument('--expected-review', required=True, help='independently retained native review commitment')
    parser.add_argument('--expected-ownership-review', required=True, help='independently retained private review commitment')
    parser.add_argument('--repository-release', type=Path, help='independently retained immutable successor release scope')
    args = parser.parse_args(argv)
    root = args.candidate_directory
    try:
        review = wallet.read_json(root / 'genesis-review.json')
        test_genesis = wallet.read_json(root / 'test-genesis.json') if 'test_chain_id' in review else None
        candidate = wallet.read_json(root / 'candidate.json')
        repository_release = wallet.read_json(args.repository_release) if args.repository_release is not None else None
        if args.repository_release is not None and repository_release is None:
            raise ValueError('the independently retained repository release must be an object')
        result = verify(candidate['genesis'], wallet.read_json(root / 'proposal.json'), review,
                        args.expected_review, root / 'topology.json', wallet.read_json(args.record),
                        args.expected_ownership_review, test_genesis=test_genesis, repository_release=repository_release)
    except (OSError, TypeError, ValueError, KeyError, AttributeError, OverflowError):
        parser.exit(2, 'Genesis ownership and funding review did not verify. Inspect protected inputs locally.\n')
    print(codec.canonical(result).decode())


if __name__ == '__main__':
    main()
