"""Read-only binding of independently collected AWS Scheduler results.

This module does not call AWS, arm controls, grant authority or start hosts.
Supply GetSchedule outputs collected through the authenticated Mac Studio
session and a separately pinned exact control specification. Values/IDs in
the spec are private. Never construct an observation from the desired plan.
"""
from datetime import datetime, timezone
from hashlib import sha256
import json
import re

STOP = 'stopInstances'
REVOKE = {'revokeSecurityGroupIngress', 'revokeSecurityGroupEgress'}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False).encode('ascii')


def digest(value):
    return sha256(canonical(value)).hexdigest()


def exact(obj, names):
    need(type(obj) is dict and set(obj) == set(names.split()), 'unexpected object fields')
    return obj


def matches(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def resource(kind, value):
    return matches(value, kind + r'-(?:[0-9a-f]{8}|[0-9a-f]{17})')


def decode_input(raw):
    def pairs(entries):
        doc = {}
        for key, value in entries:
            need(key not in doc, 'duplicate target input field')
            doc[key] = value
        return doc
    need(type(raw) is str, 'missing AWS target input')
    return json.loads(raw, object_pairs_hook=pairs)


def controls(spec, spec_pin, schedules, now):
    """Return strict stop and cleanup observations for rebinding to the plan.

    Raises unless one enabled STOP and every exact cleanup schedule are read
    back. After cutoff, use a distinct stopped/cleaned-up provider readback,
    not this function and not the absence of an armed schedule by itself.
    """
    exact(spec, 'account group role hosts stop cleanup')
    need(digest(spec) == spec_pin, 'control specification changed')
    account, group, role = (spec[k] for k in ('account', 'group', 'role'))
    need(matches(account, r'[0-9]{12}') and matches(group, r'[A-Za-z0-9_.-]{1,64}')
         and matches(role, 'arn:aws:iam::' + account
                     + r':role/[A-Za-z0-9+=,.@_/-]+'), 'wrong role or scheduler group')
    h = spec['hosts']
    need(type(h) is list and len(h) == 5 and all(resource('i', i) for i in h)
         and len(set(h)) == 5, 'STOP requires the exact five existing hosts')
    stop = exact(spec['stop'], 'name at')
    need(type(spec['cleanup']) is list and spec['cleanup'], 'cleanup schedule required')
    expected = [(stop, STOP, {'InstanceIds': h})]
    rule_ids = set()
    for row in spec['cleanup']:
        exact(row, 'name at action group rule')
        need(row['action'] in REVOKE and resource('sg', row['group'])
             and resource('sgr', row['rule']) and row['rule'] not in rule_ids,
             'cleanup must remove one exact temporary rule')
        rule_ids.add(row['rule'])
        expected.append((row, row['action'], {'GroupId': row['group'],
                                            'SecurityGroupRuleIds': [row['rule']]}))
    names = [row['name'] for row, _, _ in expected]
    need(all(matches(name, r'[A-Za-z0-9_.-]{1,64}') for name in names)
         and len(names) == len(set(names)) and type(schedules) is list
         and len(schedules) == len(names), 'wrong scheduler readback set')
    by_name = {row.get('Name'): row for row in schedules}
    need(set(by_name) == set(names), 'wrong scheduler names')
    rows = []
    for bound, verb, payload in expected:
        name, at = bound['name'], bound['at']
        need(type(at) is type(now) is int and now < stop['at'] <= at,
             'STOP and cleanup are not in the future or are misordered')
        x = by_name[name]
        expression = datetime.fromtimestamp(at, timezone.utc).strftime('at(%Y-%m-%dT%H:%M:%S)')
        need(x.get('Arn') == f'arn:aws:scheduler:us-east-2:{account}:schedule/{group}/{name}'
             and x.get('GroupName') == group and x.get('State') == 'ENABLED'
             and x.get('FlexibleTimeWindow') == {'Mode': 'OFF'}
             and x.get('ScheduleExpressionTimezone') == 'UTC'
             and x.get('ScheduleExpression') == expression
             and x.get('ActionAfterCompletion') == 'NONE'
             and not x.get('StartDate') and not x.get('EndDate'),
             'schedule is unarmed, stale, out of scope, flexible or recurring')
        target = x.get('Target', {})
        need(target.get('Arn') == 'arn:aws:scheduler:::aws-sdk:ec2:' + verb
             and target.get('RoleArn') == role
             and target.get('RetryPolicy') == {'MaximumEventAgeInSeconds': 60,
                                               'MaximumRetryAttempts': 0}
             and not target.get('DeadLetterConfig'),
             'wrong action, execution role or delivery settings')
        actual = decode_input(target.get('Input'))
        if verb == STOP:
            exact(actual, 'InstanceIds')
            ids = actual['InstanceIds']
            need(type(ids) is list and len(ids) == len(h) and sorted(ids) == sorted(h),
                 'STOP target differs')
            actual = {'InstanceIds': sorted(ids)}
        else:
            need(actual == payload, 'cleanup target differs')
        rows.append({'arn': x['Arn'], 'at': at, 'role': role, 'action': verb,
                     'input': actual, 'state': x['State']})
    stop_row, cleanup_rows = rows[0], sorted(rows[1:], key=lambda row: row['arn'])
    return {
        'stop': {'armed': True, 'at': stop_row['at'], 'control': digest(stop_row),
                 'targets': [digest({'host': i}) for i in sorted(h)]},
        'cleanup': {'armed': True, 'at': max(x['at'] for x in cleanup_rows),
                    'control': digest(cleanup_rows)},
    }
