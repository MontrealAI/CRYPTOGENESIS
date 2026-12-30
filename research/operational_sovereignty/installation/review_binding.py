"""Offline source and register admission for a private, unsigned TEST installation."""
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
import re
from zipfile import ZipFile

ARCHIVE = '2315bb44f517e9a8d07172f4738a3d4740eefde0e802b9a4fb468bb55eca181c'
EDITION = 'f49ddec3c31f5888aa684e6d428b4b68b2ba4113b505551c4667f09a46905b96'
PARENT = '0bbb73b61c8a05f0e342b58daa742d379df50bc862f1a67ce6cf589958410d0b'
MANIFEST = 'R3.16-source-commitments.json'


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


def audit_review(path):
    # Validate the exact outer bytes before opening any archive. Never import
    # private code or write paths controlled by the input archive.
    with ZipFile(BytesIO(checked(path, ARCHIVE))) as z:
        hashes = {n: checksum for checksum, n in
                  (line.split('  ', 1) for line in z.read('SHA256SUMS.txt').decode().splitlines())}
        need(len(z.namelist()) == 81 and len(hashes) == 80
             and set(hashes) | {'SHA256SUMS.txt'} == set(z.namelist()), 'review inventory')
        need(all(digest(z.read(name)) == pin for name, pin in hashes.items()), 'review payload')
        identity = json.loads(z.read('R3.16-review-identity.json'))
        need(identity['source_manifest_sha256'] == hashes['source/' + MANIFEST] == EDITION
             and identity['predecessor_zip_sha256'] == hashes['R3.15-original-review.zip'] == PARENT
             and identity['operative_authority'] is identity['qualification_evidence'] is None,
             'edition, predecessor or asserted authority')
        src = {n.removeprefix('source/'): z.read(n) for n in hashes if n.startswith('source/')}
        schedules = records(z.read('operations/R3.16-assurance-schedules.csv'))
        routes = records(z.read('operations/R3.16-case-routes.csv'))
        workflows = records(z.read('operations/R3.16-GENESIS-CONTROL-workflows.csv'))
        trials = records(z.read('operations/R3.16-Q25-trial-map.csv'))
        with ZipFile(BytesIO(z.read('R3.15-original-review.zip'))) as prior:
            parent_clauses = records(prior.read('source/R3.15-consolidated-clause-register.csv'))
            previous = prior.read('source/R3.15-unified-acceptance-register.csv')
    info = json.loads(src[MANIFEST])
    pins = info['exact_source_sha256']
    need(len(pins) == 4 and pins == identity['source_sha256']
         and all(digest(src[n]) == pin for n, pin in pins.items()), 'instrument digest')
    authorities = records(src['R3.16-consolidated-clause-register.csv'])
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
                          src['03-Adoption-and-Assurance-R3.16.md'].decode(), re.M | re.S)
    need([k for k, _ in sections] == [a['schedule'] for a in schedules]
         == ['A' + str(n) for n in range(1, 35)], 'schedule order')
    case_data = src['R3.16-unified-acceptance-register.csv']
    cases = records(case_data)
    ids = [c['case_id'] for c in cases]
    need(len(set(ids)) == len(cases) == 162 and len(records(previous)) == 160
         and previous.splitlines(keepends=True) == case_data.splitlines(keepends=True)[:161],
         'case continuity')
    need(all(x['disposition'] == 'HOLD' for x in authorities + cases + schedules), 'not an approval')
    index = records(src['R3.16-case-index.csv'])
    need([r['case_id'] for r in index] == ids, 'case order')
    links = [(r['case_id'], r['clause']) for r in records(src['R3.16-clause-case-links.csv'])]
    slinks = [(r['case_id'], r['schedule']) for r in records(src['R3.16-schedule-case-links.csv'])]
    need(len(links) == len(set(links)) == 2962 and set(links) ==
         {(r['case_id'], k) for r in index for k in r['clause_links'].split(';') if k} ==
         {(k, r['clause']) for r in authorities for k in r['case_links'].split(';') if k},
         'asymmetric clause register')
    need(len(slinks) == len(set(slinks)) == 452
         and set(slinks) == {(r['case_id'], k) for r in index for k in r['schedule_links'].split(';') if k}
         and {(c, s) for c, s in slinks if s.startswith('A')}
         == {(k, r['schedule']) for r in schedules for k in r['related_cases'].split(';') if k},
         'asymmetric schedule register')
    parent = {r['clause']: r['canonical_body_sha256'] for r in parent_clauses}
    changed = sorted(k for k in bodies if parent.get(k) != bodies[k][2])
    need(set(parent) == set(bodies) and changed == ['12.3','9.15'], 'clause lineage')
    need(ids[-2:] == ['R316-01', 'R316-02'] and [r['case_id'] for r in trials] == ids[-2:]
         and all(r['status'] == 'HOLD' for r in trials), 'new cases')
    need([r['case_id'] for r in routes] == ids and all(r['source_status'] == 'HOLD' for r in routes)
         and [r['workflow'] for r in workflows] == ['W%02d' % i for i in range(1, 20)]
         and all(r['task_en'] and r['task_fr'] for r in workflows), 'review routes')
    # Bind each reviewed body without embedding its confidential wording.
    registration = dict(
        archive=ARCHIVE, edition=EDITION, predecessor=PARENT, decision='HOLD', operative=False,
        sources=pins, members=len(hashes)+1, clauses=len(bodies), schedules=len(sections), cases=len(ids),
        inherited=160, changed=changed, workflows=len(workflows), routes=len(routes), links=len(links), schedule_links=len(slinks),
        clause_bodies={k: v[2] for k, v in bodies.items()},
        schedule_bodies={k: digest(b.strip().encode()) for k, b in sections},
        case_definitions={c['case_id']: digest(encode([c[k] for k in ('schedule', 'subject', 'references',
                                                                      'minimum_demonstration')])) for c in cases},
        registers={n: v for n, v in hashes.items()
                   if n.startswith(('source/R3.16-', 'operations/R3.16-')) and n.endswith('.csv')})
    private = {n: src[n] for n in (MANIFEST, *pins)}
    return registration, private
