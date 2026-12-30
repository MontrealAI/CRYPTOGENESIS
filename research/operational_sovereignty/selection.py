"""Read-only inventory for a founding review. This module cannot authorize an act."""
from collections import Counter
import json
from pathlib import Path
import re

def measure_selection(value, authenticated):
    """Authenticated is an external finding. Absence never equals a deliberate choice."""
    if value is None:
        return 'UNRESOLVED'
    if not isinstance(value,list):
        return 'MALFORMED'
    if not value:
        return 'EXPLICIT_EMPTY' if authenticated is True else 'PROPOSED_EMPTY'
    keys={'id','effects','exclusions','procedure','notice','consents'}
    ids=set()
    for c in value:
        if not isinstance(c,dict) or set(c)!=keys:
            return 'MALFORMED'
        if not isinstance(c['id'],str) or not re.fullmatch(r'[A-Za-z0-9._-]+',c['id']) or c['id'] in ids:
            return 'MALFORMED'
        ids.add(c['id'])
        for k in keys-{'id'}:
            if not isinstance(c[k],str) or not c[k].strip() or '*' in c[k]:
                return 'MALFORMED'
    return 'ENUMERATED_FOR_EXAMINATION' if authenticated is True else 'PROPOSED_LIST'


def check_inventory(template, proposed):
    """Report each selection once. Hashes and record references alone do not supply approvals."""
    if proposed.get('edition')!=template['edition']:
        raise ValueError('WRONG_EDITION')
    expected={f'{group}.{term}' for group,items in template.items() if isinstance(items,dict)
              for term in items}
    rows=proposed['entries']
    if set(rows)!=expected:
        raise ValueError('SELECTION_SCOPE')
    counts=Counter()
    for row in rows.values():
        if set(row)!={'treatment','basis','next_evidence','role'}:
            raise ValueError('RECORD_SHAPE')
        if row['treatment'] not in ('PINNED_INPUT','TEST_ONLY','PROPOSED','UNRESOLVED'):
            raise ValueError('UNVERIFIED_AUTHORITY')
        if not all(type(s) is str and s.strip() for s in row.values()):
            raise ValueError('MISSING_CONTEXT')
        counts[row['treatment']]+=1
    return dict(edition=template['edition'],fields=len(expected),counts=dict(counts),
                proposed_exception=measure_selection(proposed.get('suggested_initial_classes'),False),
                effective_selection='UNESTABLISHED',effective_authority=False,decision='HOLD')


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('template',type=Path)
    p.add_argument('inventory',type=Path)
    a=p.parse_args()
    print(json.dumps(check_inventory(json.loads(a.template.read_bytes()),
                                     json.loads(a.inventory.read_bytes())),indent=2))
