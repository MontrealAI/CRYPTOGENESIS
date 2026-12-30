"""Offline source and register admission for a private, unsigned TEST installation."""
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
import re
from zipfile import ZipFile

ARCHIVE = '45ea0d04b54b3d5b508b0ac07260f0b73d0cc93fd9afdf2530a89aad5738810d'
EDITION = 'ec014c285cc6d027032bebac26a2057db791bb56eba25cd7014383c3a7e3b843'
PARENT = 'd4c65b9830e28da01efc4df6939e21f6c85ed09fe4bc60202f571c255f51e6d5'
MANIFEST = 'R3.18-source-commitments.json'


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(b):
    return sha256(b).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def checked(path, expected):
    data = path.read_bytes()
    need(digest(data) == expected, 'wrong bytes for ' + path.name)
    return data


def records(content):
    return list(csv.DictReader(StringIO(content.decode('utf-8-sig'))))


def check_vectors(rows):
    """Check arithmetic on supplied examples, never capacity, evidence or a real vote."""
    need(len({r['variant'] for r in rows}) == len(rows), 'duplicate example')
    for row in rows:
        seats, minimum, losses, alternates, away, requested, returned, yes = (
            int(row[k]) for k in ('full', 'stricter', 'permanent', 'alternates', 'excluded',
                                  'requested', 'return_after', 'fresh_yes'))
        threshold = max(2 * seats // 3 + 1, minimum)
        structural = seats - losses + alternates
        deficit = max(0, threshold - structural)
        need(0 < seats and 0 <= minimum <= seats and 0 <= alternates <= losses <= seats
             and 0 <= returned <= away <= structural, 'invalid restoration population')
        fill = deficit if row['disposition'] == 'repaired' else 0
        need(0 <= requested <= seats and
             (row['disposition'] != 'repaired' or requested == fill > 0), 'wrong number restored')
        available = structural + fill - away + returned
        need(0 <= yes <= available, 'impossible affirmative count')
        vote = ('capacity_short' if available < threshold else
                'votes_short' if yes < threshold else 'votes_met')
        need([int(row[k]) for k in ('threshold', 'structural_before', 'shortfall', 'filled',
                                    'available_now')] == [threshold, structural, deficit, fill, available]
             and row['vote_test'] == vote, 'restoration example arithmetic')


def audit_review(path):
    # Validate the exact outer bytes before opening any archive. Never import
    # private code or write paths controlled by the input archive.
    with ZipFile(BytesIO(checked(path, ARCHIVE))) as z:
        hashes = {n: checksum for checksum, n in
                  (line.split('  ', 1) for line in z.read('SHA256SUMS.txt').decode().splitlines())}
        need(len(z.namelist()) == 105 and len(hashes) == 104
             and set(hashes) | {'SHA256SUMS.txt'} == set(z.namelist()), 'review inventory')
        need(all(digest(z.read(name)) == pin for name, pin in hashes.items()), 'review payload')
        identity = json.loads(z.read('R3.18-review-identity.json'))
        need(identity['artifact_sha256'] == {k: v for k, v in hashes.items()
                                              if k != 'R3.18-review-identity.json'}, 'artifact inventory')
        need(identity['source_manifest_sha256'] == hashes['source/' + MANIFEST] == EDITION
             and identity['predecessor_zip_sha256'] == hashes['R3.17-original-review.zip'] == PARENT
             and identity['operative_authority'] is identity['qualification_evidence'] is None,
             'edition, predecessor or asserted authority')
        src = {n.removeprefix('source/'): z.read(n) for n in hashes if n.startswith('source/')}
        schedules = records(z.read('operations/R3.18-assurance-schedules.csv'))
        routes = records(z.read('operations/R3.18-case-routes.csv'))
        other = records(z.read('operations/R3.18-evidence-starts.csv'))
        workflows = records(z.read('operations/R3.18-GENESIS-CONTROL-workflows.csv'))
        trials = records(z.read('operations/R3.18-Q26-trial-map.csv'))
        vectors = records(z.read('operations/R3.18-restoration-vectors.csv'))
        need(len(vectors) == 29, 'missing restoration examples')
        check_vectors(vectors)
        with ZipFile(BytesIO(z.read('R3.17-original-review.zip'))) as prior:
            for path, data in src.items():
                if path.startswith('historical-R3.17-'):
                    need(data == prior.read('source/'+path.removeprefix('historical-')), 'parent record')
            parent_clauses = records(prior.read('source/R3.17-consolidated-clause-register.csv'))
            previous = prior.read('source/R3.17-unified-acceptance-register.csv')
    info = json.loads(src[MANIFEST])
    need(info['edition'] == identity['edition'] == '8.8.8-R3.18' and
         info['predecessor_zip_sha256'] == PARENT and
         info['status'] == identity['status'] == 'UNSIGNED REVIEW / HOLD', 'review continuity')
    pins = info['exact_source_sha256']
    need(len(pins) == 4 and pins == identity['source_sha256']
         and all(digest(src[n]) == pin for n, pin in pins.items()), 'instrument digest')
    authorities = records(src['R3.18-consolidated-clause-register.csv'])
    bodies = {}
    for name in sorted(pins)[:2]:
        for key, title, body in re.findall(r'^### (D?\d+\.\d+)  (.*?)\n(.*?)(?=^#|\Z)',
                                           src[name].decode(), re.M | re.S):
            need(key not in bodies, 'duplicate clause')
            bodies[key] = (name, title, digest(body.strip().encode()))
    need(len(bodies) == len(authorities) == 210 and set(bodies) == {a['clause'] for a in authorities}
         and all(bodies[a['clause']] == (a['source'], a['title'], a['canonical_body_sha256'])
                 for a in authorities), 'clause digest')
    sections = re.findall(r'^## (A\d+) [^\n]*\n(.*?)(?=^## |\Z)',
                          src['03-Adoption-and-Assurance-R3.18.md'].decode(), re.M | re.S)
    need([k for k, _ in sections] == [a['schedule'] for a in schedules]
         == ['A' + str(n) for n in range(1, 35)], 'schedule order')
    case_data = src['R3.18-unified-acceptance-register.csv']
    cases = records(case_data)
    ids = [c['case_id'] for c in cases]
    need(len(set(ids)) == len(cases) == 163 and previous == case_data,
         'case continuity')
    need(all(x['disposition'] == 'HOLD' for x in authorities + cases + schedules), 'not an approval')
    index = records(src['R3.18-case-index.csv'])
    need([r['case_id'] for r in index] == ids, 'case order')
    links = [(r['case_id'], r['clause']) for r in records(src['R3.18-clause-case-links.csv'])]
    slinks = [(r['case_id'], r['schedule']) for r in records(src['R3.18-schedule-case-links.csv'])]
    need(len(links) == len(set(links)) == 2994 and set(links) ==
         {(r['case_id'], k) for r in index for k in r['clause_links'].split(';') if k} ==
         {(k, r['clause']) for r in authorities for k in r['case_links'].split(';') if k},
         'asymmetric clause register')
    need(len(slinks) == len(set(slinks)) == 464
         and set(slinks) == {(r['case_id'], k) for r in index for k in r['schedule_links'].split(';') if k}
         and {(c, s) for c, s in slinks if s.startswith('A')}
         == {(k, r['schedule']) for r in schedules for k in r['related_cases'].split(';') if k},
         'asymmetric schedule register')
    parent = {r['clause']: r['canonical_body_sha256'] for r in parent_clauses}
    changed = sorted(k for k in bodies if parent.get(k) != bodies[k][2])
    need(set(parent) == set(bodies) and changed == ['8.1', '9.11', '9.17'], 'clause lineage')
    need(ids[-1:] == ['R317-01'] and [r['case_id'] for r in trials] == ids[-1:]
         and cases[-1]['schedule'] == 'Q26' and ('R317-01','Q26') in slinks
         and trials[0]['existing_trials'].split(';') == ['T01','T04','T07','T09','T20']
         and all(r['status'] == 'HOLD' for r in trials), 'inherited case route')
    need([r['case_id'] for r in routes] == ids and all(r['source_status'] == 'HOLD' for r in routes)
         and [r['workflow'] for r in workflows] == ['W%02d' % i for i in range(1, 20)]
         and all(r['task_en'] and r['task_fr'] for r in workflows), 'review routes')
    # A proposed starting point for independent evidence carries no observation.
    by_id = {r['case_id']: r for r in cases}
    gap = {r['case_id'] for r in routes if not r['stated_tasks'] and not r['suggested_only']}
    need(len(other) == len(gap) == 81 and {r['case_id'] for r in other} == gap and
         all(r['source_status'] == 'HOLD' and r['actual_minimum_demonstration'] ==
             by_id[r['case_id']]['minimum_demonstration'] and
             all(r[k] == by_id[r['case_id']][k] for k in ('subject','references')) for r in other),
         'unknown or altered evidence paths')
    # Bind each reviewed body without embedding its confidential wording.
    registration = dict(
        archive=ARCHIVE, edition=EDITION, predecessor=PARENT, decision='HOLD', operative=False,
        sources=pins, members=len(hashes)+1, clauses=len(bodies), schedules=len(sections), cases=len(ids),
        inherited=len(records(previous)), evidence_starts=len(other), changed=changed,
        workflows=len(workflows), routes=len(routes), links=len(links), schedule_links=len(slinks),
        restoration_vectors=len(vectors),
        clause_bodies={k: v[2] for k, v in bodies.items()},
        schedule_bodies={k: digest(b.strip().encode()) for k, b in sections},
        case_definitions={c['case_id']: digest(encode([c[k] for k in ('schedule', 'subject', 'references',
                                                                      'minimum_demonstration')])) for c in cases},
        registers={n: v for n, v in hashes.items()
                   if n.startswith(('source/R3.18-', 'operations/R3.18-')) and n.endswith('.csv')})
    private = {n: src[n] for n in (MANIFEST, *pins)}
    return registration, private
