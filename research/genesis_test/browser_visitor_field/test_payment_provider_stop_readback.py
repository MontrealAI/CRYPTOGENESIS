"""Disposable schedule-readback cases; no cloud or private data."""
from copy import deepcopy
from datetime import datetime, timezone
import json

from payment_provider_stop_readback import controls, digest


def fixture():
    ids = ['i-' + f'{i:017x}' for i in range(5)]
    spec = {'account': '123456789012', 'group': 'fixture-group',
            'role': 'arn:aws:iam::123456789012:role/fixture-stop', 'hosts': ids,
            'stop': {'name': 'stop', 'at': 1800000000},
            'cleanup': [{'name': 'clean-in', 'at': 1800000000,
                         'action': 'revokeSecurityGroupIngress',
                         'group': 'sg-' + '1'*17, 'rule': 'sgr-' + '2'*17},
                        {'name': 'clean-out', 'at': 1800000060,
                         'action': 'revokeSecurityGroupEgress',
                         'group': 'sg-' + '3'*17, 'rule': 'sgr-' + '4'*17}]}
    rows = []
    for entry in [spec['stop'], *spec['cleanup']]:
        name = entry['name']
        verb = entry.get('action', 'stopInstances')
        inp = {'InstanceIds': list(reversed(ids))} if name == 'stop' else {
            'GroupId': entry['group'], 'SecurityGroupRuleIds': [entry['rule']]}
        rows.append({'Name': name, 'GroupName': spec['group'], 'State': 'ENABLED',
                     'Arn': f"arn:aws:scheduler:us-east-2:{spec['account']}:schedule/{spec['group']}/{name}",
                     'ActionAfterCompletion': 'NONE',
                     'FlexibleTimeWindow': {'Mode': 'OFF'}, 'ScheduleExpressionTimezone': 'UTC',
                     'ScheduleExpression': datetime.fromtimestamp(
                         entry['at'], timezone.utc).strftime('at(%Y-%m-%dT%H:%M:%S)'),
                     'Target': {'Arn': 'arn:aws:scheduler:::aws-sdk:ec2:' + verb,
                                'RoleArn': spec['role'], 'Input': json.dumps(inp),
                                'RetryPolicy': {'MaximumEventAgeInSeconds': 60,
                                                'MaximumRetryAttempts': 0}}})
    return spec, rows


def main():
    plan, rows = fixture()
    pin = digest(plan)
    now = 1799999990
    result = controls(plan, pin, rows, now)
    assert result == controls(plan, pin, list(reversed(rows)), now)
    assert result['stop']['targets'] == [digest({'host': i}) for i in sorted(plan['hosts'])]
    assert result['cleanup']['at'] == 1800000060
    changes = [
        lambda r: r.pop(),
        lambda r: r.append(deepcopy(r[0])),
        lambda r: r[0].update(GroupName='wrong'),
        lambda r: r[0].update(State='DISABLED'),
        lambda r: r[0].update(ScheduleExpression='rate(1 hour)'),
        lambda r: r[0].update(FlexibleTimeWindow={'Mode': 'FLEXIBLE'}),
        lambda r: r[0].update(ActionAfterCompletion='DELETE'),
        lambda r: r[0]['Target'].update(RoleArn='wrong'),
        lambda r: r[0]['Target'].update(Input=json.dumps({'InstanceIds': plan['hosts'][:-1]})),
        lambda r: r[0]['Target'].update(RetryPolicy={'MaximumEventAgeInSeconds': 60,
                                                    'MaximumRetryAttempts': 1}),
        lambda r: r[1]['Target'].update(Input='{"GroupId":"wild","SecurityGroupRuleIds":[]}'),
        lambda r: r[1]['Target'].update(Arn=r[2]['Target']['Arn']),
        lambda r: r[1]['Target'].update(Input='{"GroupId":"x","GroupId":"y"}'),
    ]
    def refuse(fn):
        try:
            fn()
        except ValueError:
            return
        raise AssertionError('unchecked provider readback passed')
    for alter in changes:
        changed = deepcopy(rows)
        alter(changed)
        refuse(lambda: controls(plan, pin, changed, now))
    refuse(lambda: controls(plan, '0'*64, rows, now))
    refuse(lambda: controls(plan, pin, rows, result['stop']['at']))
    print('PASS: five exact STOP hosts, two scoped cleanup rules and 15 refusals')


if __name__ == '__main__':
    main()
