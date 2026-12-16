# Private TEST fixture-only continuity, never a public app asset.
def restore_fixtures(doc, roster, expected):
    if fixtures:
        raise ValueError('Fixture is already active')
    current, _, _ = replay(doc, False, recover=True)
    if (current.height != expected['height'] or current.tip != expected['tip'] or
            current.chain_id != expected['chain']):
        raise ValueError('Incorrect fixture checkpoint')
    names = ['sponsor','alice','bob','recipient']
    restored = {name: Party(name) for name in names}
    council=StagedCouncil(roster,{n:policy(p.keys) for n,p in restored.items()})
    if (council.genesis != doc['genesis'] or council.wp != doc['policy'] or
            history.policy_digest(council.wp) != doc['pin']):
        raise ValueError('Original TEST fixture identity unavailable')
    # Bind the certified state, never the fresh constructor's empty ledger.
    for p in restored.values():
        if current.state['accounts'][p.name]['policy'] != policy(p.keys):
            raise ValueError('Wrong account key')
        p.current=current
        p.last=current.tip
    council.current=current
    fixtures.update(restored,gov=council)
    return dict(tip=current.tip, height=current.height)
