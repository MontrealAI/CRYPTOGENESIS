"""Ubuntu-only attended owner entry. Requires measured launch and independent pins.
Never accepts a vault path, source location or operator authority from a peer.
"""
import os,sys,time,resource
from pathlib import Path
from fresh_h45_link import binding,owner_connect,Window,need
from fresh_h45_locked_exchange import receive
from fresh_h45_cutover import custody
from fresh_h45_provider import digest
from fresh_h45_owner import Owner
from fresh_h45_claims import journal
from fresh_h45_exchange import local_session
from fresh_h45_journal import measured
from owner_local_h4 import private


def isolation():
    need(sys.stdin.isatty() and sys.stdout.isatty() and os.geteuid()!=0
         and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
         and resource.getrlimit(resource.RLIMIT_CORE)[0]==0)
    cg,=[s[3:] for s in Path('/proc/self/cgroup').read_text().splitlines() if s.startswith('0::')]
    path=Path('/sys/fs/cgroup')/cg.lstrip('/')/'memory.swap.max'
    need(path.read_text().strip()=='0')


def attend(*,stage,ip,run,stop,client,server,packet_pin,authority,funded,backend,
           ttl,claims,sponsor,confirm,observe,local_unlock,entry=None):
    """The local attendance adapter owns unlock, terminal input and cancellation.
    confirm must obtain independent authority for both the prior and rebuilt page.
    This function never exports the clear wallets or the local signer.
    """
    isolation()
    stage=private(stage)
    claims=private(claims)
    sponsor=private(sponsor)
    need(claims!=sponsor and time.time()<stop<=time.time()+1200)
    window=Window(stop,lambda:not os.path.lexists(stage/'STOP'))
    channel=binding(run,client,server,stop)
    bindings=measured(stage/'deps')
    peer=owner_connect(stage/'owner-link',ip,run,client,server,window)
    try:
        plan,decision,rows,raw,assets,locked=receive(peer,packet_pin,channel,funded,ttl,time.time)
        need(plan['run']==run and digest(decision)==authority and
             decision['channel']==channel and plan['stop']['at']==stop)
        need(callable(entry))
        print("LOCKED PACKET",locked,flush=True)
        def checked(pin,reports,actual,end):
            window.left()
            need(actual==run and end==stop and reports==decision['reports'])
            return confirm(pin,reports,actual,end) is True
        owner=Owner(funded,plan,decision,authority,ttl,backend,time.time,checked,
                    journal(claims,'owner',run,authority))
        # The local owner must see a valid renewal request before unlocking.
        from fresh_h45_exchange import parse,context,encode
        request=peer.read()
        msg=parse(request)
        ctx=context(run,authority,stop,0,msg['context']['challenge'])
        need(request==encode(dict(context=ctx,ref=authority,payload={})))
        owner.window()
        isolation()
        answer=local_session(owner,bindings,sponsor,local_unlock(),observe)
        owner.window()
        class First:
            def __init__(self):
                self.window=window
                self.first=request
            def read(self,*args):
                if self.first is None:
                    return peer.read(*args)
                result,self.first=self.first,None
                return result
            def write(self,data):
                peer.write(data)
            def close(self):
                peer.close()
        from fresh_h45_external import local
        def readback(stream,actual,height):
            local(stream,run,actual,height,ip,server,entry)
        custody(First(),owner,answer,decision,rows,raw,assets,checked,claims,readback)
    finally:
        peer.close()
