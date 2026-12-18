"""Disposable TEST only. No network transport, production keys or production state."""
import hashlib,json,os,sys
from pathlib import Path
root=Path(sys.argv[1]).resolve()
sys.path[:0]=[str(root/'NODE-P1/src'),str(root/'NODE-P1/packages')]
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def measure():
    files={Path(m.__file__).resolve() for m in list(sys.modules.values())
           if getattr(m,'__file__',None) and Path(m.__file__).is_file()}
    files.update(Path(line.split(None,5)[5].strip()) for line in Path('/proc/self/maps').read_text().splitlines()
                 if len(line.split(None,5))==6 and line.split(None,5)[5].startswith('/') and 'x' in line.split()[1])
    files.update(root/'web'/p for p in ('port.py','field.py'))
    def label(p):
        for prefix,name in [(root,'kit'),(Path(sys.base_prefix),'python')]:
            if p.is_relative_to(prefix):
                return name+'/'+str(p.relative_to(prefix))
        return str(p)
    return dict(executable=sha('/proc/self/exe'),python=sys.version,files={label(p):sha(p) for p in files})
for part in ['port.py','field.py']:
    path=root/'web'/part
    exec(compile(path.read_bytes(),str(path),'exec'))
for line in sys.stdin:
    op,*args=json.loads(line)
    if op=='measure':
        result=measure()
    elif op=='reopen_store':
        seat=actor.node
        tip=seat.ledger.tip
        seat.store.close()
        seat.queue.close()
        seat._open()
        if seat.ledger.tip!=tip: raise ValueError('Store recovery')
        result=tip
    elif op=='audit':
        data=args[0]
        result=replay(data)
        result['refusals']['chain']=refused(lambda:replay(dict(data,chain='0'*64),False))
        bad=deepcopy(data)
        bad['receipts'][-1][0]['packet']={}
        result['refusals']['receipt']=refused(lambda:replay(bad,False))
    else:
        result=dispatch(op,*args)
    print(json.dumps(result),flush=True)
