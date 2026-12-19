from pathlib import Path
import sys
root=Path(sys.argv[1])
def sub(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
w=(root/'web/worker.js').read_text()
derive=Path('derive.js').read_text()
w=sub(w,'    if(guard)await guard.check()',derive+'    if(guard)await guard.check()')
Path('worker.js').write_text(w)
f=(root/'web/field.py').read_text()
f=sub(f,'    if op=="grant":','''    if op=="restore_owner":
        actor._fresh()
        if actor.keys is not None:
            raise ValueError("Already unlocked")
        keys=fresh()
        public=policy(keys)
        owner=visitor_id(public)
        account=actor.current.state["accounts"].get(owner)
        if not account or account["policy"]!=public:
            raise ValueError("Unrecognized owner")
        actor.keys,actor.owner=keys,owner
        return dict(owner=owner,balance=account["balance"],nonce=account["nonce"])
    if op=="grant":''')
Path('field.py').write_text(f)
s=(root/'trial.py').read_text()
s=sub(s,'root=Path(__file__).resolve().parent','root=Path(sys.argv[4]).resolve()')
s=s.replace("    active=list(voters.values())[:3]","    active=list(voters.values())[1:] if len(history['seals'])==3 else list(voters.values())[:3]").replace("range(60)","range(500)")
s=sub(s,'    browser=pw.chromium.launch','    def launch(): return pw.chromium.launch')
s=sub(s,'    stack.callback(browser.close)','''    browser=launch()
    stack.callback(browser.close)
    origin="https://first.invalid/"
    import secrets
    secret=secrets.token_bytes(32)''')
s=sub(s,"Promise.race([run(...a),","Promise.race([run(...(a[0]==='unlock'?[a[0],new Uint8Array(a[1]),a[2]]:a)),")
s=s.replace("'http://localhost/'",'origin')
s=sub(s,'            r.fulfill(path=f,','''            if f.name in ("field.py","worker.js"): f=Path.cwd()/f.name
            r.fulfill(path=f,''')
s=sub(s,'    grant=call(\'grant\')',"""    require(call('unlock',list(secret),cfg['chain']))
    grant=call('grant')""")
s=sub(s,"    require(page()('receipt',parts(),pins,txid)==check)",'''    browser.close()
    origin="https://second.invalid/"
    browser=launch()
    stack.callback(browser.close)
    require(page()('receipt',parts(),pins,txid)==check)
    latest=dict(pins,height=row["height"],tip=row["tip"],head=row["head"])
    restored=page()
    restored('recover',parts(),latest)
    require(restored('unlock',list(secret),cfg['chain']))
    owner=restored('restore_owner')
    require(owner==dict(owner=check['sender'],balance=84,nonce=1))
    fresh=restored('send','recipient',5)
    nextid=restored('identify',fresh)
    require(nextid!=txid)
    endrow,_=certify(fresh)
    second=page()('receipt',parts(),pins,nextid)
    require(second['sender']==owner['owner'] and second['amount']==5 and second['fee']==9 and second['tip']==endrow['tip'])
    require(page()('receipt',parts(),pins,txid)==check)
    save('restored',dict(owner=owner,first=check,second=second))''')
s=s[:s.index("    require(replay['tip']")]+'''    require(replay['tip']==endrow['tip'])
    for r,receipt,balance in zip(replay['rows'][-2:],[check,second],[84,70],strict=True):
        require(r['ids']==[receipt['id']] and r['settlements']==[receipt['settlement']])
        require(r['accounts'][owner['owner']][0]==balance and sum(v[0] for v in r['accounts'].values())==10000)
    save('history',data)
    save('pins',pins)
    save('replay',replay)
    print('PASS',txid,nextid)
'''
Path('trial.py').write_text(s)
