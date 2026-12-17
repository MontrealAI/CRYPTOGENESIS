"""Private follow-up to integration1. Operate on a separate copy of phone.js only."""
import hashlib
import json
from pathlib import Path
import sys


def corrected(script):
    expected = json.loads((Path(__file__).resolve().parents[1]/'evidence/BUILD.json').read_bytes())
    if hashlib.sha256(script).hexdigest() != expected['files']['web/phone.js']:
        raise ValueError('wrong wallet input')
    src = script.decode()
    for old, new in (
        ("routes.routeFetch('/chain.json',", "routes.routeFetch('/session/'+routes.status().room,"),
        ("+'#receipt/'+scope+'/'", "+'#receipt/'+routes.status().room+'/'"),
        ("   busy=true\n   try{await access(", "   busy=true;draw()\n   try{await access("),
        (" $('home').hidden=readonly", " $('check').disabled=busy\n $('home').hidden=readonly"),
    ):
        if src.count(old) != 1:
            raise ValueError(old)
        src = src.replace(old, new)
    return src.encode()


if __name__ == '__main__':
    with Path(sys.argv[2]).open('xb') as out:
        out.write(corrected(Path(sys.argv[1]).read_bytes()))
