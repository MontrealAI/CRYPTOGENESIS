"""Scope-limited TEST review, candidate construction and case-specific reuse.

This is a reproducible local policy check, never an authority or signature.
The caller supplies expected evidence from recomputation, not from a request.
"""

from pathlib import Path

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.research_storage import retain, retained, sha256
from qualification import frontier_dispatch as dispatch
from sovereign_compute import omega_assets

from . import solver

HERE = Path(__file__).resolve().parent
REGISTRATION = '69228310d3cacac960aa6334fa64df532ca473c7'
FREEZE = '9cc873516b6a9ac55675aa6bf2827fab14700ef1'
SEEDS = tuple(int(FREEZE[i:i + 8], 16) for i in (0, 8))
PROTOCOL = '807674d923a1253b4e1e971348b21ffebe7b9a5e505a0c4e4d4e0ee398a6ea20'
PINS = {
    HERE / 'solver.py': '0965b2d38ecbcf20f8264bce32e3d8135c8afed5fd17fc1d07fd5f5bdc5d2af3',
    HERE / 'alternatives.py': 'f4944c7d02158ddce2d813305d6e59d15c6079a5a37e65fca86f251caec5b309',
    HERE / 'oracle.py': '3506c9181fe9d1a44dcf954fb17a127718789c09180947c33e6369bee59a5bc4',
    Path(dispatch.__file__): '8adfc8d69cbefe6b9ce57b0f1bd646d5855ab538ccca1ded8f51ef6de0b635e4',
    Path(dispatch.parent.__file__): 'f31fbd2a53b9e29abc886536fbce98f3a53ec27f6e89b9f97f3ef7a72a908211',
}
TERMS = {'scope': 'offline TEST analysis', 'operator': 'local experiment', 'budget_cad': 0,
         'claim': 'No title, licence, payment, live control or right of reinvestment.'}
GATES = {'productivity.baseline': 'LOCAL_ONLY', 'productivity.outcome': 'HOLD',
         'productivity.cost': 'HOLD', 'productivity.rights': 'HOLD', 'productivity.replication': 'HOLD',
         'external_authority': False, 'native_registration': False, 'economic_capture': False}


def discovery():
    policy = loads(dispatch.parent._read_pin(HERE / 'protocol.json', PROTOCOL))
    for path, expected in PINS.items():
        dispatch.parent._read_pin(path, expected)
    ordered = sorted(policy['portfolio'], key=lambda x: (not x['eligible'], -sum(x['scores']), x['id']))
    if not ordered[0]['eligible'] or ordered[0]['id'] != 'priority-and-maintenance':
        raise ValueError('scope changed')
    return {'protocol': PROTOCOL, 'preregistration': REGISTRATION, 'freeze': FREEZE,
            'reference': policy['reference'], 'opportunity': policy['opportunity'],
            'ranking': [[x['id'], sum(x['scores']), x['eligible']] for x in ordered],
            'index': dispatch.INDEX_SHA256, 'pins': {p.name: h for p, h in PINS.items()}}


def candidate(kind, evidence, parent):
    """An unsigned description in the existing format. No fictitious native IDs."""
    if kind not in ('priority', 'maintenance') or (kind == 'priority') != (parent is None):
        raise ValueError('invalid generation')
    document = {
        'schema': omega_assets.SCHEMA, 'type': 'flexible-compute-planner', 'version': 'test-1',
        'implementation': omega_assets.artifact_commitment(Path(solver.__file__)),
        'rights': digest('frontier-local-test-scope-v1', TERMS),
        'capabilities': [kind],
        'extensions': {'frontier.test-evidence': evidence, 'frontier.local-parent': parent,
                       'frontier.protocol': PROTOCOL, 'frontier.source': FREEZE},
    }
    return {'description': document, 'commitment': omega_assets.metadata_commitment(document)}


def exact(actual, expected):
    if canonical(actual) != canonical(expected):
        raise ValueError('evidence or scope mismatch')


def review(root, kind, receipt, evidence, parent=None, parent_output=None):
    """Require the precise candidate and freshly recomputed evidence before use."""
    exact(evidence['study'], discovery())
    if kind == 'maintenance':
        if parent is None or evidence['priority_receipt'] != parent:
            raise ValueError('missing priority record')
        prior = retained(root, parent)
        expected = {'study': evidence['study'], 'seed': evidence['seed'], 'cases': [
            {key: row[key] for key in ('request', 'priority', 'count_first')} for row in evidence['cases']]}
        reviewed = review(root, 'priority', prior['candidate'], expected)
        if parent_output is None:
            raise ValueError('missing independently calculated parent plans')
        exact(retained(root, prior['output']), parent_output)
        exact(prior, reviewed | {'output': sha256(canonical(parent_output))})
    data = sha256(canonical(evidence))
    exact(retained(root, data), evidence)
    exact(retained(root, receipt), candidate(kind, data, parent))
    return {'candidate': receipt, 'evidence': data, 'kind': kind, 'terms': TERMS, 'gates': GATES,
            'permitted_action': 'local-' + kind + '-analysis', 'parent': parent}


def exercise(root, kind, evidence, action, parent=None, parent_output=None):
    """Exercise only a local, preinstalled calculation and preserve its receipt."""
    proposal = candidate(kind, retain(root, evidence), parent)
    record = review(root, kind, retain(root, proposal), evidence, parent, parent_output)
    usage = action()
    record['output'] = retain(root, usage)
    receipt = retain(root, record)
    exact(retained(root, receipt), record)
    exact(retained(root, record['output']), usage)
    return receipt
