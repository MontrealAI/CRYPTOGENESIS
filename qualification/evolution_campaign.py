"""Generate and cold-replay one valueless native history across three reviewed capability changes."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from subprocess import check_output
from tempfile import TemporaryDirectory

from cryptogenesis import evolution_archive, evolution_constitution, evolution_registry as registry
from cryptogenesis import evolution_transitions as transitions, finality_construction as finality, ledger, peer_wire, wallet
from cryptogenesis.codec import digest
from cryptogenesis.delayed_settlement import pins
from qualification import direct_round, versioned_seals
from qualification.native_history import seal_reader
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from qualification.live_admission import submit
from qualification.live_admission_campaign import LiveNetwork
from sovereign_compute import batch_campaign as jobs, native

SOURCE = Path(__file__).resolve().parents[1]
REVIEW = 'tests/test_public_protocol_continuity.py'
EDGES = (('cryptography', finality.PREHASHED, finality.SPECIFICATION),
         ('consensus', transitions.CONSENSUS_V2, transitions.specification('consensus')),
         ('storage', transitions.STORAGE_V2, transitions.specification('storage')))


def source_descriptor(implementation, spec, revision):
    def file_hash(filename):
        data = check_output(['git', '-C', str(SOURCE), 'show', f'{revision}:{filename}'])
        if sha256(data).digest() != sha256((SOURCE / filename).read_bytes()).digest():
            raise ValueError(f'working file differs from selected source: {filename}')
        return digest('public-evolution-file-v1', {'path': filename, 'sha256': sha256(data).hexdigest()})
    adapter = {finality.PREHASHED:'cryptogenesis/finality_construction.py',
               transitions.CONSENSUS_V2:'qualification/direct_round.py',transitions.STORAGE_V2:'qualification/versioned_seals.py',
               peer_wire.FRAMED:'cryptogenesis/peer_wire.py'}.get(implementation,'cryptogenesis/evolution_registry.py')
    recipe = digest('public-capability-review-inputs',{'implementation':file_hash(adapter),'tests':file_hash(REVIEW)})
    return registry.descriptor(implementation, revision, file_hash('pyproject.toml'),
                               spec or file_hash('cryptogenesis/evolution_registry.py'), recipe)


def generate(output, framed=False):
    output.mkdir(parents=True, exist_ok=False)
    seals = output / 'seals'
    seals.mkdir()
    revision = check_output(['git', '-C', str(SOURCE), 'rev-parse', 'HEAD'], text=True).strip()
    backend, validators, keys, base = jobs.material()
    components = {**registry.BASE, 'cryptography': finality.ORIGINAL}
    if framed:
        components['networking'] = peer_wire.HTTP
    reviewers = {name: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS) for name in components}
    cfg = {'constitution': evolution_constitution.pin(), 'history': evolution_archive.PROFILE,
           'active': {name: source_descriptor(value, None, revision) for name, value in components.items()},
           'reviewers': {name: ledger.make_policy(pair.values()) for name, pair in reviewers.items()}}
    genesis = {**base, registry.FIELD: cfg, 'native_compute': {'profile': native.PROFILE, 'base_fee': 3, 'fuel_price': 1}}
    wallet.write_json(output / 'genesis.json', genesis)
    initial = StandardNativeLedger(genesis, backend)
    with TemporaryDirectory() as private, LiveNetwork(Path(private)/'peers', initial,
            {seat:keys[seat] for seat in validators},tls=True,governed=True) as net:
        net.start(validators)
        checkpoints = run(net, output, validators, keys, genesis, cfg, reviewers, revision)
        observations = {'schema':'public.evolution.peer-run.v1','transport':'mutual TLS on loopback',
                        'validators':list(validators),'checkpoints':checkpoints}
        wallet.write_json(output/'peer-observations.json', observations)
        head = pins(net.ledger)
    wallet.write_json(output / 'pins.json', head)
    return verify(output, head, revision)


def run(net, output, validators, keys, genesis, cfg, reviewers, revision):
    backend = net.ledger.crypto
    seals = output/'seals'
    checkpoints = []
    def include(envelope):
        parent = net.ledger
        height = parent.height + 1
        offered = submit(net.root / validators[(height-1) % len(validators)], envelope, standard=True)
        if not offered['accepted']:
            raise ValueError('live admission refused signed intent: ' + str(offered.get('reason')))
        seal = net.collect(height,validators)
        if seal['native_block']['body']['transactions'] != [envelope]:
            raise ValueError('certified block differs from the submitted work or transition')
        statuses = {seat:net.status(seat,height) for seat in validators}
        if any(s['tip'] != net.ledger.tip or s['height'] != height or s['store_height'] != height for s in statuses.values()):
            raise ValueError('validator stores differ at the certified height')
        checkpoints.append({'height':height,'tip':net.ledger.tip,'peer_sources':{seat:s['sources'][str(height)] for seat,s in statuses.items()}})
        if transitions.uses(parent._state, 'storage', transitions.STORAGE_V2):
            versioned_seals.write(seals, height, {'source': 'local-quorum', 'seal': seal})
        else:
            wallet.write_json(seals / f'{height:08d}.json', seal)

    def work(phase):
        actor, data = jobs.commands(phase, 0, genesis)
        body = net.ledger.transaction('compute', actor, {'action': phase, 'input': data})
        include(ledger.envelope(body, wallet.sign_message(backend, keys[actor], ledger.tx_message(body))))

    work('job_commission')
    wallet.write_json(output / 'prior-pins.json', pins(net.ledger))
    edges = EDGES + ((('networking', peer_wire.FRAMED, peer_wire.SPEC),) if 'networking' in cfg['active'] else ())
    for component, name, spec in edges:
        chain = net.ledger
        plan = {'component': component, 'previous': digest('evolution-capability-v1', registry.active(chain.state, component)),
                'successor': source_descriptor(name, spec, revision), 'constitution': cfg['constitution'],
                'parent': chain.tip, 'state_root': chain.state_commitment(), 'height': chain.height + 1}
        body = chain.transaction(registry.KIND, 'governance', plan, valid_for=1)
        approvals = {seat: wallet.sign_message(backend, keys[seat], ledger.tx_message(body))
                     for seat in sorted(chain.state['governors'])[:chain.quorum]}
        review = wallet.sign_message(backend, reviewers[component], ledger.proof_message(body))
        include(ledger.envelope(body, approvals=approvals, proof=review))
        if component == 'networking':
            net.client.enable_framed()
            for seat in validators:
                height = net.ledger.height
                selected = peer_wire.pin(net.ledger.state)
                retained = net._wait(lambda: net.client.fetch_framed(
                    net.transport.endpoints[seat], f'/certified/{height}', selected),
                    f'framed certificate for height {height} from {seat}')
                peer_head = verify_certified(chain, retained)
                if pins(peer_head) != pins(net.ledger):
                    raise ValueError('enrolled peer returned a different certified native head over framed TLS')
    for phase in jobs.PHASES[1:]:
        work(phase)
    return checkpoints


def verify(output, head, source=None):
    genesis = wallet.read_json(output / 'genesis.json')
    if 'financial_authority' in genesis or genesis[registry.FIELD]['constitution'] != evolution_constitution.pin():
        raise ValueError('expected enrolled valueless evolution constitution')
    edges = EDGES + ((('networking', peer_wire.FRAMED, peer_wire.SPEC),) if 'networking' in genesis[registry.FIELD]['active'] else ())
    if set(head) != {'chain_id','height','tip','root'} or head['height'] != 5 + len(edges):
        raise ValueError('require complete independently selected campaign pins')
    chain = StandardNativeLedger(genesis, StandardCrypto())
    if chain.chain_id != head['chain_id']:
        raise ValueError('genesis differs from selected chain')
    initial = sum(a['balance'] for a in genesis['accounts'].values())
    fetch = seal_reader(output / 'seals')
    compressed = versioned_seals.heights(output / 'seals')
    held = []
    expected_source = None
    for height in range(1, head['height'] + 1):
        seal = fetch(height)
        expected_compressed = transitions.uses(chain._state, 'storage', transitions.STORAGE_V2)
        if (height in compressed) != expected_compressed:
            raise ValueError('native seal storage format differs from certified predecessor')
        if (seal.get('format') == direct_round.FORMAT) != transitions.uses(chain._state, 'consensus', transitions.CONSENSUS_V2):
            raise ValueError('round format differs from certified predecessor')
        previous_root, previous_tip = chain.state_commitment(), chain.tip
        chain = verify_certified(chain, seal)
        state = chain.state
        job = state['compute']['jobs']['verification-0']
        if sum(a['balance'] for a in state['accounts'].values()) + job['escrow'] != initial:
            raise ValueError('opening supply differs from liquid accounts and outstanding Job')
        if 2 <= height <= 1 + len(edges):
            component, successor, spec = edges[height-2]
            record = state[registry.FIELD]['transitions'][-1]
            desc = record['successor']
            if (record['component'], desc['implementation'], desc['specification'], record['parent'], record['state_root']) != (
                    component, successor, spec, previous_tip, previous_root):
                raise ValueError('certified component sequence differs from selected campaign')
            expected_source = expected_source or desc['source']
            if source is not None and desc != source_descriptor(successor, spec, source):
                raise ValueError('successor descriptor differs from independently selected implementation source')
            if desc['source'] != expected_source or job['escrow'] != jobs.REWARD:
                raise ValueError('source revision or outstanding native escrow changed')
            held.append({'height': height, 'component': component, 'escrow': job['escrow']})
    if pins(chain) != head or job['status'] != 'settled' or job['escrow'] != 0 or len(state[registry.FIELD]['transitions']) != len(edges):
        raise ValueError('certified head or settled native Job differs')
    return {'schema':'public.evolution.campaign.v1','source':expected_source,'pins':head,'opening_supply':initial,
            'constitution':evolution_constitution.pin(),'boundaries':held,'compressed_heights':compressed,
            'terminal_job':job['status'],'financial_authority':False,'verification_scope':'native signatures, state conservation and one canonical lineage'}


def main():
    cli = ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest='action', required=True)
    write = sub.add_parser('generate')
    write.add_argument('output', type=Path)
    write.add_argument('--framed-network',action='store_true',help='add a fourth, framed mTLS peer-read transition')
    read = sub.add_parser('verify')
    read.add_argument('output', type=Path)
    read.add_argument('--pins', type=Path, required=True)
    read.add_argument('--source',help='verify descriptors and checked-out implementation files against this exact public commit')
    args = cli.parse_args()
    result = generate(args.output,args.framed_network) if args.action == 'generate' else verify(args.output, wallet.read_json(args.pins), args.source)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
