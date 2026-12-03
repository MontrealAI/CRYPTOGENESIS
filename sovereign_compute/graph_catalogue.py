"""Page the certified registry or its capability declarations at an exact native head."""

from pathlib import Path

from cryptogenesis.codec import CodecError, canonical, digest, loads
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object
from cryptogenesis.research_storage import read_bounded
from . import ordinary_job_archive
from . import native, omega_assets, omega_protocol


PAGE_SIZE = 16
CONTRACTS_PER_PAGE = 16
SCHEMA = 'sovereign.omega-discovery-page.v1'


def directory_source(directory):
    directory = Path(directory)

    def read(contract):
        try:
            return loads(read_bounded(directory / f'{contract}.json', omega_assets.METADATA_BYTES + 1))
        except FileNotFoundError as error:
            raise LedgerError(f'missing sealed description for contract {contract}') from error

    return read


def page(ledger, description, *, goal, account, unit='asset', after=None):
    """Inspect up to 16 addresses and emit up to 16 registry or capability bindings.

    Call with a replay-verified ledger. Continuations bind head, principal, goal and row unit.
    The reader must supply the exact owner-sealed description of each encountered asset.
    """
    _identifier(goal, 'capability objective')
    if unit not in ('asset','capability'):
        raise LedgerError('unknown discovery row unit')
    principal = omega_assets._actor(ledger, account)
    compute = ledger.state['compute']
    config = ledger.compute_config()
    omega_assets._chain_profile(ledger.genesis, ledger.chain_id, config)
    ceiling = native.storage_contract_limit(compute)
    pins = {'chain_id':ledger.chain_id, 'height':ledger.height, 'tip':ledger.tip, 'root':ledger.state_commitment()}
    scope = digest('sovereign-omega-discovery-cursor-v1', [pins, account, goal, unit])

    def cursor(contract, offset):
        return {'scope':scope, 'contract':contract, 'offset':offset}

    contract, offset = 1, 0
    if after is not None:
        _object(after, {'scope','contract','offset'}, 'discovery continuation')
        if after['scope'] != scope:
            raise LedgerError('discovery continuation differs from the pinned search')
        contract = _integer(after['contract'], 1, ceiling, 'discovery contract')
        offset = _integer(after['offset'], 0, 31, 'discovery capability offset')
    scanned, entries, metadata = 0, [], {}
    while contract <= ceiling and scanned < CONTRACTS_PER_PAGE and len(entries) < PAGE_SIZE:
        scanned += 1
        record = compute['contracts'].get(str(contract))
        sealed = omega_protocol.descriptor(record['module']) if record else None
        if not sealed:
            if offset:
                raise LedgerError('continuation references a missing capability')
            contract += 1
            continue
        document = description(contract)
        commitment = omega_assets.metadata_commitment(document)
        claim = document.get('qualification')
        job = ordinary_job_archive.lookup(compute, claim['job']) if claim else None
        view = omega_assets.certified_view(ledger.chain_id, ledger.height, config, contract,
                                          document, commitment, record, job, principal)
        metadata[str(contract)] = document
        capabilities = document.get('capabilities', [])
        values = [None] if unit == 'asset' else capabilities
        if offset and offset >= len(values):
            raise LedgerError('continuation references a missing capability')
        while offset < len(values) and len(entries) < PAGE_SIZE:
            name = values[offset]
            entries.append({'contract':contract, 'asset':view['id'], 'capability':name,
                            'matches':goal in capabilities if unit == 'asset' else name == goal,
                            'qualification':view['qualification'], 'owner':view['owner_id'] == principal,
                            'operating_right':view['principal']['can_operate']})
            offset += 1
        if offset == len(values):
            contract += 1
            offset = 0
    packet = {'schema':SCHEMA, 'pins':pins, 'unit':unit, 'goal':goal, 'account':account, 'after':after,
              'entries':entries, 'descriptions':metadata, 'scanned_slots':scanned,
              'next':cursor(contract,offset) if contract <= ceiling else None}
    try:
        canonical({'page':packet, 'goal':goal, 'account':account, 'unit':unit, 'expected_after':after})
    except CodecError:
        # Each individually registered document is valid even when nesting all of them in one
        # review request exceeds its structure budget. Carry their canonical bytes losslessly.
        packet['descriptions'] = {key:canonical(value).decode('ascii') for key,value in metadata.items()}
    return packet


def verify_page(ledger, packet, *, goal, account, unit='asset', expected_after=None):
    """Recreate the expected contiguous page from certified state and exact enclosed descriptions."""
    if type(packet) is not dict or type(packet.get('descriptions')) is not dict or len(packet['descriptions']) > CONTRACTS_PER_PAGE:
        raise LedgerError('invalid discovery page metadata')

    def checked_description(contract):
        try:
            item = packet['descriptions'][str(contract)]
            return loads(item) if type(item) is str else item
        except KeyError as error:
            raise LedgerError(f'page omits certified description {contract}') from error

    expected = page(ledger, checked_description, goal=goal, account=account, unit=unit, after=expected_after)
    if canonical(packet) != canonical(expected):
        raise LedgerError('discovery page differs from complete contiguous certified scope')
    return expected['next']
