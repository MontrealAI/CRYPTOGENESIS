"""Compare two public cold readbacks against an independently retained application CAR."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = 'bafybeif4fd5mscl6nwibqio3wvnhfma42h46ftquxsmx4676ngfn725kna'
CAR = '83831e4a944b2a85952746c538b7b2d0b068af91cb0ecf50e5d2ddae90d7f6dc'

def compare(car, challenge, reports):
    if not re.fullmatch('[a-f0-9]{32}',challenge) or len(reports)!=2:
        raise ValueError('Fresh 128-bit challenge and two reports required')
    if car.stat().st_size!=29642924 or sha256(car.read_bytes()).hexdigest()!=CAR:
        raise ValueError('Wrong independent reference')
    import base64
    h=sha256(('TEST-app-218/1/'+challenge).encode())
    with car.open('rb') as stream:
        def section():
            n=0
            for bits in range(0,28,7):
                x=stream.read(1)[0]
                n|=(x&127)<<bits
                if x<128:
                    return stream.read(n)
            raise ValueError('Unexpected CAR length')
        section()
        for _ in range(170):
            block=section()
            h.update(b'b'+base64.b32encode(block[:36]).lower().rstrip(b'='))
            h.update(block[36:])
        if stream.read(1):
            raise ValueError('Extra block')
    expected=dict(root=ROOT,scope='local-review-only',files=52,blocks=170,
                  challenge=challenge,response=h.hexdigest())
    for report in reports:
        if report.stat().st_size>1024 or json.loads(report.read_bytes())!=expected:
            raise ValueError('Wrong or incomplete response')
    print('Matching bytes only. Witness must establish independent custody, outage and routes.')

if __name__=='__main__':
    compare(Path(sys.argv[1]),sys.argv[2],list(map(Path,sys.argv[3:])))
