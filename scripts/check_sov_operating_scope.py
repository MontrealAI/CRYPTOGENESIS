"""Validate the operating scope and flag changed evidence for contextual review."""

from argparse import ArgumentParser
from datetime import date
from fnmatch import fnmatchcase
import json
from pathlib import Path
import re
import subprocess


ROOT = Path(__file__).resolve().parents[1]
SCOPES = {'founding-pending', 'published-software', 'public-information',
          'test-only', 'separate-review', 'third-party'}
DETAILS = {'function', 'control', 'custody_and_fees', 'review_questions', 'admission_boundary'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty_text(value):
    return isinstance(value, str) and bool(value.strip())


def patterns(values):
    return (isinstance(values, list) and bool(values)
            and all(nonempty_text(value) and not Path(value).is_absolute()
                    and '..' not in Path(value).parts for value in values))


def validate(root, record, state):
    require(record['schema'] == 'sovereign.operating-scope.v1', 'unsupported SOV operating scope schema')
    date.fromisoformat(record['assessment_as_of'])
    require(record['reference_software'] == state['founding_software']['source'],
            'SOV operating scope must be reviewed for the referenced founding software')
    require(record['independent_legal_opinion'] == 'pending',
            'this inventory requires a separately authenticated legal determination to report anything beyond pending')
    jurisdictions = record['jurisdictions']
    require({'CA-QC', 'CA', 'US', 'EU'} <= set(jurisdictions) and all(map(nonempty_text, jurisdictions.values())),
            'missing jurisdictional scope')
    require(patterns(record['public_claims_watch']), 'missing public communication review paths')
    capabilities = record['capabilities']
    require(isinstance(capabilities, list) and capabilities, 'missing capabilities')
    seen = set()
    for row in capabilities:
        require(set(row) == DETAILS | {'id', 'scope', 'evidence', 'watch'}, 'invalid capability fields')
        key = row['id']
        require(isinstance(key, str) and re.fullmatch('[a-z0-9-]+', key) and key not in seen,
                'invalid or duplicate capability ID')
        seen.add(key)
        require(row['scope'] in SCOPES and all(nonempty_text(row[field]) for field in DETAILS),
                f'unsupported scope or missing assessment for {key}')
        require(patterns(row['watch']) and patterns(row['evidence'])
                and all((root / path).is_file() for path in row['evidence']), f'missing evidence for {key}')


def affected(record, paths):
    def hits(watch):
        return [path for path in paths if any(fnmatchcase(path, pattern) for pattern in watch)]

    capabilities = {row['id']: hits(row['evidence'] + row['watch']) for row in record['capabilities']}
    return {'capabilities': {key: found for key, found in capabilities.items() if found},
            'public_claims': hits(record['public_claims_watch'])}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--base', help='Optional reviewed Git base to compare with the checked-out source')
    options = parser.parse_args()
    record = json.loads((ROOT / 'docs/sov-operating-scope.json').read_text(encoding='utf-8'))
    state = json.loads((ROOT / 'docs/public-state.json').read_text(encoding='utf-8'))
    validate(ROOT, record, state)
    result = {'checked_capabilities': len(record['capabilities']),
              'independent_legal_opinion': record['independent_legal_opinion']}
    if options.base:
        require(re.fullmatch('[0-9a-f]{40}', options.base), 'base must be a full Git commit ID')
        diff = subprocess.check_output(['git', 'diff', '--name-only', '--no-renames', '-z', options.base, 'HEAD', '--'],
                                       cwd=ROOT)
        result['review_paths'] = affected(record, [name for name in diff.decode().split('\0') if name])
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
