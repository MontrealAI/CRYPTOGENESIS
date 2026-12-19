"""No keys, ledger or votes. Test pre-marker refusal and exact retry dispatch."""
from types import SimpleNamespace


def check_intake():
    def invalid(_):
        raise ValueError('inadmissible request')

    chain = SimpleNamespace(height=1, requires_certified_time=False, committee_test=False,
                            prepare_block=invalid)
    pending = []
    calls = []
    node = SimpleNamespace(db=None, ledger=chain, queue=SimpleNamespace(pending=lambda: pending))
    operator = SimpleNamespace(node=node, chain=chain, admit=calls.append)
    sample = {'body': {'kind': 'transfer'}, 'approvals': {}, 'signatures': {}, 'proof': {}}
    for args in [[], [None], [{}], [sample], [sample, sample]]:
        assert admit_once(operator, args)['accepted'] is False
        assert not calls and not Path('active.json').exists()
    node.db = object()
    pending.append(sample)
    assert admit_once(operator, [{'body': {}}])['accepted'] is False
    assert not calls
    admit_once(operator, [dict(reversed(list(sample.items())))])
    assert calls == [sample]
    pending.clear()
    assert admit_once(operator, [sample])['accepted'] is False
    pending.extend([sample, sample])
    try:
        admit_once(operator, [sample])
    except ValueError as exc:
        assert str(exc) == 'unexpected pending count'
    else:
        raise AssertionError('ambiguous pending state')
    assert len(calls) == 1 and not Path('active.json').exists()
    return True


if not __debug__ or not check_intake():
    raise RuntimeError('intake checks unavailable')
