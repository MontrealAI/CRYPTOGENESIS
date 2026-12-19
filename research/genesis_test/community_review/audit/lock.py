"""Derive a reusable disposable runtime lock from the independently pinned evidence build."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from review import read,sha,raw,require
def projection(b):
    keep=['scope','baseline','integrated','platform','seats','validator_executable','chromium','extra_files','browser_worker','packages']
    return {**{k:b[k] for k in keep},'inputs':{k:v for k,v in b['inputs'].items() if k.startswith(('audit/','web/'))}}
if __name__=='__main__':
    b=read(sys.argv[1])
    require(sha(raw(b))==sys.argv[2],'build')
    sys.stdout.buffer.write(raw(projection(b)))
