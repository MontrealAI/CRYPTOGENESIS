"""Mac side of a single approved active run. No host or firewall changes."""
from threading import Event
from community_guest_entry import Operator
from community_h5_policy import check,pin
from community_public_guard import live
from community_connect import connect
from community_publication import Publication
from community_broker import control,distribute
from community_window import Window
from community_watch import summary

def run(*,aws,plan,expected,archive,review,directory,transports,write,watch,
        settlement,publication,announce,client,server):
    check(pin(plan)==expected and len(set(id(x) for x in (watch,settlement,publication)))==3)
    baseline=summary(live(aws,plan,expected))
    failed=Event()
    def protected(run,stop):
        return (not failed.is_set() and run==baseline["run"] and stop==baseline["stop"]
                and all(x.window.stop==stop for x in (watch,settlement,publication)))
    window=Window(plan["run"],plan["stop"],protected)
    operator=Operator(window,write)
    def observe():
        window.guard()
        check(summary(live(aws,plan,expected))==baseline)
        window.guard()
    def stage_barrier(*args):
        observe()
        return operator.barrier(*args)
    def stage_phase(*args):
        observe()
        return operator.phase(*args)
    publisher=Publication(archive,directory,window,
        lambda feed,objects:distribute(publication,feed,objects))
    try:
        coordinator=connect(aws=aws,plan=plan,plan_pin=expected,window=window,
            archive=archive,review=review,directory=directory,transports=transports,
            watch=watch,settlement=settlement,failed=failed,announce=announce,
            stage_barrier=stage_barrier,stage_phase=stage_phase,publish=publisher,
            lookup=publisher.lookup,client=client,server=server)
        observe()
        control(publication,coordinator,window)
    finally:
        failed.set()
        for stream in (publication,settlement,watch):
            try:stream.close()
            except OSError:pass
