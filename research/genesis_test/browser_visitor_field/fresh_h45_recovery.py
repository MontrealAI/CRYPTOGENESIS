"""Read-only audit of the interrupted renewal. No AWS calls, claims or authority."""
from pathlib import Path
from cryptogenesis.codec import canonical,loads
from fresh_h45_provider import SEATS,H3,digest,pin
from fresh_h45_receipts import need
from fresh_h45_link import fingerprint
import os,stat


def private(root):
    st=root.lstat()
    need(root.is_absolute() and root.resolve(strict=True)==root and stat.S_ISDIR(st.st_mode)
         and stat.S_IMODE(st.st_mode)==0o700 and st.st_uid==os.geteuid())
    return root


def read(path,limit):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        st=os.fstat(fd)
        need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_uid==os.geteuid()
             and not st.st_mode&0o077 and 0<st.st_size<=limit)
        raw=stream.read(limit+1)
        need(len(raw)==st.st_size and os.path.samestat(st,path.lstat())
             and st.st_ctime_ns==os.fstat(fd).st_ctime_ns)
        return raw


def interrupted(directory,run,authority,rebuilt,retained):
    """Run before any new previews. Return private comparison pins, never approval."""
    need(all(pin(x) for x in (run,authority,rebuilt,retained)) and authority!=rebuilt)
    root=private(Path(directory))
    seen={}
    inputs={'source':set(),'preview':set(),'active':set()}
    runs=set()
    for entry in root.iterdir():
        need(entry.lstat().st_nlink==1)
        raw=read(entry,2048)
        doc=loads(raw,max_bytes=2048)
        need(raw==canonical(doc)+b'\n')
        actual,decision=doc['run'],doc['decision']
        need(pin(actual) and pin(decision))
        seen[entry.name]=fingerprint(raw)
        if entry.name==f'fresh-controller-run-{actual}.claim':
            need(doc==dict(role='controller',phase='run',run=actual,decision=decision,
                           floor=H3,reference=decision))
            if actual==run:need(decision==authority)
            runs.add(actual)
            continue
        need(set(doc)=={'run','seat','wire','decision'} and pin(doc['wire']) and doc['seat'] in SEATS)
        seat=doc['seat']
        labels=[k for k in inputs if entry.name==f'h4-fresh-{k}-{actual}-{seat}.claim']
        need(len(labels)==1)
        inputs[labels[0]].add((actual,seat))
    need(len(runs)==2 and run in runs and len(seen)==27)
    preview=inputs['preview']
    need(inputs['source']==preview and len(preview)==12 and
         len({r for r,s in preview})==3 and all((r,s) in preview for r in runs for s in SEATS))
    need(inputs['active']=={(run,SEATS[0])})
    active=root/f'h4-fresh-active-{run}-{SEATS[0]}.claim'
    need(loads(read(active,2048),max_bytes=2048)['decision']==rebuilt)
    need(set(seen)=={p.name for p in root.iterdir()} and
         all(fingerprint(read(root/n,2048))==v for n,v in seen.items()))
    expected=dict(role='owner',phase='renew',run=run,decision=authority,floor=H3,reference=retained)
    return dict(inventory=digest(seen),owner=fingerprint(canonical(expected)+b'\n'),
                activation=False)
