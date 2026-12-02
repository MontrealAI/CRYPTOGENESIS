"""Connect retained Jobs evidence to a replayed application record with no money authority."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

from cryptogenesis.codec import digest
from cryptogenesis.extensions import registry_pin
from cryptogenesis.wallet import read_json, write_json
from qualification.verification_lab.jobs import replay as replay_job

from .demonstrate import load_native, replay
from .frontier import accept_opportunity


def connect(campaign, retained_docket, pins, baseline_review):
    observed = replay_job(retained_docket, **pins)
    if observed['authority'] != 'none' or observed['cap_base_units'] != '0':
        raise ValueError('the retained docket must retain its original zero-value scope')
    exact = read_json(campaign / 'report.json')
    detached = replay(campaign, exact['native_chain_id'], exact['native_tip'], exact['app_root'])
    original = read_json(baseline_review)
    if original['contribution_acceptance'] != 'pending-external-review' or original['real_base_units'] != '0':
        raise ValueError('this replay expects the preserved pending Contribution 0001 record')
    native = load_native(campaign, exact['native_chain_id'], exact['native_tip'])
    registry = read_json(campaign / 'frontier-registry.json')
    brief = accept_opportunity(native, registry, registry_pin(registry),
                               read_json(campaign / 'frontier-docket.json'),
                               campaign / 'frontier-brief.json', at_unix=120)
    if brief != read_json(campaign / 'frontier-import.json') or exact['frontier'] is None:
        raise ValueError('the reference campaign requires a public FRONTIER brief with evidence scope')
    upstream_hash = sha256((campaign / 'frontier-upstream.json').read_bytes()).hexdigest()
    if upstream_hash != exact['frontier']['upstream_sha256'] or upstream_hash != read_json(campaign / 'frontier-brief.json')['artifact']:
        raise ValueError('public FRONTIER bytes differ from the locally signed handoff')
    nodes = [
        {'kind': 'frontier-opportunity', 'commitment': exact['frontier']['upstream_sha256']},
        {'kind': 'published-acceptance-requirements', 'commitment': brief['commitment']},
        {'kind': 'replayed-signed-job', 'commitment': observed['job_sha256']},
        {'kind': 'verified-artifact', 'commitment': observed['packet_sha256']},
        {'kind': 'replayed-application-state', 'commitment': detached['app_root']},
        {'kind': 'retained-contribution-status', 'commitment': sha256(baseline_review.read_bytes()).hexdigest()},
    ]
    for node in nodes:
        node['id'] = digest('sovereign-capability-reference-v1', node)
    edges = [{'from': nodes[a]['id'], 'to': nodes[b]['id'], 'relation': relation}
             for a, b, relation in ((0, 1, 'motivates'), (2, 3, 'verifies'), (3, 5, 'supports-local-record'),
                                     (1, 4, 'requires-replay'))]
    graph = {'schema': 'sovereign.frontier.capability-links.v1', 'nodes': nodes, 'edges': edges,
             'native_tip': detached['native_tip'], 'technical_verification': 'verified-local',
             'beneficiary_acceptance': original['contribution_acceptance'], 'settlement': 'held',
             'real_base_units': '0', 'authority': 'evidence-only'}
    return {**graph, 'graph_id': digest('sovereign-frontier-capability-links-v1', graph)}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('campaign', type=Path)
    parser.add_argument('retained_docket', type=Path)
    parser.add_argument('pins', type=Path)
    parser.add_argument('baseline_review', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    pins = read_json(args.pins)
    if set(pins) != {'anchor_sha', 'policy_sha', 'job_sha'}:
        parser.error('provide the recorded trust digest document')
    write_json(args.output, connect(args.campaign, args.retained_docket, pins, args.baseline_review))


if __name__ == '__main__':
    main()
