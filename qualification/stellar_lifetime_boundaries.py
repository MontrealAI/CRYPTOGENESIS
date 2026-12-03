"""Exercise retained transport and civil-time format boundaries in an exact local checkout."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

SOURCE = 'abdaf14e20653b5c0851b255694d9a6163e724fd'


def fingerprint(text):
    return sha256(text.encode('ascii')).hexdigest()


def run(checkout):
    def git(*args):
        return subprocess.check_output(['git', '-C', str(checkout), *args])
    if git('rev-parse', 'HEAD').decode().strip() != SOURCE:
        raise ValueError('boundary experiment requires the exact audited commit')
    if git('status', '--porcelain', '--untracked-files=no').strip():
        raise ValueError('tracked working sources differ from signed experiment identity')
    sys.path.insert(0, str(checkout))
    from cryptogenesis.ledger import LedgerError
    from cryptogenesis.monetary_constitution import _utc, complete_months
    from qualification.roster_restart import FORMAT, _manifest

    def refused(action, expected):
        try:
            action()
        except (LedgerError, ValueError) as error:
            if expected not in str(error):
                raise ValueError('unexpected validation failure') from error
            return str(error)
        raise ValueError('expected boundary refusal')

    chain = ('a' * 96) + ':' + ('b' * 96)
    block = ('c' * 96) + ':' + ('d' * 96)
    roles = {f'old-{n}':[fingerprint(f'leaf-{n}')] for n in range(32)}
    roles['old-0'] = sorted(fingerprint(f'rotation-{n}') for n in range(32))
    source = {'format':FORMAT, 'chain_id':chain, 'checkpoint':{'height':1, 'block_id':block},
              'topology_sha256':fingerprint('current'), 'previous_topology_sha256':fingerprint('prior'),
              'ca_sha256':fingerprint('ca'), 'retired_leaves':roles}
    if _manifest(source, chain) != source:
        raise ValueError('admissible retrospective inventory differs')
    overflow_roles = deepcopy(source)
    overflow_roles['retired_leaves']['old-32'] = [fingerprint('leaf-32')]
    overflow_pins = deepcopy(source)
    overflow_pins['retired_leaves']['old-0'] = sorted([*roles['old-0'], fingerprint('rotation-32')])
    errors = {'retired_identity_33':refused(lambda:_manifest(overflow_roles, chain), 'retired transport roles'),
              'retired_leaf_33':refused(lambda:_manifest(overflow_pins, chain), 'unique, sorted')}
    end = 253_402_300_799
    if _utc(0).isoformat() != '1970-01-01T00:00:00+00:00' or _utc(end).isoformat() != '9999-12-31T23:59:59+00:00':
        raise ValueError('civil clock endpoints disagree')
    if complete_months(0, end) != 96_359:
        raise ValueError('unexpected full calendar month count')
    errors['second_after_9999'] = refused(lambda:_utc(end + 1), 'UTC second')
    errors['second_before_epoch'] = refused(lambda:_utc(-1), 'UTC second')
    return {'schema':'sovereign.stellar-lifetime-boundary.v1','source':SOURCE,
            'qualified_scope':'Exact source parsers for generated public input. No validator rotation, physical future clock, transport enrollment or financial activation.',
            'admitted':{'retired_identities':32, 'fingerprints_on_one_identity':32,
                        'first_utc':_utc(0).isoformat(), 'last_utc':_utc(end).isoformat(),
                        'complete_months_since_epoch':complete_months(0,end)},
            'refusals':errors}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout', type=Path, help='clean checkout of the frozen source')
    print(json.dumps(run(parser.parse_args().checkout.resolve()), indent=2, sort_keys=True))
