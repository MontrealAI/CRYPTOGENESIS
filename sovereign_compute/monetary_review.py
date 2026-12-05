"""Inspect and separately endorse a valueless native proof-of-contribution reward offline."""

from argparse import ArgumentParser
import json
from pathlib import Path

from cryptogenesis import ledger, omega_reserve as reserve, wallet
from cryptogenesis.certified_time import preview_at_head
from cryptogenesis.codec import digest

from . import proof_bundle


FRAGMENT = 'sovereign.contribution-endorsement.v1'


def inspect_claim(chain, job, receipt):
    """Build a review from certified native state and a freshly replayed producer receipt."""
    config = chain.genesis.get(reserve.FIELD, {})
    if config.get('profile') != reserve.PROFILE or 'financial_authority' in chain.genesis:
        raise ValueError('review requires the valueless finite reserve')
    state = chain.state
    book = state[reserve.FIELD]['commissions']
    order = book.get(job)
    if order is None or 'reward_height' in order or not order['commission_height'] <= chain.height < order['deadline']:
        raise ValueError('no active, unpaid commission for the next block')
    if order.get('work_id') is not None and receipt.get('work_id') != order['work_id']:
        raise ValueError('producer and registered semantic subject differ')
    if order['criteria'] != receipt['criteria_sha256']:
        raise ValueError('cold replay criteria differ from the native commission')
    claim = {'job': job, 'criteria': order['criteria'], 'artifact': receipt['outcome_sha256'],
             'evidence': receipt['evidence_sha256']}
    for name in ('artifact', 'evidence'):
        reserve._sha256(claim[name])
        if any(previous.get(name) == claim[name] for previous in book.values()):
            raise ValueError(f'prior settlement already used this {name}')
    body = chain.transaction(reserve.REWARD, order['payee'], claim, valid_for=1)
    if body['payload'].get('parent') != chain.tip:
        raise ValueError('this native implementation cannot bind endorsements to the reviewed parent')
    parties = [config['account'], order['payee'], order['beneficiary'], *order['commissioners']]
    successors = state[reserve.FIELD].get('governor_successors', {})
    domains = {**config['affiliations'], **successors}
    reserve._separate(config, parties, successors)
    eligible = [who for who in config['reviewers'] if domains[who] not in {domains[party] for party in parties}]
    if len(eligible) < config['threshold']:
        raise ValueError('insufficient eligible reviewers after declared conflicts')
    record = {'schema': 'sovereign.native-contribution-review.v1', 'chain_id': chain.chain_id,
              'height': chain.height, 'parent': chain.tip, 'root': chain.state_commitment(),
              'reserve': config['account'], 'commission': {'job': job, **order}, 'body': body,
              'denomination': chain.genesis['native_asset'], 'reviewer_threshold': config['threshold'],
              'enrolled_reviewers': config['reviewers'], 'eligible_reviewers': eligible,
              'declared_control_domains': {name: domains[name] for name in sorted(set(parties + config['reviewers']))},
              'scope': 'valueless', 'producer_evidence': 'cold replay required for every offline CLI operation'}
    return {**record, 'review_id': digest('sovereign-native-contribution-review-v1', record)}


def _resolve(chain, view, approved):
    claim = view['body']['payload']
    rebuilt = inspect_claim(chain, claim['job'], {'work_id': view['commission'].get('work_id'), 'criteria_sha256': claim['criteria'],
                            'outcome_sha256': claim['artifact'], 'evidence_sha256': claim['evidence']})
    if view != rebuilt or approved != rebuilt['review_id']:
        raise ValueError('review and explicit approval must match the exact certified head and work order')


def _message(view, identity):
    order, body = view['commission'], view['body']
    if identity == order['payee']:
        return 'claimant', ledger.tx_message(body)
    if identity == order['beneficiary']:
        role = 'beneficiary'
    elif identity in view['eligible_reviewers']:
        role = 'reviewer'
    else:
        raise ValueError('signer has no eligible role in this commission')
    return role, reserve.acceptance_message(body, role, identity)


def sign_fragment(chain, view, approved, identity, keys):
    _resolve(chain, view, approved)
    role, message = _message(view, identity)
    state = chain.state
    policy = state['accounts'][identity]['policy']
    signatures = wallet.sign_message(chain.crypto, keys, message, retired=state['retired_families'], policy=policy)
    if not signatures:
        raise ValueError('this wallet has no active key in the enrolled signing policy')
    return {'schema': FRAGMENT, 'review_id': approved, 'identity': identity, 'role': role, 'signatures': signatures}


def assemble(chain, view, fragments, *, archive_index=None):
    """Accept per-holder or per-family fragments and simulate the complete native transaction."""
    _resolve(chain, view, view['review_id'])
    signatures = {}
    state = chain.state
    maximum = (2 + len(view['eligible_reviewers'])) * max(len(entry['policy']['keys'])
              for entry in state['accounts'].values())
    if not 1 <= len(fragments) <= maximum:
        raise ValueError('fragment count outside the enrolled signature budget')
    for fragment in fragments:
        ledger._object(fragment, {'schema', 'review_id', 'identity', 'role', 'signatures'}, 'endorsement fragment')
        name = ledger._identifier(fragment['identity'], 'endorsement signer')
        role, message = _message(view, name)
        if (fragment['schema'] != FRAGMENT or fragment['review_id'] != view['review_id'] or fragment['role'] != role):
            raise ValueError('fragment belongs to another review or role')
        offered = ledger._object(fragment['signatures'], label='endorsement signatures')
        target = signatures.setdefault(name, {})
        if not offered or set(offered) & set(target):
            raise ValueError('empty or duplicate signature fragment')
        policy = state['accounts'][name]['policy']
        for algorithm, value in offered.items():
            if algorithm not in policy['keys'] or chain._family(algorithm) in state['retired_families']:
                raise ValueError('fragment uses an inactive or unenrolled key')
        # Check every component using the native suite bounds and signature verifier before combining families.
        chain._authorize({**policy, 'threshold': 1}, offered, message, state['retired_families'])
        target.update(offered)
    payee, beneficiary = view['commission']['payee'], view['commission']['beneficiary']
    if payee not in signatures or beneficiary not in signatures:
        raise ValueError('missing claimant or beneficiary signatures')
    packet = ledger.envelope(view['body'], signatures.pop(payee), proof={
        'beneficiary': signatures.pop(beneficiary), 'reviewers': signatures})
    if 'commission_archive' in chain.genesis:
        if archive_index is None or archive_index.root != state[reserve.FIELD]['archive']['root']:
            raise ValueError('archived reward assembly requires a current public archive index')
        order = state[reserve.FIELD]['commissions'][view['body']['payload']['job']]
        packet['proof']['archive_paths'] = archive_index.reward_proof(view['body'], order, signatures, chain.height + 1)
    preview_at_head(chain, [packet])
    return packet


def main(argv=None):
    from cryptogenesis import commission_archive
    from qualification import productive_frontier
    parser=ArgumentParser(description=__doc__)
    for flag in ('history','pins','packet','harness'):
        parser.add_argument('--'+flag,type=Path,required=True)
    parser.add_argument('--job',required=True)
    parser.add_argument('--stage',choices=['meter','peak'],required=True)
    commands=parser.add_subparsers(dest='action',required=True)
    commands.add_parser('inspect')
    sign=commands.add_parser('sign');sign.add_argument('--identity',required=True);sign.add_argument('--wallet',type=Path,required=True)
    sign.add_argument('--approve-review',required=True);sign.add_argument('--output',type=Path,required=True)
    combine=commands.add_parser('assemble');combine.add_argument('fragments',nargs='+',type=Path);combine.add_argument('--output',type=Path,required=True)
    combine.add_argument('--archive-index',type=Path,help='durable commission index at the certified archive root')
    args=parser.parse_args(argv)
    history=proof_bundle.verified_history(args.history,wallet.read_json(args.pins));chain=history.ledger
    receipt=productive_frontier.verify(args.packet,args.harness,last=args.stage)[args.stage]
    view=inspect_claim(chain,args.job,receipt)
    if view['commission'].get('work_id')!=receipt['work_id']:
        raise ValueError('producer and commission work identities differ')
    if args.action=='inspect':
        print(json.dumps({'review':view,'measurement':wallet.read_json(args.packet/(args.stage+'-result.json'))},indent=2))
        return
    if args.action=='sign':
        keys=wallet.load_wallet(args.wallet,chain.crypto)
        result=sign_fragment(chain,view,args.approve_review,args.identity,keys)
    elif args.archive_index:
        from cryptogenesis.commission_index import open_index
        with open_index(args.archive_index) as index, index.staged():
            result=assemble(chain,view,[wallet.read_json(f) for f in args.fragments],archive_index=index)
    else:
        index=commission_archive.Index()
        for height in range(1,chain.height+1):
            block=history.blocks[height-1]
            for packet in block['body']['transactions']:
                index.record(packet,height)
        result=assemble(chain,view,[wallet.read_json(f) for f in args.fragments],archive_index=index)
    if args.output.exists() or args.output.is_symlink():
        raise FileExistsError(args.output)
    wallet.write_json(args.output,result)


if __name__=='__main__':
    main()
