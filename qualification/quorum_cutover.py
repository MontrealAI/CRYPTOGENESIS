"""One-shot dual-PQ cutover witness laboratory, NOT native BFT consensus."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from itertools import product
import base64, json, multiprocessing as mp, os, sqlite3, tempfile, sys
from pathlib import Path
import adaptive_authority as aa

N = 10**14
MAX_RECEIPT = 1024*1024
need = aa.need


def witness_keys(directory, names):
    directory.mkdir(mode=0o700)
    public = {}
    for name in names:
        public[name] = {}
        for i, suite in enumerate(aa.SUITES):
            path = directory/f'{name}-{i}.pem'
            aa.openssl('genpkey','-algorithm',suite,'-out',str(path)); path.chmod(0o600)
            public[name][suite] = base64.b64encode(aa.openssl('pkey','-in',str(path),'-pubout','-outform','DER').stdout).decode('ascii')
    return public


def policy(before, authorities, witnesses):
    n = len(witnesses); need(n in (4,7), 'unsupported lab roster')
    need(set(witnesses)=={f'w{i}' for i in range(n)}, 'wrong witness identities')
    need(set(authorities)==set(aa.ROLES), "wrong authority identities")
    need(all(set(row)==set(aa.SUITES) for row in [*authorities.values(),*witnesses.values()]), "wrong key families")
    need(before==aa.initial(int(before["population"]),authorities), "lab requires the authenticated opening state")
    all_keys = [key for row in [*authorities.values(),*witnesses.values()] for key in row.values()]
    need(len(all_keys)==len(set(all_keys)), 'reused authority key')
    return {'schema':'sovereign.quorum-cutover-lab.v1','chain':before['chain'],
            'anchor':aa.pin(before),'domain':'r','epoch':before['active']['r']['epoch'],
            'authority_pin':aa.pin(authorities),'witnesses':witnesses,'quorum':2*((n-1)//3)+1}


def proposal(before, envelope, authorities, p):
    need(p==policy(before,authorities,p['witnesses']), 'untrusted policy or authority substitution')
    need(aa.pin(before)==p['anchor'] and before['chain']==p['chain'], 'wrong enrolled anchor')
    c = envelope['command']; need(c['op']=='split' and c['body']['domain']==p['domain'] and c['body']['epoch']==p['epoch'], 'wrong cutover slot')
    after, roles = aa.apply(before,c); aa.verify(authorities,envelope,roles)
    # Lock identity deliberately excludes candidate and proposed prior root.
    slot = aa.pin({'chain':p['chain'],'domain':p['domain'],'epoch':p['epoch']})
    return {'schema':'sovereign.quorum-cutover-vote.v1','policy':aa.pin(p),'slot':slot,
            'candidate':aa.pin(c),'after':aa.pin(after)}


def enroll(path, p, name):
    with aa.connect(path) as db:
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('CREATE TABLE identity (name TEXT NOT NULL, policy TEXT NOT NULL)')
        db.execute('INSERT INTO identity VALUES (?,?)',(name,aa.pin(p)))
        db.execute('CREATE TABLE locks (slot TEXT PRIMARY KEY, statement BLOB NOT NULL, receipt BLOB NOT NULL)')


def vote(path, name, keys, authorities, before, p, envelope, crash=''):
    statement = proposal(before,envelope,authorities,p)
    with aa.connect(path) as db:
        db.execute('BEGIN IMMEDIATE')
        try:
            need(db.execute('SELECT name,policy FROM identity').fetchall()==[(name,aa.pin(p))], 'witness enrollment mismatch')
            row = db.execute('SELECT statement,receipt FROM locks WHERE slot=?',(statement['slot'],)).fetchone()
            if row:
                need(row[0]==aa.enc(statement), 'conflicting durable vote')
                receipt=json.loads(row[1])
            else:
                receipt=aa.signed(keys,statement,[name])
                db.execute('INSERT INTO locks VALUES (?,?,?)',(statement['slot'],aa.enc(statement),aa.enc(receipt)))
            if crash=='before': os._exit(81)
            db.execute('COMMIT')
        except BaseException:
            db.execute('ROLLBACK'); raise
        if crash=='after': os._exit(82)
        return receipt


def certify(before, authorities, p, envelope, votes):
    statement = proposal(before,envelope,authorities,p)
    need(len(votes)>=p['quorum'] and set(votes)<=set(p['witnesses']), 'insufficient distinct enrolled votes')
    for name,v in votes.items():
        need(v['command']==statement,'vote substituted'); aa.verify(p['witnesses'],v,[name])
    return statement['after']


def enumerate_model(n):
    f=(n-1)//3; q=2*f+1; checked=0; progress=0; safe_halts=0
    # All honest lock assignments; Byzantine witnesses may vote for both.
    for locks in product((0,1,2),repeat=n-f):
        a=locks.count(1)+f; b=locks.count(2)+f
        need(not(a>=q and b>=q),'conflicting quorums'); checked+=1
        if a>=q or b>=q: progress+=1
        else: safe_halts+=1
    return {'assignments':checked,'certifiable':progress,'safe_halts':safe_halts,'quorum_intersection_min':2*q-n}


def trial(root,n):
    f=(n-1)//3; q=2*f+1; names=[f'w{i}' for i in range(n)]
    authorities_dir=root/'authorities'; authorities_dir.mkdir(mode=0o700); authorities=aa.keys(authorities_dir)
    before=aa.initial(N,authorities); kd=root/'witness-keys'; witnesses=witness_keys(kd,names)
    p=policy(before,authorities,witnesses)
    def split(a,b):
        return aa.signed(authorities_dir,aa.command(before,'split',domain='r',epoch=1,left_role=a,right_role=b),['governor','parent','left','right'])
    A=split('left','right'); B=split('right','left'); pa=proposal(before,A,authorities,p); pb=proposal(before,B,authorities,p)
    need(pa!=pb,'missing conflicting candidate')
    stores={name:root/(name+'.db') for name in names}
    for name in names: enroll(stores[name],p,name)
    def call(name,e,crash=''): return vote(stores[name],name,kd,authorities,before,p,e,crash)
    # Keep a deliberately stale key/store copy for the assumption-failure control.
    stale=root/'rollback.db'
    with aa.connect(stores[names[0]]) as db, aa.connect(stale) as backup: db.backup(backup)
    for i,when in enumerate(('before','after')):
        name=names[i]; proc=mp.get_context('fork').Process(target=call,args=(name,A,when));proc.start();proc.join(30)
        if proc.is_alive(): proc.kill();proc.join();raise ValueError('crash timeout')
        need(proc.exitcode==(81 if when=='before' else 82),'wrong crash outcome')
    # The committed vote is recovered byte-for-byte. Two concurrent attempts
    # on the first store are idempotent for the same exact proposal.
    with ThreadPoolExecutor(max_workers=2) as pool:
        first=list(pool.map(lambda _:call(names[0],A),range(2)))
    need(first[0]==first[1],'non-idempotent receipt'); va={names[0]:first[0]}
    for name in names[1:f+1]: va[name]=call(name,A)
    need(call(names[1],A)==va[names[1]],'postcommit vote changed')
    vb={name:call(name,B) for name in names[f+1:n-f]}
    # Controlled Byzantine behavior: bypass ONLY the simulated corrupt witnesses' locks.
    for name in names[n-f:]:
        va[name]=aa.signed(kd,pa,[name]); vb[name]=aa.signed(kd,pb,[name])
    need(len(va)==q and len(vb)==q-1,'wrong fault fixture')
    accepted=certify(before,authorities,p,A,va)
    checks=aa.refuses(lambda:certify(before,authorities,p,B,vb))
    checks+=aa.refuses(lambda:call(names[0],B))
    checks+=aa.refuses(lambda:call(names[1],B))
    checks+=aa.refuses(lambda:certify(before,authorities,p,B,va))
    checks+=aa.refuses(lambda:certify(before,authorities,p,A,{k:v for k,v in va.items() if k!=names[0]}))
    tampered=deepcopy(va);del tampered[names[0]]['signatures'][names[0]][aa.SUITES[1]]
    checks+=aa.refuses(lambda:certify(before,authorities,p,A,tampered))
    bad=deepcopy(A);bad['command']['body']['right_role']='successor'
    checks+=aa.refuses(lambda:certify(before,authorities,p,bad,va))
    foreign=deepcopy(authorities);foreign['parent']=deepcopy(witnesses[names[0]])
    checks+=aa.refuses(lambda:certify(before,foreign,p,A,va))
    weaker=deepcopy(p);weaker['quorum']=1
    checks+=aa.refuses(lambda:certify(before,authorities,weaker,A,va))
    # Explicitly falsify the stronger rollback claim: an additional honest key
    # with a rolled-back store exceeds f and permits the conflicting certificate.
    vb[names[0]]=vote(stale,names[0],kd,authorities,before,p,B)
    conflict=certify(before,authorities,p,B,vb)
    need(conflict!=accepted and len(set(va)&set(vb))==f+1,'rollback assumption failure not exposed')
    bundle={'before':before,'authorities':authorities,'policy':p,'proposal':A,'votes':va,'accepted':accepted,
            'rollback_control':{'proposal':B,'votes':vb,'accepted':conflict}}
    need(len(aa.enc(bundle))<=MAX_RECEIPT,'receipt budget exceeded')
    # A keyless replay is bound to the separately retained policy digest and result.
    return {'population':str(N),'seats':n,'fault_budget':f,'quorum':q,'signed_votes':len(va),'refusals':checks,
            'precommit_crash_recovered':True,'postcommit_crash_recovered':True,'rollback_beyond_f_conflict_demonstrated':True,
            'model':enumerate_model(n),'bundle_bytes':len(aa.enc(bundle)),'policy_pin':aa.pin(p),'accepted':accepted},bundle


def main():
    if len(sys.argv)==5 and sys.argv[1]=='--verify':
        path=Path(sys.argv[2]);need(path.stat().st_size<=MAX_RECEIPT,'oversized receipt');b=json.loads(path.read_bytes())
        need(aa.pin(b['policy'])==sys.argv[3] and b['policy']==policy(b['before'],b['authorities'],b['policy']['witnesses']),'trusted policy mismatch')
        need(certify(b['before'],b['authorities'],b['policy'],b['proposal'],b['votes'])==b['accepted']==sys.argv[4],'trusted result mismatch')
        bad=b['rollback_control'];need(certify(b['before'],b['authorities'],b['policy'],bad['proposal'],bad['votes'])==bad['accepted']!=b['accepted'],'missing assumption-failure certificate')
        f=(len(b['policy']['witnesses'])-1)//3
        need(len(set(b['votes'])&set(bad['votes']))==f+1,'wrong conflicting certificate overlap')
        print('PASS_ONE_SHOT_PUBLIC_REPLAY_WITH_ROLLBACK_COUNTEREXAMPLE');return
    need(len(sys.argv)==3 and sys.argv[1]=='--public','usage: quorum_cutover.py --public NEWDIR | --verify FILE POLICY_PIN RESULT_PIN')
    dest=Path(sys.argv[2]);dest.mkdir();rows=[]
    with tempfile.TemporaryDirectory(prefix='sovereign-quorum-lab-') as tmp:
        for n in (4,7):
            root=Path(tmp)/str(n);root.mkdir();row,bundle=trial(root,n);rows.append(row);(dest/f'{n}.json').write_bytes(aa.enc(bundle))
    report={'schema':'sovereign.quorum-cutover-lab-results.v1','status':'PASS_ONE_SHOT_QUORUM_LAB_ONLY','results':rows}
    (dest/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
