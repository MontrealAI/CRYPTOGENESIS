"""Private stdio service. Disconnected TEST seats only. No public listener."""
import sys,os,hashlib,json
from pathlib import Path
from contextlib import ExitStack
root=Path(__file__).resolve().parent
os.umask(0o077)
require_mode=sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
if not require_mode or len(sys.argv)!=4: raise SystemExit('Expected -ISB and pinned inputs')
runtime,name,expected=sys.argv[1:]
if hashlib.sha256((root/'runtime.json').read_bytes()).hexdigest()!=runtime: raise SystemExit('runtime pin')
lock=json.loads((root/'runtime.json').read_bytes())
for file in ('guard.py','service.py'):
    if hashlib.sha256((root/file).read_bytes()).hexdigest()!=lock['files'][file]: raise SystemExit('entry pin')
sys.path.insert(0,str(root))
from guard import verify,require,raw,sha
verify(runtime)
sys.path.insert(0,str(root/'baseline'))
os.environ['CRYPTOGENESIS_BUNDLED_LIBCRYPTO']=str(root/'lib/libcrypto.so.3')
os.environ['CRYPTOGENESIS_LIBSODIUM']=str(root/'lib/libsodium.so.23')
for part in ['port.py','field.py']:
    path=root/'web'/part
    exec(compile(path.read_bytes(),str(path),'exec'))
from cryptogenesis.wallet_storage import private_lock,private_directory
def measure():
    files={Path(m.__file__).resolve() for m in list(sys.modules.values())
           if getattr(m,'__file__',None) and Path(m.__file__).is_file()}
    files.update(Path(line.split(None,5)[5].strip()) for line in Path('/proc/self/maps').read_text().splitlines()
                 if len(line.split(None,5))==6 and line.split(None,5)[5].startswith('/') and 'x' in line.split()[1])
    files.update(root/'web'/p for p in ('port.py','field.py'))
    def label(p):
        for prefix,n in [(root,'kit'),(Path(sys.base_prefix),'python')]:
            if p.is_relative_to(prefix): return n+'/'+str(p.relative_to(prefix))
        return str(p)
    hashes={label(p):sha(p.read_bytes()) for p in files}
    for k,h in hashes.items():
        if k.startswith('kit/'): require(lock['files'].get(k[4:])==h,'unapproved module')
    return dict(executable=sha(Path('/proc/self/exe').read_bytes()),files=hashes,seat=name,
                runtime=runtime,identity=digest(actor.public),profile=digest(actor.profile),
                height=actor.chain.height,tip=actor.chain.tip,state=actor.chain.state_commitment(),
                pending=[transaction_id(i) for i in actor.node.queue.pending()])
def binding(cfg,identity):
    return digest(dict(runtime=runtime,seat=name,profile=digest(cfg),identity=digest(identity)))
def restore(roster,checkpoint):
    cfg=commission(roster)
    require(expected==binding(cfg,roster[name]),'deployment binding')
    require(wallet.read_json(Path('binding.json'))==expected,'stored binding')
    floor=wallet.read_json(Path('floor.json'))
    require(digest(checkpoint)==floor,'checkpoint rollback')
    anchor,wkeys=history.authenticate(cfg['policy'],cfg['pin'],checkpoint,at_unix=int(time.time()),minimum_height=1,backend=c)
    n=Seat.__new__(Seat)
    n.identity=name
    n.path_base=private_directory(Path(name),'invalid seat',create=False)
    n.server=SimpleNamespace(sealed={})
    n.db=n.store=n.seal=None
    n.genesis=cfg['genesis']
    for sub in ['local/ledger.sqlite3','pending.db']:
        p=n.path_base/sub
        require(p.is_file() and not p.is_symlink() and p.stat().st_size>0,'missing database')
    require(Path('vote.json').is_file(),'missing wallet')
    n.keys=wallet.load_wallet(Path('vote.json'),c)
    require(policy(n.keys)==roster[name]['vote'],'wrong key')
    n._open()
    require(n.ledger.tip==anchor['block_id'] and n.ledger.height==anchor['height']
            and n.ledger.state_commitment()==anchor['state_root'],'divergent database')
    op=Operator.__new__(Operator)
    op.name=name
    op.public=roster[name]
    op.node=n
    op.chain=n.ledger.fork()
    op.profile=cfg
    op.last=anchor
    op.pending={}
    op.wkeys=wkeys
    n.path=n.path_base/('round-%d.db'%(n.ledger.height+1))
    if Path('active.json').exists():
        require(wallet.read_json(Path('active.json'))==n.ledger.height+1 and n.path.is_file()
                and not n.path.is_symlink() and n.path.stat().st_size>0,'missing round')
        require(len(n.queue.pending())==1,'missing pending intent')
        LiveNode._start_round(n,n.path)
    else: require(not n.path.exists() and not n.queue.pending(),'unaccounted round')
    return op
def run():
    global actor
    validator=name in SEATS
    require(validator or name in [*WITNESSES,'sponsor','profile','cold'],'role')
    private_directory(Path.cwd(),'private directory',create=False)
    with private_lock(Path('session.lock')):
        for line in sys.stdin:
            op,*args=json.loads(line)
            if op=='measure' and validator and actor and actor.profile:
                result=measure()
            elif op=='restore' and validator and actor is None and expected!='new':
                actor=restore(*args)
                result=measure()
            elif op=='enroll_role' and expected=='new' and args==[name] and actor is None:
                require(not any(p.name!='session.lock' for p in Path.cwd().iterdir()),'nonempty enrollment')
                result=dispatch(op,*args)
                if validator: wallet.save_wallet(Path('vote.json'),actor.node.keys)
            elif op=='bind_roster' and actor and actor.profile is None:
                result=dispatch(op,*args)
                if validator: wallet.write_json(Path('binding.json'),binding(result,actor.public))
            elif op=='commission' and name=='profile':
                result=dispatch(op,*args)
            elif op=='audit' and name=='cold':
                result=replay(args[0])
            elif actor and actor.profile and ((validator and op in ('admit','accept','poll')) or
                 (name=='sponsor' and op in ('permit','accept')) or (name in WITNESSES and op in ('attest','accept'))):
                if validator and op=='admit' and actor.node.db is None:
                    wallet.write_json(Path('active.json'),actor.chain.height+1)
                result=dispatch(op,*args)
                if validator and op=='accept':
                    wallet.write_json(Path('floor.json'),digest(result['checkpoint']),replace=True)
                    Path('active.json').unlink(missing_ok=True)
                    wallet.sync_directory(Path.cwd())
            else: raise ValueError('unavailable operation')
            print(json.dumps(result),flush=True)
if __name__=='__main__': run()
