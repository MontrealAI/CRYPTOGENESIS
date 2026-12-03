"""Verify the frozen lifetime-review inventory and rebuild its source census offline."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = 'abdaf14e20653b5c0851b255694d9a6163e724fd'
HISTORIC = '269004a16f0e64817557adf7693503d78c243107'
SPONSOR = '3cd4377bb0c65587df09ceed83e7c65a2759f845'
REGISTER = 'docs/evidence/stellar-lifetime-inventory.json'
STELLAR = 'evidence/stellar-hosted/269004a16f0e/'
SPONSOR_RECEIPT = 'docs/evidence/sponsor-bound-capacity-local.json'


def digest(data):
    return sha256(data).hexdigest()


def require(result, message):
    if not result:
        raise ValueError(message)


def git(*args, where=ROOT):
    return subprocess.check_output(['git', '-C', str(where), *args])


def source_bytes(path):
    return git('show', SOURCE + ':' + path)


def check_sponsor(receipt):
    require(receipt['source'] == SPONSOR, 'unexpected sponsor campaign source')
    expected = {'page_full': (16, 1, 34_816), 'byte_full': (17, 2, 34_816),
                'cohort_funded': (257, 17, 526_336), 'all_resolved': (257, 17, 526_336)}
    marks = receipt['marks']
    for name, values in expected.items():
        mark = marks[name]
        got = mark['records'], mark['reservation']['pages'], mark['reservation']['reserved_bytes']
        require(got == values, 'reservation boundary differs at ' + name)
        require(mark['reserved_job_bytes'] == 2048 * mark['records'], 'unreserved record')
    final = marks['all_resolved']
    require(final['occupied_job_pages'] == 17 and final['outstanding'] == 0
            and final['live_receipt_rows'] == 32 and final['head']['height'] == 523, 'retained state')
    principal = receipt['principal']
    require(principal['funded'] == principal['paid'] + principal['refunded'] == 1090
            and principal['native_fees'] == 1560, 'principal and fee reconciliation')
    for name in ('page_full', 'cohort_full', 'retained_page', 'retained_bytes', 'byte_full'):
        require('reservation' in receipt['controls'][name]['reason'], 'missing refusal at ' + name)
    require(receipt['checked_proof_index']['rows'] == 257
            and set(receipt['checked_proof_index']['refused']) == {'wrong-root', 'wrong-job'},
            'missing index controls')
    return {'funded_jobs': 257, 'height': 523, 'paid_units': principal['paid'],
            'refunded_units': principal['refunded'], 'retained_rows': final['records'],
            'reserved_bytes': final['reservation']['reserved_bytes']}


def check_census(report, path):
    for name, expected in report['census_sha256'].items():
        require(digest((path / name).read_bytes()) == expected, 'census differs: ' + name)
    coverage = json.loads((path / 'source-coverage.json').read_bytes())
    with (path / 'source-limits.csv').open(encoding='utf-8', newline='') as stream:
        rows = list(csv.DictReader(stream))
    methods = Counter(f['method'] for f in coverage['files'].values())
    classifications = Counter(r['classification'] for r in rows)
    require(coverage['source'] == SOURCE and methods == report['current']['methods']
            and classifications == Counter(report['current']['observations']), 'census counts')
    require(len(coverage['files']) == report['current']['tracked']
            and len(rows) == report['current']['candidate_observations'], 'census size')
    require(all(row['source'] in coverage['files'] for row in rows), 'uncovered census source')
    return {'paths':len(coverage['files']), 'candidates':len(rows),
            'needs_interpretation':classifications['unresolved; human review']}


def rebuild(path, source=SOURCE):
    path.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as work:
        checkout = Path(work) / 'source'
        subprocess.run(['git', 'clone', '--shared', '--quiet', '--no-checkout', str(ROOT),
                        str(checkout)], check=True)
        git('checkout', '--quiet', '--detach', source, where=checkout)
        with (path / 'source-limits.csv').open('wb') as stream:
            subprocess.run([sys.executable, '-m', 'qualification.stellar_limits', '--revision',
                            source, '--coverage', str(path / 'source-coverage.json')],
                           check=True, cwd=checkout, stdout=stream)


def verify(census=None):
    report = json.loads((ROOT / REGISTER).read_bytes())
    require(report['audited_source'] == SOURCE, 'wrong audited revision')
    require(len(report['dimensions']) == 15 and len(report['capacity_subjects']) == 14,
            'incomplete mandate categories')
    mechanisms = report['mechanisms']
    require(len({r['id'] for r in mechanisms}) == len(mechanisms), 'duplicate review row')
    for key, index in [('dimensions','dimensions'), ('subjects','capacity_subjects')]:
        require(set().union(*(set(r[key]) for r in mechanisms)) == set(report[index]), 'coverage: ' + key)
    pins = report['pinned_files']
    for path, identity in pins.items():
        require(digest(source_bytes(path)) == identity['sha256']
                and git('rev-parse', SOURCE + ':' + path).decode().strip() == identity['git_blob'],
                'source pin mismatch: ' + path)
    for row in mechanisms:
        require(set(row['source_and_receipts']) <= pins.keys(), 'unpinned review reference')
    old = json.loads(source_bytes('evidence/stellar-scale/source-coverage.json'))
    require(old['source'] == report['historic']['source']
            and len(old['files']) == report['historic']['tracked']
            and old['observations'] == report['historic']['observations'], 'historical census')
    sources = json.loads(source_bytes('evidence/stellar-scale/qualified-sources.json'))
    source_bundle = source_bytes('evidence/stellar-scale/qualified-sources.bundle')
    require(digest(source_bundle) == sources['sha256'] and len(source_bundle) == sources['bytes'],
            'historical source bundle')
    with tempfile.TemporaryDirectory() as work:
        bundle = Path(work) / 'sources.bundle'
        bundle.write_bytes(source_bundle)
        subprocess.run(['git', '-C', str(ROOT), 'bundle', 'verify', str(bundle)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        heads = {ref:commit for commit,ref in
                 (line.split() for line in git('bundle','list-heads',str(bundle)).decode().splitlines())}
        require(heads == sources['public_qualification_refs'], 'source bundle refs')
    ledger = json.loads(source_bytes(STELLAR + 'stellar-register.json'))
    require(ledger['source'] == HISTORIC and len(ledger['receipts_sha256']) == 7, 'historic hosted scope')
    for case, expected in ledger['receipts_sha256'].items():
        require(digest(source_bytes(STELLAR+'receipts/'+case+'.json')) == expected,
                'hosted receipt mismatch: ' + case)
    sponsor = check_sponsor(json.loads(source_bytes(SPONSOR_RECEIPT)))
    result = {'schema':'sovereign.stellar-lifetime-verification.v1', 'audited_source': SOURCE,
              'inventory_sha256': digest((ROOT/REGISTER).read_bytes()), 'reviewed_mechanisms': len(mechanisms),
              'pinned_files': len(pins), 'historic_receipts': 7, 'historic_source_refs': len(heads),
              'sponsor_campaign': sponsor,
              'scope':'Read-only integrity and consistency checks. No production or independent commissioning.'}
    if census is not None:
        result['verified_census'] = check_census(report, census)
    return result


def check_release_comparison(directory):
    comparison = json.loads((ROOT / 'docs/evidence/stellar-lifetime-release-comparison.json').read_bytes())
    canonical = comparison['canonical']
    successor = comparison['engineering_successor']
    release_source = '04df8a947cb398bf7f7e5063e96fb0fa8d15e014'
    require(canonical['source'] == release_source and successor['source'] == SOURCE, 'source comparison')
    records = []
    checked_files = []
    for label, payload in [('published-rc6', canonical), ('engineering-successor', successor)]:
        path = directory / label
        rebuild(path, payload['source'])
        for name, expected in payload['sha256'].items():
            require(digest((path / name).read_bytes()) == expected, 'comparison census differs: ' + label)
        coverage = json.loads((path / 'source-coverage.json').read_bytes())
        checked_files.append(coverage['files'])
        with (path / 'source-limits.csv').open(newline='', encoding='utf-8') as stream:
            records.append(Counter(tuple(row[field] for field in ('source','observation','symbol_or_pointer',
                    'classification','expression')) for row in csv.DictReader(stream)))
    old, new = records
    counts = comparison['candidate_difference']
    require((sum((old & new).values()), sum((old-new).values()), sum((new-old).values()))
            == (counts['common_with_multiplicity'], counts['only_canonical'], counts['only_engineering_successor']),
            'candidate set comparison')
    prior, contemporary = checked_files
    expected_paths = comparison['path_difference']
    require(sorted(set(contemporary)-set(prior)) == expected_paths['added'] and
            sorted(set(prior)-set(contemporary)) == expected_paths['removed'] and
            sorted(p for p in prior.keys() & contemporary.keys() if prior[p]['git_object'] !=
                   contemporary[p]['git_object']) == expected_paths['changed_git_objects'], 'path comparison')
    return {'canonical':canonical, 'successor':successor, 'verified_candidate_difference':counts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--census-directory', type=Path, help='authenticate already generated detailed census')
    group.add_argument('--rebuild-census', type=Path, help='recreate detailed census in this directory and verify')
    group.add_argument('--compare-release', type=Path, help='rebuild the published RC.6 and successor censuses offline')
    args = parser.parse_args()
    directory = args.census_directory
    if args.rebuild_census:
        directory = args.rebuild_census.resolve()
        rebuild(directory)
    result = verify(directory)
    if args.compare_release:
        result['reproduced_release_comparison'] = check_release_comparison(args.compare_release.resolve())
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
