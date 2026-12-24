"""Compose the original H5 private seats and authenticated owner channels."""
from pathlib import Path
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis import wallet
from qualification.unified_rules import StandardNativeLedger
from qualification.unified_network import verify_certified
from community_h5_policy import check,pin,validate_head
from community_h5_guest import expected
from community_seat_transport import RemoteSeat
from community_public_round import PublicRound,SEATS
from community_cohort import Cohort
from community_public_coordinator import Coordinator
from community_watch import controller_watch
from fresh_h45_link import binding
from recover_h5 import recover


def connect(*,aws,plan,plan_pin,window,archive,review,directory,transports,
            watch,settlement,failed,announce,stage_barrier,stage_phase,
            publish,lookup,client,server):
    check(pin(plan)==plan_pin and window.run==plan["run"] and window.stop==plan["stop"])
    check(set(transports)==set(SEATS))
    cfg=plan["cloud"]
    seats=plan["seats"]
    check(set(seats)==set(SEATS) and {seats[s]["instance"] for s in SEATS}==
          set(cfg["hosts"])-{cfg["gateway"]})
    profile,rows=recover(Path(archive))
    backend=OpenSSLCrypto()
    head=StandardNativeLedger(profile["genesis"],backend)
    for seal,cp in rows:
        window.guard()
        head=verify_certified(head,seal)
    check(head.height==5)
    validate_head(head)
    channels,ids,reports={},{},{}
    for seat in SEATS:
        window.guard()
        placement=seats[seat]
        host=cfg["hosts"][placement["instance"]]
        check(host["devices"]=={"/dev/sdf":placement["volume"],"/dev/sda1":placement["root_volume"]})
        device=pin(dict(volume=placement["volume"]))
        roster,row=expected(seat,head,profile,cp,Path(review))
        ids[seat]=row["identity"]
        reports[seat]=pin(row)
        frames,disconnect=transports[seat]
        channels[seat]=RemoteSeat(window,seat,device,frames,disconnect)
    rounds=PublicRound(directory,channels,ids,row["profile"],row["package_sha256"],window.stop)
    def consume(barrier,seat,report):
        window.guard()
        check(barrier==cohort.barrier and report==reports[seat])
        wallet.write_json(directory/("attached-"+seat+".claim"),dict(barrier=barrier,report=report))
    cohort=Cohort(rounds,head,profile,backend,window,reports,consume,stage_phase)
    check(stage_barrier(window.run,cohort.barrier,reports.copy()) is True)
    watch_pin=controller_watch(aws,plan,plan_pin,backend,watch,failed)
    check(not failed.is_set())
    endpoint=dict(ip=plan["gateway_ip"],client=client,server=server,
        binding=binding(window.run,client,server,window.stop))
    descriptor=dict(schema="community-public-owner-launch/1",run=window.run,stop=window.stop,
                    endpoint=endpoint,identities=ids,protection_pin=watch_pin)
    announce(pin(descriptor),descriptor)
    window.guard()
    coordinator=Coordinator.first_window(stream=settlement,archive=Path(archive),
        cohort=cohort,retained=cp,publish=publish,phase=stage_phase,lookup=lookup)
    check(not failed.is_set())
    coordinator.restore(roster,cp,head.tip)
    window.guard()
    check(not failed.is_set() and coordinator.state=="ready")
    return coordinator
