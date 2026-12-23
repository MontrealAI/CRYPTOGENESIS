"""One closed manifest exchange after renewal, before opening Safari.
The gateway sees only public digests. Local approval comes from a separate
measured reconstruction, never from the controller's proposed digest.
"""
from fresh_h45_link import fingerprint,need
from fresh_h45_relay import encode,parse,serve
from fresh_h45_handoff import owner_first,inherited
import re


def frame(run,prior,stop,final,build,phase):
    need(all(type(x) is str and re.fullmatch('[0-9a-f]{64}',x)
             for x in (run,prior,final,build)) and len({run,prior,final,build})==4
         and type(stop) is int and stop>0 and phase in ('compare','accepted','open'))
    return encode(dict(schema='community-h45-cutover/1',run=run,prior=prior,
                       stop=stop,final=final,build=build,phase=phase))


def exchange(stream,plan,prior,approval):
    args=(plan['run'],prior,plan['stop']['at'],approval,plan['gateway_build'])
    need(stream.window.stop==args[2])
    stream.write(frame(*args,'compare'))
    need(stream.read(1024)==frame(*args,'accepted'))
    return frame(*args,'open')


def crossing(control,peer,run,prior,stop,manifest):
    need(control.window.stop==peer.window.stop==stop)
    raw=control.read(1024)
    item=parse(raw)
    args=(run,prior,stop,item['final'],item['build'])
    need(raw==frame(*args,'compare') and measured(manifest)==args[4])
    peer.write(raw)
    hosted=manifest.read_bytes()
    need(fingerprint(hosted)==args[4])
    peer.write(hosted)
    accepted=peer.read(1024)
    need(accepted==frame(*args,'accepted'))
    control.write(accepted)
    need(control.read(1024)==frame(*args,'open') and measured(manifest)==args[4])
    return args[3:]


def measured(path):
    import stat
    st=path.lstat()
    need(path.resolve(strict=True)==path and stat.S_ISREG(st.st_mode)
         and st.st_uid==0 and not st.st_mode&0o022 and st.st_nlink==1 and 0<st.st_size<=16384)
    return fingerprint(path.read_bytes())


def gateway(control,address,mac,cert,key,run,client,server,channel,prior,manifest,start,close):
    window=control.window
    try:
        with inherited(address) as listener:
            peer=owner_first(listener,mac,cert,key,run,client,server,window,channel)
            from fresh_h45_locked_exchange import relay
            try:
                relay(control,peer,run,prior)
            except BaseException:
                peer.close()
                raise
            def compare():
                return crossing(control,peer,run,prior,window.stop,manifest)
            from fresh_h45_external import relay as readback
            serve(control,peer,run,prior,window.stop,compare,
                  lambda build:start(listener,build),close,readback)
    finally:
        control.close()


def custody(peer,owner,answer,decision,rows,original,assets,confirm,claims,readback):
    from fresh_h45_exchange import parse as native
    from fresh_h45_rebind import transition,advance_local
    from fresh_h45_claims import journal
    from fresh_h45_provider import digest
    try:
        prior=owner.authority
        need(owner.phase=='renew' and peer.window.stop==owner.stop and digest(decision)==prior)
        result=answer(peer.read())
        renewed=native(result)['result']
        peer.write(result)
        # Independently reconstruct from local inputs before reading the offer.
        from fresh_h45_reconstruct import rebuild as reconstruct
        raw=reconstruct(original,owner.plan,assets,digest(owner.funded['retained']),digest(renewed))
        # Communicate the independently reconstructed digest before the
        # controller can issue its compare frame. Never accept an echoed pin.
        from fresh_h45_provider import inspect
        local_plan=dict(owner.plan,gateway_build=fingerprint(raw))
        local_decision=dict(decision,plan=inspect(local_plan)['plan_sha'])
        print("REBUILT DECISION",digest(local_decision),flush=True)
        offer=peer.read(1024)
        hosted=peer.read(16384)
        proposed=transition(owner.funded,owner.plan,decision,prior,rows,original,renewed,
                            owner.backend,hosted,raw,int(owner.clock()))
        plan,new=proposed
        approval=digest(new)
        args=(owner.run,prior,owner.stop,approval,plan['gateway_build'])
        need(offer==frame(*args,'compare'))
        advance_local(owner,proposed,approval,rows,confirm,journal(claims,'owner',owner.run,approval))
        peer.write(frame(*args,'accepted'))
        readback(peer,raw,3)
        for i in range(1,4):
            peer.write(answer(peer.read()))
            if i>=2:readback(peer,raw,i+2)
    finally:
        peer.close()


class Gate:
    """Controller interlock. Release the frame only after native restoration."""
    def __init__(self,stream,edge):
        self.stream,self.edge=stream,edge
        self.phase='closed'

    def arm(self,plan,prior,approval):
        need(self.phase=='closed')
        self.phase='hold'
        self.command=exchange(self.stream,plan,prior,approval)
        self.phase='armed'

    def open_once(self,tip,stop):
        from fresh_h45_provider import H3
        previous,self.phase=self.phase,'hold'
        need(previous=='armed' and tip==H3 and stop==self.stream.window.stop)
        self.stream.window.left()
        self.stream.write(self.command)
        need(self.edge.open_once(tip,stop) is True)
        self.phase='open'
        return True

    def read_once(self,name,stop):
        need(self.phase=='open')
        return self.edge.read_once(name,stop)

    def promote(self,*args):
        need(self.phase=='open')
        return self.edge.promote(*args)

    def close(self):
        self.phase='hold'
        self.edge.close()
