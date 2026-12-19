"""Known-answer public-key matching on the archived TEST. No pilot admission."""
from copy import deepcopy
from pathlib import Path
from zipfile import ZipFile
from cryptogenesis import codec
import cohort

with ZipFile(Path(__file__).resolve().parents[1]/'seat-h7.zip') as z:
    profile = codec.loads(z.read('profile.json'))
    pin = codec.loads(z.read('deployment.json'))['profile_pin']
    incoming = codec.loads(z.read('history.jsonl').splitlines()[5])['body']['transactions'][0]['body']['payload']
    policies = deepcopy(profile['genesis']['validators'])
    name = incoming['incoming']
    policies[name] = incoming['policy']
    result = cohort.check(profile,pin,policies,name)
    if result[name]!='3cfb6ca6d9e27b4374e94c09144074073e688d0bc4ee55713397c9d56b470d5d':
        raise ValueError('entrant')
    for change in ('missing','duplicate','swapped','unknown','governor','pin'):
        proposed = deepcopy(policies)
        trial = pin
        if change=='missing':
            del proposed[name]
        if change=='duplicate':
            proposed[name] = proposed['validator-2']
        if change=='swapped':
            proposed[name],proposed['validator-2'] = proposed['validator-2'],proposed[name]
        if change=='unknown':
            proposed['other'] = proposed[name]
        if change=='governor':
            proposed[name] = next(iter(profile['genesis']['governors'].values()))
        if change=='pin':
            trial = 'wrong'
        try:
            cohort.check(profile,trial,proposed,name)
        except ValueError:
            continue
        raise RuntimeError('accepted '+change)
    print('PASS five public policies, six refusals. Historical fixture only.')
