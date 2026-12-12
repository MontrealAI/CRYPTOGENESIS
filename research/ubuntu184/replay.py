"""Recompute one unscored seven-identity calibration from an allowlisted keyless folder."""
from pathlib import Path
import argparse
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent/'workload184')]

import host
import ladder
import pilot
from host import check

COMMON = ('plan.json','startup.json','phases.jsonl','meter.jsonl','stopped.json',
          'observed.json','summary.json')
PUBLIC = {'ethereum': ('pilot.json','execution.json','duties.json'),
          'sovereign': ('genesis.json','receipt.json','raw.jsonl','schedule.json','verified.json')}


def inventory(root, system):
    names = [*COMMON, *('work/public/'+name for name in PUBLIC[system])]
    result = {}
    for name in names:
        path = root/name
        check(path.is_file() and path.resolve() == root.resolve()/name, 'missing or indirect evidence')
        result[name] = host.sha(path)
    return result


def replay(root, manifest_sha256):
    index = root/'keyless.json'
    check(host.sha(index) == manifest_sha256, 'wrong inventory pin')
    plan = json.loads((root/'plan.json').read_bytes())
    system, kind = plan['system'], plan['workload']
    check(json.loads(index.read_bytes()) == inventory(root,system), 'changed file')
    check(not plan['holds'] and plan['identities'] == 7 and plan['limits'] == host.LIMITS
          and plan['source'] == pilot.source_pins(), 'profile mismatch')
    expected = ladder.schedule(kind,1,pilot=True)
    check(ladder.pin(expected) == plan['schedule'], 'wrong offers')
    result = pilot.summary(root,kind)
    check(result == json.loads((root/'summary.json').read_bytes()), 'incorrect resource arithmetic')
    start = previous = json.loads((root/'startup.json').read_bytes())
    for line in (root/'meter.jsonl').read_bytes().splitlines():
        point = json.loads(line)
        host.limits(start,point)
        host.limits(previous,point)
        check(point['ns']-previous['ns'] <= 2*ladder.NS, 'monitor gap')
        previous = point
    stop = json.loads((root/'stopped.json').read_bytes())
    host.limits(previous,stop)
    check(previous is not start and stop['ns']-previous['ns'] <= 2*ladder.NS, 'incomplete monitor')
    public = root/'work/public'
    if system == 'sovereign':
        import native_pilot as adapter
        check(plan['inputs'] == dict(wheel=adapter.WHEEL, provider=pilot.PROVIDER),'stock pin')
        check(json.loads((public/'schedule.json').read_bytes()) == expected, 'native offers')
        report = adapter.readback(public,expected)
        check(report == json.loads((public/'verified.json').read_bytes()),'native replay disagreement')
        receipt = 'receipt.json'
    else:
        import eth_pilot as adapter
        report = adapter.readback(public,expected)
        receipt = 'pilot.json'
        pins = json.loads((public/receipt).read_bytes())['pre']['identity']['pins']['binaries']
        check(pins == plan['inputs'], 'binary pin disagreement')
    verified = json.loads((public/receipt).read_bytes())['rows']
    check(ladder.encode(verified) == (root/'observed.json').read_bytes().strip(),
          'metrics not from replayed outcomes')
    return dict(system=system, kind=kind, status='CALIBRATION_ONLY', result=result,
                reader=report, limits='Operator clocks, resource counters and CL checkpoint inputs remain observations.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('inventory_sha256')
    args = parser.parse_args()
    print(json.dumps(replay(args.root,args.inventory_sha256),indent=2,sort_keys=True))
