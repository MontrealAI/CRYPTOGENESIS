"""Signer-free TEST probe for the two missing seals on 250 attempt 3.

This cannot participate in a campaign. Only public history and new temporary
loopback transport certificates are used. No private index or journal is read.
"""
from contextlib import ExitStack, closing
from hashlib import sha256
import json
import platform
import os
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic_ns, process_time_ns, sleep

sys.path.insert(0,str(Path(__file__).resolve().parent))
import ladder_index
import rotation_readback
import restart_probe as rp
from cryptogenesis.codec import canonical
from cryptogenesis.ledger import block_id
from qualification import component_transport as wire
from qualification.peer_tls_fixture import lab_transport, OBSERVER
from qualification.remote_component_consensus import IDLE_POLL
from subset_replay import checkpoint, proofs, wallet

INDEX="022e142335776467784495d3f7536f08f000004b79ab684dc77b10af6bee3723"
ROLE="seat-117"
PROVIDER="seat-158"
HEIGHT=498


def need(ok,why):
    if not ok:
        raise ValueError(why)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def clock():
    return monotonic_ns(), process_time_ns()


def delta(a,b):
    return dict(wall_ns=b[0]-a[0],process_cpu_ns=b[1]-a[1])


def fixture(root,src,genesis,lib,audit,budget):
    # Reconstruct the public nonfounder index shape. The original installed
    # store validates its anchor against the fully replayed h494 state on open.
    role=root/ROLE
    role.mkdir(mode=0o700)
    db=rp.component.ComponentBlockStore(role/"native",genesis,crypto=rp.component.ComponentCrypto(lib))
    serves={}
    try:
        db.db.execute("BEGIN IMMEDIATE")
        for h in range(1,501):
            name=f"{h:08d}"
            entry=src/"seals"/name
            scope=wallet.read_json(entry/"manifest.json")["anchor"]
            need(scope["height"]==h and scope["chain_id"]==audit["checkpoint"]["chain_id"],"wrong seal")
            record=proofs.load(entry,"seal",scope)
            native=record["seal"]["native_block"]
            tip=block_id(native["body"])
            if h>HEIGHT:
                serves[h]=proofs.prepare(dict(source="peer-sync",seal=record["seal"]),"seal",scope)
                continue
            budget.publish(role/"seals"/name,proofs.prepare(record,"seal",scope))
            ref=db.reference+sha256(canonical(native)).hexdigest()
            db.db.execute("INSERT INTO blocks VALUES (?,?,?)",(h,tip,ref))
            if h==494:
                anchor=dict(validator=ROLE,height=h,tip=tip)
                db.db.execute("INSERT INTO metadata VALUES ('validator',?)",(ROLE,))
                db.db.execute("INSERT INTO metadata VALUES ('membership_bootstrap',?)",(canonical(anchor).decode(),))
        need(tip==audit["checkpoint"]["tip"],"wrong h500 input")
        db.db.execute("COMMIT")
    finally:
        db.close()
    need(digest(role/"seals/00000498/manifest.json")==audit["retained_certificate_sha256"],"wrong h498 seal")
    need(not any((role/"seals"/f"{h:08d}").exists() for h in serves),"not a cold gap")
    return serves


def poison(cache,serves):
    missing=serves[499].pages
    damaged=serves[500].pages
    key=next(k for k in damaged if all(cache.slot(k)!=cache.slot(m) for m in missing))
    cache.slot(key).write_bytes(bytes(len(damaged[key])))
    need(cache.read(key,len(damaged[key])) is None,"corruption accepted")
    need(all(not cache.slot(m).exists() for m in missing),"first seal already present")
    return key


def sources(ctx,root,serves):
    # Only these fresh, private loopback addresses are dialled. Never dial
    # archived operator addresses. The first provider has no listener.
    sockets={}
    names=(PROVIDER,"seat-169","seat-208","seat-42")
    for role in names:
        sock=ctx.enter_context(socket.socket())
        sock.bind(("127.0.0.1",0))
        sockets[role]=sock
    tls=lab_transport(root/"tls",{name:s.getsockname()[1] for name,s in sockets.items()})
    pages={k:v for obj in serves.values() for k,v in obj.pages.items()}
    manifests={n:canonical(obj.manifest) for n,obj in serves.items()}
    def serve(path,page,seal):
        if seal is not None:
            return manifests.get(int(seal[1]))
        if page is not None:
            return pages.get(page[1])
        return None
    for name in names[1:]:
        server=ctx.enter_context(tls.server(name,sockets[name],wire.ComponentHandler))
        server.component_read=serve
        thread=Thread(target=server.serve_forever,kwargs={"poll_interval":.05})
        thread.start()
        ctx.callback(thread.join)
        ctx.callback(server.shutdown)
    return tls


def check_pulls(pulls):
    for h in (499,500):
        need((h,PROVIDER) in pulls and any(n==h and r!=PROVIDER for n,r in pulls),"missing provider probe")


def probe(public,lib):
    need(digest(lib)=="95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab","provider drift")
    need(ladder_index.index(public,INDEX)==INDEX,"wrong original evidence")
    rotation_readback.install(public)
    src=public/"stage-250/native"
    audit=wallet.read_json(src/"cold-proof-recovery.json")
    genesis=wallet.read_json(src/"genesis.json")
    need(genesis["native_asset"]["symbol"]=="TEST" and "financial_authority" not in genesis
         and ROLE not in genesis["validators"] and audit["returning_role"]==ROLE
         and audit["unavailable_provider"]==PROVIDER and audit["refetched_seals"]==2
         and audit["corrupt_proof_refused"] is True and audit["checkpoint"]["height"]==500,"wrong TEST receipt")
    topology=src/"contacts/topology.json"
    peers=rp.read_component_topology(topology,digest(topology),audit["checkpoint"]["chain_id"]).endpoints
    with TemporaryDirectory() as folder, ExitStack() as ctx:
        setup=clock()
        root=Path(folder)
        pool=root/"proofs"
        pool.mkdir(mode=0o700)
        plan=rp.reservation(src,500,root)
        rp.SharedProofReservation.create(pool,plan["capacity"])
        budget=ctx.enter_context(closing(rp.SharedProofReservation(pool,plan["capacity"])))
        serves=fixture(root,src,genesis,lib,audit,budget)
        cache=wire.SharedPageCache(root/"cache")
        broken=poison(cache,serves)
        tls=sources(ctx,root,serves)
        server=rp.PeerTLSServer.__new__(rp.PeerTLSServer)
        server.sealed,server.allowed_clients,server.wire_pin={},peers[ROLE].pins(),None
        print("temporary index and gap ready",file=sys.stderr,flush=True)
        start=clock()
        node=ctx.enter_context(closing(rp.ObservedComponentNode(ROLE,root,genesis,None,server,peers,
            memory_library=lib,fetch=None,governed=True,coalesced_poll=True,adaptive_poll=True,
            idle_poll=IDLE_POLL,bounded_follower_sync=True,shared_certified_pool=pool,
            shared_page_cache=cache.root,public_proof_reservation=budget)))
        opened=clock()
        before=node.crypto.verification_calls
        initial=wallet.read_json(root/ROLE/"status.json")
        need(initial["tip"]==node.ledger.tip and initial["height"]==498 and initial["active"] is False,
             "incomplete retained head")
        need(node.ledger.height==HEIGHT and node.store.ledger.height==HEIGHT and not node.active
             and node.restart_cost["indexed_verified"]==HEIGHT and node.store.keys is None
             and node.restart_cost["store_reused"],"incomplete returning worker")
        need(set(node.ledger._state["validators"])==set(tls.endpoints),"wrong supplying committee")
        node.enable_framed(server,tls.client(OBSERVER),tls.endpoints)
        node.certificate_neighbors=tuple(tls.endpoints)
        pulls=[]
        real=node.inbound.discovery
        def logged(endpoint,scope,kind):
            role=next(k for k,v in tls.endpoints.items() if v==endpoint)
            pulls.append((scope["height"],role))
            return real(endpoint,scope,kind)
        node.inbound.discovery=logged
        for h in (499,500):
            node.poll()
            need(node.ledger.height==h and not node.active and node.store.keys is None,"missed or active role")
            if h==499:
                one=clock()
                sleep(node.wait_interval())
        status=wallet.read_json(root/ROLE/"status.json")
        end=clock()
        check_pulls(pulls)
        need(node.crypto.verification_calls>before and node.ledger.height==500,"no fresh checks")
        need(checkpoint(node.ledger)==checkpoint(node.store.ledger)==audit["checkpoint"]
             and status["tip"]==node.ledger.tip and status["height"]==500 and status["active"] is False
             and node.restart_cost["wallet_calls"]==0,"wrong signed outcome")
        need(cache.read(broken,len(serves[500].pages[broken]))==serves[500].pages[broken],"bad page not replaced")
        need(digest(root/ROLE/"seals/00000498/manifest.json")==audit["retained_certificate_sha256"],"history changed")
        need(ladder_index.index(public,INDEX)==INDEX,"archive changed during probe")
        return dict(run=49030351092,inventory=INDEX,source_sha256=digest(Path(__file__)),
            scope="isolated returning role, temporary public index and local TLS endpoints",
            role=ROLE,unavailable=PROVIDER,proofs=plan,original_recovery_ms=audit["recovery_ms"],
            setup=delta(setup,start),affinity=sorted(os.sched_getaffinity(0)),python=platform.python_version(),
            opening_status=initial["tip"],provider_sha256=digest(lib),engine_files_verified=922,
            decision="HOLD",within_30s=end[0]-start[0]<=30_000_000_000,
            indexed=node.restart_cost["indexed_verified"],opening=delta(start,opened),
            first=delta(opened,one),second_including_wait=delta(one,end),recovery=delta(start,end),
            verification_ns=node.restart_cost["verification_ns"],proof_load_ns=node.restart_cost["proof_load_ns"],
            opening_calls=before,verification_calls=node.crypto.verification_calls,
            backend_cpu_ns=node.crypto.verification_backend_cpu_ns,discovery=sorted(pulls),
            metrics=node.inbound.metrics,damaged_page_replaced=broken,checkpoint=checkpoint(node.ledger),
            wallet_calls=0,private_journal_checked=False,qualification_credit=False,dispatch=False)


if __name__=="__main__":
    need(sys.flags.isolated and __debug__,"isolated Python required")
    print(json.dumps(probe(Path(sys.argv[1]),Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])),sort_keys=True,indent=2))
