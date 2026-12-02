"""Exercise journal renewal with signed, synthetic verification reviews on a public valueless genesis."""

from argparse import ArgumentParser
from pathlib import Path
from subprocess import check_output
from time import perf_counter_ns
from cryptogenesis import evolution_archive as archive, evolution_constitution as constitution
from cryptogenesis import evolution_receipt as receipts, evolution_registry as registry, ledger, wallet
from cryptogenesis.codec import canonical, digest
from qualification.evolution_campaign import source_descriptor
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute.batch_campaign import material


def run(directory):
    directory.mkdir()
    (directory/'seals').mkdir()
    backend, validators, keys, genesis = material()
    root = Path(__file__).resolve().parents[1]
    revision = check_output(['git','-C',str(root),'rev-parse','HEAD'], text=True).strip()
    reviews = {slot: wallet.new_keys(backend,ledger.PQ_ONLY_ALGORITHMS) for slot in registry.BASE}
    active = {slot: source_descriptor(implementation, None, revision) for slot,implementation in registry.BASE.items()}
    genesis[registry.FIELD] = {'history': archive.PROFILE, 'constitution': constitution.pin(), 'active': active,
                               'reviewers': {slot: ledger.make_policy(pair.values()) for slot,pair in reviews.items()}}
    fixture = SealingFixture(StandardNativeLedger(genesis,backend), validators, keys)
    wallet.write_json(directory/'genesis.json',genesis)
    observations = []
    for height in range(1,66):
        chain = fixture.ledger
        prior = registry.active(chain.state, 'verification')
        successor = {**prior, 'evidence': digest('public-synthetic-renewal-v1',[revision,height])}
        plan = {'component': 'verification', 'previous': digest('evolution-capability-v1',prior),
                'successor': successor, 'constitution': constitution.pin(), 'parent': chain.tip,
                'state_root': chain.state_commitment(), 'height': height}
        body = chain.transaction(registry.KIND,'governance',plan,valid_for=1)
        governors = sorted(chain.state['governors'])[:chain.quorum]
        started = perf_counter_ns()
        approvals = {g: wallet.sign_message(backend,keys[g],ledger.tx_message(body)) for g in governors}
        review = wallet.sign_message(backend,reviews['verification'],ledger.proof_message(body))
        fixture.include(ledger.envelope(body,approvals=approvals,proof=review))
        wallet.write_json(directory/'seals'/f'{height:08d}.json',fixture.seals.pop())
        observations.append(perf_counter_ns()-started)
    chain = fixture.ledger
    pins = {'chain_id': chain.chain_id, 'height': chain.height, 'tip': chain.tip,'root': chain.state_commitment()}
    wallet.write_json(directory/'pins.json',pins)
    observations.sort()
    started = perf_counter_ns()
    packet, anchors = receipts.export(directory,pins,4)
    replay_ns = perf_counter_ns()-started
    wallet.write_json(directory/'segment.json',packet)
    wallet.write_json(directory/'anchors.json',anchors)
    started = perf_counter_ns()
    verified = receipts.verify(packet, **anchors)
    proof_ns = perf_counter_ns()-started
    end = chain.state[registry.FIELD]
    if verified != end['archive'] or len(end['transitions']) != 1 or verified['count'] != 64:
        raise ValueError('evolution segment did not match the native compacted registry')
    return {'schema': 'sovereign.stellar-evolution-campaign.v1', 'pins': pins, 'synthetic_review_renewals': 65,
            'archive_count': verified['count'], 'hot_rows': 1, 'segment_bytes': len(canonical(packet)),
            'certification_median_ns': observations[len(observations)//2], 'cold_replay_ns': replay_ns,
            'portable_segment_verify_ns': proof_ns, 'public_archive_bytes': sum(p.stat().st_size for p in (directory/'seals').iterdir()),
            'opening_supply_conserved': sum(a['balance'] for a in genesis['accounts'].values()) == chain._supply,
            'external_receipts': 0, 'implemented_technology_replacements_in_this_study': 0}


def main():
    args = ArgumentParser(description=__doc__)
    args.add_argument('directory',type=Path)
    print(canonical(run(args.parse_args().directory)).decode())


if __name__ == '__main__':
    main()
