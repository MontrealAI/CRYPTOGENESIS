"""One public gateway process. Use only the prebound socket and authenticated pipes."""
import os,pwd,time
from threading import Lock,Event
from community_h5_policy import check
from community_broker import Edge
from community_gateway_bridge import gateway
from community_https import verified_ipv4_context, serve_pinned_ipv4

class Budget:
    """Global allowance for work on the controller stream. No visitor tracking."""
    def __init__(self,clock=time.monotonic):
        self.clock=clock
        self.last=clock()
        self.tokens=8
        self.lock=Lock()

    def __call__(self,kind,size):
        with self.lock:
            now=self.clock()
            check(now>=self.last and kind in ("status","grant","pay") and 0<size<=131072)
            self.tokens=min(8,self.tokens+4*(now-self.last))
            self.last=now
            cost=1 if kind=="status" else 4
            if self.tokens<cost:return False
            self.tokens-=cost
            return True

def run(*,listener,source,cert,key,run,client,server,stop,watch,settlement,
        publication,enabled,root,modules,module_pin,ip,room):
    try:
        account=pwd.getpwnam("sovereign-edge")
        check(account.pw_uid==os.geteuid()!=0 and account.pw_gid==os.getegid()!=0
              and set(os.getgroups())<={account.pw_gid})
        check(len({id(x) for x in (watch,settlement,publication)})==3)
        check(all(x.window.stop==stop for x in (watch,settlement,publication)))
        # The measured server field is the controller's independent DER leaf
        # digest. Refuse the wrong default certificate before either channel.
        check(enabled() is True and listener.getsockname()[1]==443 and time.time()<stop)
        verified_ipv4_context(cert,key,ip,server)
        check(enabled() is True and time.time()<stop)
        ready=Event()
        ready.set()

        def public(sock,protected,until):
            check(sock is listener and until==stop)
            def allowed():
                return protected() is True and time.time()<until
            edge=Edge(publication,allowed)
            app=edge.application(root,modules,module_pin,ip,room,Budget())
            check(edge.active())
            # After the handoff, recheck the exact context handed to HTTP.
            # Never reuse the owner channel for visitor requests.
            return serve_pinned_ipv4(sock,app,edge.active,until,chain=cert,key=key,
                    expected_origin="https://"+ip, expected_leaf_sha256=server)

        gateway(listener,source,cert,key,run,client,server,stop,watch,settlement,
                enabled,ready,public)
    finally:
        try:
            listener.close()
        finally:
            publication.close()
