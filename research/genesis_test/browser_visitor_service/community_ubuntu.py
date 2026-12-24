"""Trusted Ubuntu entry for an already measured isolated launch. No remote paths."""
import os
import tempfile
from pathlib import Path
from community_window import LocalOwner, private_process, check
from community_owner_pipe import owner_loop


def local_binding(directory):
    """Measure the whole existing owner kit, load only the independent binder.
    The public admission adapter and legacy private courier share a module name.
    Never replace either entry in sys.modules or import the old grant flow.
    """
    import sys
    from owner.owner_session import DEPS
    from owner_local_h4 import private,read
    check(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    root=private(directory)
    check({p.name for p in root.iterdir()}==set(DEPS))
    name="operator_vault_binding.py"
    check(DEPS[name]=="82d7a0b0554249a2576baaccb2609811df6d51d2b7f8f81af8a659de78caca8f")
    data={k:read(root/k,1<<20,h,private_mode=False) for k,h in DEPS.items()}
    ns=dict(__name__="community_measured_binding",__file__=str(root/name))
    exec(compile(data[name],ns["__file__"],"exec"),ns)
    return ns["bind_sponsor"]


def launch(*, stage, source, vault, window, endpoint, directory, identities, abuse_check, protection_pin):
    """All arguments supplied by the measured local launcher, never the HTTP relay."""
    from owner_local_h4 import private, read, UNLOCK_SOURCE
    from fresh_h45_link import owner_connect, Window, binding
    def run():
        private(stage)
        check(set(endpoint)=={"ip","client","server","binding"})
        client,server=endpoint["client"],endpoint["server"]
        check(binding(window.run,client,server,window.stop)==endpoint["binding"])
        private(directory)
        check(callable(abuse_check))
        check(source.resolve(strict=True)==source and vault.resolve(strict=True)==vault)
        stamp=vault.lstat()
        check(stamp.st_nlink==1 and not stamp.st_mode & 0o077)
        from community_watch import bind_owner
        previous=window.protection
        watch=bind_owner(stage,endpoint,window.run,window.stop,protection_pin)
        def original(run,end):
            return previous(run,end) is True and watch(run,end) is True
        window.protection=lambda run,end: not os.path.lexists(stage/"STOP") and original(run,end)
        def active():
            window.guard()
            return not os.path.lexists(stage/"STOP")
        clock=Window(window.stop,active)
        binder=local_binding(stage/"deps")
        code=read(source,131072,UNLOCK_SOURCE,private_mode=False)
        stream=owner_connect(stage/"owner-link",endpoint["ip"],window.run,client,server,clock)
        def unlock():
            clock.left()
            print("Community 00001 | 25 + 14 TEST | 100 wallets maximum | STOP UTC epoch",window.stop)
            print("Run",window.run)
            check(input("Type OPEN to enable this protected window > ")=="OPEN")
            clock.left()
            current=vault.lstat()
            check(os.path.samestat(stamp,current) and stamp.st_ctime_ns==current.st_ctime_ns)
            ns=dict(__name__="measured_local_unlock_only",__file__=str(source))
            exec(compile(code,str(source),"exec"),ns)
            with tempfile.TemporaryDirectory(dir=stage) as gp:
                data=ns["unlock"](read(vault,524288),Path(gp))
            clock.left()
            return data
        try:
            from community_bootstrap import initial
            owner_inputs,rows=initial(stream,window,stage)
            from community_persistence import Evidence
            from community_owner_pipe import parse, LIMIT
            proof=Evidence(directory,window,owner_inputs["profile"],rows,identities)
            proof.record(owner_inputs["head"],owner_inputs["checkpoint"],parse(stream.read(LIMIT)))
            owner_inputs.update(directory=directory,evidence=proof.history,
                                committed=proof.committed,abuse_check=abuse_check)
            owner=LocalOwner(window,unlock=unlock,bind_sponsor=binder,**owner_inputs)
            clock.left()
            owner.persistence=proof
            owner_loop(stream,owner)
        finally:
            watch.failed.set()
            watch.stream.close()
            window.closed=True
            stream.close()
    private_process(window,run)
