"""Export and verify one bounded segment from the native evolutionary commitment chain."""

from argparse import ArgumentParser
from pathlib import Path
from . import evolution_archive as archive, evolution_registry as registry, wallet
from .codec import canonical, digest
from .ledger import LedgerError, _integer, _object

SCHEMA = 'sovereign.evolution-segment.v1'


def anchor_id(chain_id, checkpoint):
    return digest('sovereign-evolution-segment-endpoint-v1', [chain_id, checkpoint])


def verify(packet, *, chain_id, first, last, segment):
    from sovereign_compute.native import commitment
    for value in (chain_id, first, last):
        commitment(value)
    _integer(segment, 1, label='evolution segment number')
    _object(packet, {'schema','chain_id','segment','start','rows'}, 'evolution segment')
    if packet['schema'] != SCHEMA or packet['chain_id'] != chain_id or type(packet['segment']) is not int or packet['segment'] != segment:
        raise LedgerError('evolution receipt differs from selected chain or segment')
    start = _object(packet['start'], {'root','active','count','height'}, 'segment predecessor')
    if anchor_id(chain_id, start) != first or start['count'] != (segment-1)*archive.WINDOW:
        raise LedgerError('evolution receipt differs from selected predecessor')
    rows = packet['rows']
    if type(rows) is not list or len(rows) != archive.WINDOW:
        raise LedgerError('one complete bounded evolution segment is required')
    height = _integer(start['height'], label='segment predecessor height')
    for row in rows:
        _object(row, {'component','previous','successor','constitution','parent','state_root','height'}, 'transition')
        height = _integer(row['height'], height+1, label='transition height')
        registry.validate_descriptor(row['successor'])
    final = archive.fold(start, rows)
    if anchor_id(chain_id, final) != last:
        raise LedgerError('evolution receipt differs from selected successor')
    return final


def export(directory, pins, segment):
    from qualification.native_history import seal_reader
    from qualification.unified_network import StandardCrypto, verify_certified
    from qualification.unified_rules import StandardNativeLedger

    _integer(segment, 1, label='evolution segment number')
    chain = StandardNativeLedger(wallet.read_json(directory/'genesis.json'), StandardCrypto())
    if chain.chain_id != pins['chain_id'] or not archive.enrollment(chain.genesis):
        raise LedgerError('wrong native genesis or unenrolled evolution archive')
    fetch = seal_reader(directory/'seals')
    packet = None
    for height in range(1, _integer(pins['height'], label='certified height')+1):
        previous = chain._state[registry.FIELD]
        chain = verify_certified(chain, fetch(height))
        current = chain._state[registry.FIELD]
        if current['archive']['count'] == previous['archive']['count']:
            continue
        if current['archive']['count'] == segment*archive.WINDOW:
            packet = {'schema': SCHEMA, 'chain_id': chain.chain_id, 'segment': segment,
                      'start': previous['archive'], 'rows': previous['transitions']}
            first = anchor_id(chain.chain_id, previous['archive'])
            last = anchor_id(chain.chain_id, current['archive'])
            verify(packet, chain_id=chain.chain_id, first=first, last=last, segment=segment)
    if chain.tip != pins['tip'] or chain.state_commitment() != pins['root']:
        raise LedgerError('final native head differs from trusted reference')
    if packet is None:
        raise LedgerError('segment is still open or absent from selected history')
    return packet, {'chain_id': chain.chain_id, 'segment': segment, 'first': first, 'last': last}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    choices = parser.add_subparsers(dest='action', required=True)
    create = choices.add_parser('export')
    for field in ('history','pins','packet','anchors'):
        create.add_argument(field, type=Path)
    create.add_argument('segment', type=int)
    check = choices.add_parser('verify')
    for field in ('packet','anchors'):
        check.add_argument(field, type=Path)
    args = parser.parse_args(argv)
    if args.action == 'export':
        packet, anchors = export(args.history, wallet.read_json(args.pins), args.segment)
        wallet.write_json(args.packet, packet)
        wallet.write_json(args.anchors, anchors)
    else:
        final = verify(wallet.read_json(args.packet), **wallet.read_json(args.anchors))
        print(canonical({'count': final['count'], 'height': final['height'], 'root': final['root']}).decode())


if __name__ == '__main__':
    main()
