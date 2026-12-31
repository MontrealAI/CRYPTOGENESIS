"""Fresh 20-seat TEST: exactly 13 responsive peers, no quorum/finality, then resume
same suspended fixture process to restore 14; exact payment settles once.
The earlier V4 origin remains untouched. Local common administration only.
"""
import argparse,os,signal,sqlite3,time
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
from threading import Thread
from http.server import ThreadingHTTPServer
from cryptogenesis import codec,wallet,ledger as L
from qualification.chained_peer import verify_seal
from qualification.distributed_peer import leader,check_packet
from qualification.round_transcript import _Rules
from committee_twenty_peer_v4 import prefix,PrefixHandler,TwentyCohort,run_twenty
from sustained_round_lab import SustainedTrial,need
from research.operational_sovereignty.engine import exercise as e
from hashlib import sha256

def write(root,name,obj):
    (root/name).write_bytes(codec.canonical(obj))

def fresh_partial(t,active,h,proposal):
    # Read-only observation of actual fixture-owned durable journals; no signer
    # database mutation or artificial votes. All 13 must produce native round votes.
    out={}
    for n in active:
        path=t.path/n/f'round-{h}.sqlite3'
        if not path.exists():return None
        try:
            with sqlite3.connect(f'file:{path}?mode=ro',uri=True,timeout=.1) as db:
                entries=db.execute('SELECT number,phase,proposal,signatures FROM votes ORDER BY number,phase').fetchall()
                anchor=db.execute('SELECT data FROM anchor WHERE id=1').fetchone()
        except sqlite3.Error:return None
        if not entries or anchor is None:return None
        need(all(p==0 for _,p,_,_ in entries),'PRECOMMIT_UNDER_SUBQUORUM')
        exact=[sig for number,phase,pin,sig in entries if number==0 and phase==0 and pin==L.block_id(proposal)]
        if len(exact)!=1:return None
        out[n]=dict(anchor=codec.loads(anchor[0]),packet=dict(kind='prevote',validator=n,round=0,proposal=L.block_id(proposal),signatures=codec.loads(exact[0])))
    return out

def preserve(t,root,h,names):
    snap=root/'peer-round-evidence'
    statuses=t.wait_height(names,h);write(snap,f'status-{h}.json',statuses)
    for n in names:
        raw=(t.path/n/'certificates'/f'{h}.json').read_bytes()
        need(codec.canonical(codec.loads(raw))+b'\n'==raw,'PEER_SEAL_WRITER_CANONICAL_NEWLINE')
        (snap/f'{h}-{n}.json').write_bytes(raw)
    return statuses

def finish_command(t,root,item,proposal,started,command_hash):
    before=t.ledger;h=before.height+1;active=tuple(sorted(t.cohort.members))
    need(sha256((t.commands/f'{h}.json').read_bytes()).hexdigest()==command_hash,'COMMAND_CHANGED')
    statuses=t.wait_height(active,h);seals=[wallet.read_json(t.path/n/'certificates'/f'{h}.json')['seal'] for n in active]
    advanced=[verify_seal(before,s,[proposal])for s in seals]
    need(all(l.tip==advanced[0].tip and l.state==advanced[0].state for l in advanced),'PEER_DIVERGENCE')
    need(all(v['tip']==advanced[0].tip and v['state_root']==advanced[0].state_commitment()for v in statuses),'PEER_STATUS_DIVERGENCE')
    selected=seals[0];block=selected['native_block']
    need(block['body']==proposal and set(block['certificate'])==set(active),'ORIGINAL_EXACT_CERTIFICATE')
    changed=deepcopy(selected);changed['native_block']['certificate'].pop(next(iter(block['certificate'])))
    try:verify_seal(before,changed)
    except (ValueError,L.LedgerError):t.failures.append(dict(height=h-1,test='actual native certificate with subquorum refused'))
    else:raise ValueError('SUBQUORUM_ACCEPTED')
    receipt=before.commit(block);t.seals.append(selected)
    write(root,str(h),dict(block=block,receipt=receipt,state=before.state));write(root,f'seal-{h}.json',selected)
    t.round_events.append(dict(height=h,kind=item['body']['kind'],round=selected['precommits']['round'],participants=list(active),pids={v['identity']:v['pid'] for v in statuses},sources={v['identity']:v['sources'][str(h)] for v in statuses},tip=before.tip,elapsed_milliseconds=round((time.monotonic()-started)*1000)))
    print('RESTORED_THRESHOLD_CERTIFIED',h,'round',selected['precommits']['round'],active,flush=True)
    return receipt

def main(root,source):
    t=prefix(root,source);h=t.ledger.height;tip=t.ledger.tip;roster=tuple(sorted(t.ledger.state['validators']))
    need(h==36 and len(roster)==20 and t.ledger.quorum==14,'PREFIX_SCOPE')
    server=ThreadingHTTPServer(('127.0.0.1',0),PrefixHandler)
    server.blocks={f'/prefix/{i}':codec.canonical(e.read(root/str(i))['block']) for i in range(1,h+1)}
    Thread(target=server.serve_forever,daemon=True).start()
    t.seals=[];t.round_events=[];t.commands=root/'intents';t.commands.mkdir(mode=0o700)
    t.read_status=SustainedTrial.read_status.__get__(t);t.wait_height=SustainedTrial.wait_height.__get__(t);t.submit_round=SustainedTrial.submit_round.__get__(t)
    scenario=dict(prefix_port=server.server_port,prefix_height=h,prefix_tip=tip,terminal=38,round_wait=45)
    try:
      with TemporaryDirectory(prefix='native-twenty-threshold-fixture-') as tmp:
        t.path=Path(tmp)
        with TwentyCohort(t.path,t.bound,str(t.commands.resolve()),{n:t.keys[n] for n in roster},scenario,runner=run_twenty) as c:
            t.cohort=c;started=time.monotonic();c.start(roster);statuses=t.wait_height(roster,h)
            for n in roster:
                b=wallet.read_json(t.path/n/'bootstrap.json');need(b['received_blocks']==h and b['tip']==tip,'BOOTSTRAP');write(root,f'bootstrap-{n}.json',b)
            boot_ms=round((time.monotonic()-started)*1000);print('ALL_BOOTSTRAPS',len(statuses),boot_ms,flush=True)
            snap=root/'peer-round-evidence';snap.mkdir(mode=0o700);write(snap,'bootstrap-status.json',statuses)
            proposer=leader(roster,0,h+1);offline=tuple(n for n in roster if n!=proposer)[:6]
            for n in offline:c.stop_role(n)
            live=tuple(sorted(c.members));need(len(live)==14,'RESTORED_COHORT')
            pause=next(n for n in live if n!=proposer);process=c.members[pause][0];pid=process.pid
            need(process.is_alive() and pid!=os.getpid(),'OWNED_PEER_PROCESS')
            responsive=tuple(n for n in live if n!=pause);need(len(responsive)==13 and proposer in responsive,'SUBQUORUM_COHORT')
            # Suspend this exact fixture-owned child before the first peer action.
            os.kill(pid,signal.SIGSTOP)
            try:
                signed=t.add_native(t.ledger.transaction('transfer','registryagent',dict(to='registryvisitor',amount=20,fee=9)))
                proposal=t.ledger.prepare_block([signed]);command=dict(parent=tip,height=h+1,intent=signed,timestamp=proposal.get('timestamp'))
                path=t.commands/f'{h+1}.json';wallet.write_json(path,command,replace=False);raw=path.read_bytes()
                need(raw==codec.canonical(command)+b'\n','COMMAND_NATIVE_WRITER')
                (root/'original-command.json').write_bytes(raw);command_hash=sha256(raw).hexdigest()
                c.start_rounds.value=1;started=time.monotonic()
                partial=c.wait(lambda:fresh_partial(t,responsive,h+1,proposal),'actual 13 durable prevotes')
                rules=_Rules.from_certified_parent(t.ledger,[proposal])
                for n,row in partial.items():
                    need(row['anchor']==dict(fixture=rules.anchor,validator=n),'JOURNAL_ANCHOR')
                    check_packet(rules,row['packet'])
                # Observe actual lack of finality after all 13 signed prevotes.
                observed=t.wait_height(live,h);time.sleep(2)
                again=fresh_partial(t,responsive,h+1,proposal);need(again==partial,'PARTIAL_CHANGED')
                observed2=t.wait_height(live,h)
                need(observed2==observed and all(not (t.path/n/'certificates'/f'{h+1}.json').exists() for n in live),'SUBQUORUM_MUTATED_LEDGER')
                hold=dict(scope='same live fixture process suspended before exact signed command; 13 distinct actual durable prevotes, no precommit or native seal under quorum',command_sha256=command_hash,proposal=L.block_id(proposal),paused= pause,paused_pid=pid,stopped=list(offline),responsive=list(responsive),active_roster=list(roster),quorum=14,partial=partial,status_before_resume=observed2,observation_milliseconds=round((time.monotonic()-started)*1000),extra_stable_observation_milliseconds=2000,tip=tip,height=h)
                write(root,'subquorum-hold.json',hold);print('SUBQUORUM_HELD',len(partial),pid,flush=True)
            finally:os.kill(pid,signal.SIGCONT)
            need(process.pid==pid and process.is_alive(),'SAME_PROCESS_RESUME')
            receipt=finish_command(t,root,signed,proposal,started,command_hash)
            first=preserve(t,root,37,live)
            need(next(x for x in first if x['identity']==pause)['pid']==pid,'SAME_STORE_PROCESS')
            t.refuse('original signed payment cannot be charged twice',lambda:t.ledger.prepare_block([signed]))
            t.submit_round(t.add_native(t.ledger.transaction('transfer','registryvisitor',dict(to='registryagent',amount=21,fee=9))),interrupt=True)
            final=preserve(t,root,38,live)
            result=dict(scope='fresh H1-36 direct certified prefix; actual 13-of-20 subquorum and same-process resume to 14 then actual peer H37/H38; single local administration',prefix_height=h,prefix_tip=tip,height=t.ledger.height,origin=t.origin,tip=t.ledger.tip,bootstrap_milliseconds=boot_ms,bootstrap_peer_count=20,active_peer_count=14,round_wait_seconds=45,offline=list(offline),paused=pause,paused_pid=pid,subquorum_responsive=13,rounds=t.round_events,original_command_sha256=command_hash,original_receipt=receipt,final=final,refusals=t.failures,supply_atoms=sum(x['balance'] for x in t.ledger.state['accounts'].values()))
            need(result['supply_atoms']==10**18,'SUPPLY');write(root,'summary.json',result)
    finally:server.shutdown();server.server_close()
    print('THRESHOLD_PEER_NATIVE_PASS',t.ledger.height,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);a=p.parse_args();main(a.root,a.source)
