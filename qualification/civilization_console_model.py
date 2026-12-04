"""Validate claims against their independently supplied public bytes."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
from pathlib import PurePosixPath

from .civilization_console_catalog import (COMPARISONS, COSTS, DELIVERABLES, GATES, KINDS,
    LEVEL_SCOPE, LEVELS, ORIGINS, REQUIRED_KINDS, SCHEMA, SECTIONS, STANDARD, VERDICTS)


class Invalid(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Invalid(message)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), 'duplicate JSON field')
    return obj


def parse(raw):
    def number(value):
        result = float(value)
        require(math.isfinite(result), 'non-finite JSON number')
        return result
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=unique, parse_float=number, parse_constant=number)
    except (UnicodeError, json.JSONDecodeError, OverflowError, RecursionError) as exc:
        raise Invalid('unreadable JSON') from exc


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identifier(value):
    require(type(value) is str and re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9._-]{0,95}', value) is not None, 'invalid identifier')


def digest(value, size=64):
    require(type(value) is str and re.fullmatch('[0-9a-f]{' + str(size) + '}', value) is not None, 'invalid digest or revision')


def wording(value):
    require(type(value) is str and value.strip() and len(value) <= 16000 and all(ord(c) >= 32 or c == '\n' for c in value), 'invalid text')


def bilingual(value):
    require(type(value) is dict and set(value) == {'en', 'fr'}, 'both languages are required')
    for word in value.values():
        wording(word)


def pathparts(value):
    require(type(value) is str and 0 < len(value) <= 750 and not value.startswith('/'), 'invalid relative file path')
    parts = value.split('/')
    require(all(p not in {'.', '..'} and re.fullmatch('[A-Za-z0-9_()+ ,.@=-][A-Za-z0-9_()+ ,.@=-]*', p) for p in parts), 'unsafe relative file path')
    return parts


def member(spec):
    return f"objects/{spec['sha256']}/{PurePosixPath(spec['path']).name}"


def pointer(value, path):
    require(type(path) is str and path.startswith('/') and len(path) <= 1200, 'expected JSON pointer to an individual field')
    for segment in path[1:].split('/'):
        require(re.search('~(?![01])', segment) is None, 'invalid JSON pointer escape')
        name = segment.replace('~1', '/').replace('~0', '~')
        if type(value) is list:
            require(re.fullmatch(r'0|[1-9][0-9]{0,8}', name) and int(name) < len(value), 'missing indexed evidence')
            value = value[int(name)]
        else:
            require(type(value) is dict and name in value, 'missing named evidence')
            value = value[name]
    return value


def equivalent(a, b):
    return type(a) is type(b) and (json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False))


def check(record, read):
    """read(file_id) returns original bytes for bounded, human-inspectable JSON and CSV sources."""
    keys = {'schema', 'campaign', 'source', 'as_of', 'title', 'summary', 'files', 'observations', 'gates',
            'deliverables', 'verdicts', 'costs', 'comparisons', 'lineage', 'replay'}
    require(type(record) is dict and set(record) == keys and record['schema'] == SCHEMA, 'unexpected console record')
    identifier(record['campaign'])
    source = record['source']
    require(type(source) is dict and set(source) == {'revision', 'scope'} and source['scope'] in LEVEL_SCOPE, 'invalid source scope')
    digest(source['revision'], 40)
    require(type(record['as_of']) is str and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z', record['as_of']), 'expected UTC reporting instant')
    for key in ('title', 'summary'):
        bilingual(record[key])
    files = record['files']
    require(type(files) is dict and 2 <= len(files) <= 30000, 'invalid file register')
    json_cache = {}
    for key, file in files.items():
        identifier(key)
        require(type(file) is dict and set(file) == {'path', 'sha256', 'bytes', 'kind', 'origin', 'title'}, 'unexpected file descriptor')
        pathparts(file['path']); digest(file['sha256']); bilingual(file['title'])
        require(type(file['bytes']) is int and file['bytes'] > 0 and file['kind'] in KINDS and file['origin'] in ORIGINS, 'invalid evidence descriptor')
    for key, expected in STANDARD.items():
        file = files.get(key, {})
        require((file.get('sha256'), file.get('bytes')) == expected and file.get('kind') == 'reference', 'Edition 2 original differs')
    standard = list(csv.DictReader(io.StringIO(read('edition2-register').decode('utf-8-sig'))))
    require(len(standard) == len({row['id'] for row in standard}) == 140 and len({row['domain'] for row in standard}) == 11, 'Edition 2 register differs')

    def binding(ref):
        require(type(ref) is dict and set(ref) in ({'file'}, {'file', 'pointer', 'value'}), 'invalid evidence binding')
        name = ref['file']
        require(type(name) is str and name in files, 'unknown evidence object')
        if 'pointer' in ref:
            if name not in json_cache:
                require(files[name]['bytes'] <= 32 * 1024 * 1024, 'typed JSON exceeds the inspection budget')
                json_cache[name] = parse(read(name))
            require(equivalent(pointer(json_cache[name], ref['pointer']), ref['value']), 'typed claim differs from original JSON')
        return files[name]

    obs = record['observations']
    require(type(obs) is dict and len(obs) <= 4096, 'invalid observation register')
    for key, row in obs.items():
        identifier(key)
        require(type(row) is dict and set(row) == {'section', 'title', 'finding', 'level', 'origin', 'outcome', 'bindings'}, 'unexpected observation')
        require(row['section'] in SECTIONS and row['level'] in LEVELS and row['origin'] in ORIGINS and row['outcome'] in {'observed','adverse','registered','limited'}, 'invalid observation scope')
        bilingual(row['title']); bilingual(row['finding'])
        require(type(row['bindings']) is list and 0 < len(row['bindings']) <= 1024, 'observation lacks source bindings')
        used = [binding(x) for x in row['bindings']]
        if row['level'] == 'C':
            require(row['origin'] == 'external' and any(x['kind'] == 'external-receipt' and x['origin'] == 'external' and 'pointer' in ref for ref,x in zip(row['bindings'], used)), 'Level C requires an external commercial source')
        if row['origin'] == 'external':
            require(any(x['origin'] == 'external' for x in used), 'independent authority lacks an external source')

    def references(ids):
        require(type(ids) is list and all(type(key) is str and key in obs for key in ids) and len(ids) == len(set(ids)), 'unknown or repeated observation')
        return [obs[key] for key in ids]

    for key, catalog in (('gates', GATES), ('deliverables', DELIVERABLES), ('verdicts', VERDICTS), ('comparisons', COMPARISONS)):
        group = record[key]
        require(type(group) is dict and set(group) == set(catalog), 'incomplete '+key)
        for ident, row in group.items():
            require(type(row) is dict and set(row) == {'status','reason','observations'} and row['status'] in {'pass','fail','partial','open'}, 'invalid disposition')
            bilingual(row['reason'])
            findings = references(row['observations'])
            if row['status'] != 'open':
                require(findings, 'disposition requires evidence')
            if row['status'] == 'pass':
                kinds = {files[ref['file']]['kind'] for finding in findings if finding['outcome']=='observed'
                         for ref in finding['bindings'] if 'pointer' in ref and files[ref['file']]['kind'] not in {'journal','reference'}}
                require(kinds and REQUIRED_KINDS.get(ident, set()) <= kinds, 'positive disposition lacks the required typed source classes for '+ident)
                if ident in {'external-receipts','independent-organizations','financial-adoption','financial-commissioning'}:
                    require(any(f['origin']=='external' and any(files[r['file']]['origin']=='external' and files[r['file']]['kind'] in REQUIRED_KINDS[ident] and 'pointer' in r for r in f['bindings']) for f in findings), 'external verdict requires external authority')
    costs = record['costs']
    require(type(costs) is dict and set(costs)==set(COSTS), 'incomplete resource accounting register')
    for row in costs.values():
        require(type(row) is dict and set(row)=={'status','note','values','observations'} and row['status'] in {'measured','modeled','unavailable','inapplicable'}, 'invalid resource classification')
        bilingual(row['note']); references(row['observations'])
        values = row['values']; require(type(values) is list, 'invalid cost values')
        require((row['status'] in {'measured','modeled'}) == bool(values), 'unmeasured costs must be explicit and measured costs must be sourced')
        for value in values:
            require(type(value) is dict and set(value)=={'unit','ref'}, 'invalid cost unit binding')
            bilingual(value['unit']); ref = value['ref']; binding(ref)
            require('pointer' in ref and (type(ref['value']) in (int,float) or type(ref['value']) is str and re.fullmatch(r'-?(0|[1-9][0-9]*)(\.[0-9]+)?', ref['value'])), 'cost lacks a finite, exact numeric source field')
    require(type(record['lineage']) is list and len(record['lineage']) <= 2048, 'invalid lineage')
    for edge in record['lineage']:
        require(type(edge) is dict and set(edge)=={'from','to','relation','observation'}, 'invalid lineage edge')
        bilingual(edge['from']); bilingual(edge['to']); bilingual(edge['relation']); refs=references([edge['observation']])
        require(any('pointer' in r and files[r['file']]['kind'] not in {'reference','journal'} for r in refs[0]['bindings']), 'lineage needs a typed substantive binding')
    require(type(record['replay']) is list, 'invalid replay instructions')
    for row in record['replay']:
        require(type(row) is dict and set(row)=={'title','command','prerequisites','files'}, 'invalid replay procedure')
        bilingual(row['title']); bilingual(row['prerequisites']); wording(row['command'])
        require(type(row['files']) is list and row['files'] and all(f in files for f in row['files']), 'replay lacks input references')
    return standard
