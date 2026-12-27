"""Run the installed peer under disposable custody. All generated material is temporary."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing, contextmanager
from pathlib import Path
import json
import os
import secrets
import shutil
import socket
from socketserver import UnixStreamServer
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
import time

from cryptogenesis import (backup, codec, constitutional_test, founder_authority, genesis_ceremony,
                           history, history_renewal, ledger, peer_tls, wallet, wallet_sdk)
from qualification import device_broker, native_signer, peer_tls_fixture
from qualification.live_admission import submit
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
import authority_drill
from node import HERE, Supervisor, digest, need, observer
from node import replicate

SEATS = tuple(f"seat-{n}" for n in range(4))
EXTRA = "seat-4"
GOV = tuple(f"governor-{n}" for n in range(4))
PAYEES = tuple(f"payee-{n}" for n in range(4))
COMMAND = [sys.executable, "-ISB", str(HERE / "node.py")]


def create():
    crypto = StandardCrypto()
    allocation = {name: bps * 10**14 for name, bps in constitutional_test.ALLOCATION_BPS}
    accounts = (*allocation, *PAYEES, "fees")
    keys = {n: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
            for n in (*accounts, *SEATS, EXTRA, *GOV, authority_drill.HOLDER)}
    policies = {n: ledger.make_policy(k.values()) for n, k in keys.items()}
    genesis = ledger.make_genesis(
        {n: dict(balance=allocation.get(n, 0), policy=policies[n]) for n in accounts},
        {n: policies[n] for n in SEATS}, **authority_drill.enrollment(policies),
        pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
        governors={n: policies[n] for n in GOV}, native_asset=dict(symbol="TEST", decimals=9),
        native_fees=dict(collector="fees", transfer=9, registration=14),
        validator_economics=dict(share_bps=3333, payees=dict(zip(SEATS, PAYEES, strict=True))))
    return StandardNativeLedger(genesis, crypto), keys


def wait(check, label, seconds=55):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        value = check()
        if value:
            return value
        time.sleep(.08)
    raise RuntimeError("timeout: " + label)


def refuse(call, label):
    try:
        call()
    except ValueError:
        return
    raise RuntimeError("accepted: " + label)


class Witness:
    """A local unattended two-of-three renewal loop over independently replayed seals."""
    def __init__(self, root, initial):
        self.root, self.initial = root, initial
        self.policy, self.keys = history_renewal._fixture_policy(initial.chain_id, 1,
            ledger.PQ_ONLY_ALGORITHMS, initial.crypto)
        self.pin = history.policy_digest(self.policy)
        self.anchor = self.bundle = None
        self.count = 0
        self.stop = Event()

    def attest(self, chain):
        now = int(time.time())
        record = dict(schema=history.STATEMENT, chain_id=chain.chain_id, policy_digest=self.pin,
                      policy_version=1, height=chain.height, block_id=chain.tip,
                      state_root=chain.state_commitment(), issued_at=now, valid_until=now+180)
        bundle = history.assemble([history._sign(name, keys, record, self.policy, self.initial.crypto)
                                   for name, keys in list(self.keys.items())[:2]])
        anchor, _ = history.authenticate(self.policy, self.pin, bundle, at_unix=int(time.time()),
                                         previous=self.anchor, backend=self.initial.crypto)
        wallet.write_json(self.root / "checkpoint.json", bundle, replace=True)
        self.anchor, self.bundle = anchor, bundle
        self.count += 1

    def renew(self, seals):
        with closing(NativeHistory(self.initial.genesis, self.initial.chain_id, lambda h: seals[h-1])) as reader:
            while not self.stop.wait(.1):
                count = len(seals)
                if not count:
                    continue
                if count > reader.ledger.height:
                    reader.advance(count, ledger.block_id(seals[count-1]["native_block"]["body"]))
                    self.attest(reader.ledger)
                elif int(time.time()) >= self.anchor["issued_at"] + 3:
                    self.attest(reader.ledger)


@contextmanager
def broker(path, initial, seat, key, directory, witness, *, first):
    """Unix device boundary. TEST keys stay outside the validator processes."""
    alg = key.algorithm
    public = key.public_key
    journal = directory / seat / alg
    stop, ready = Event(), Event()

    def serve():
        read = seal_reader(directory.parent / seat / seat / "seals", sealed_store=True)
        with closing(NativeHistory(initial.genesis, initial.chain_id, read)) as native, \
             device_broker.SignerJournal(journal, initial.chain_id, seat, alg, public,
                                         initialize=first) as guard, guard.exclusive_broker():
            def current():
                state = wallet.read_json(directory.parent / seat / seat / "status.json")
                if state["height"] == 0:
                    need(not guard._certified_head() and witness.anchor is None, "rollback to origin")
                    return native.ledger
                bundle = wallet.read_json(witness.root / "checkpoint.json")
                anchor, _ = history.authenticate(witness.policy, witness.pin, bundle,
                    at_unix=int(time.time()), backend=native.ledger.crypto)
                return guard.observe_certified_head(native, state["height"], state["tip"], checkpoint=anchor)

            with UnixStreamServer(str(path), device_broker.DeviceHandler) as service:
                service.guard, service.current = guard, current
                service.client_uid = os.getuid()
                service.sign_device = lambda msg: native.ledger.crypto.sign(key, msg)
                service.timeout = .1
                ready.set()
                while not stop.is_set():
                    service.handle_request()

    with ThreadPoolExecutor(1) as pool:
        running = pool.submit(serve)
        try:
            wait(lambda: running.result() if running.done() else ready.is_set(), "device", 10)
            with device_broker.SignerJournal(journal, initial.chain_id, seat, alg, public) as second:
                def contend():
                    with second.exclusive_broker():
                        pass
                refuse(contend, "concurrent device broker")
            yield
        finally:
            stop.set()
            running.result()
            path.unlink(missing_ok=True)


class Fleet:
    def __init__(self, root, stack):
        self.root, self.stack = root, stack
        self.initial, self.keys = create()
        self.chain = self.initial
        self.witness = Witness(root, self.initial)
        self.members, self.pins, self.seals, self.devices = {}, {}, [], {}
        self.ids = (*SEATS, EXTRA)
        self.deadline = int(time.time()) + 600
        with ExitStack() as sockets:
            ports = {}
            for name in self.ids:
                listener = sockets.enter_context(socket.socket())
                listener.bind(("127.0.0.1", 0))
                ports[name] = listener.getsockname()[1]
            self.tls = peer_tls_fixture.lab_transport(root / "transport", ports)
        topology = dict(format="cryptogenesis.peer-topology.v1", chain_id=self.chain.chain_id,
            peers={n: dict(address=e.address, port=e.port, name=e.name, pin=e.pin)
                   for n, e in self.tls.endpoints.items()},
            observer_pins=[peer_tls.certificate_pin(self.tls.credentials[peer_tls_fixture.OBSERVER].certificate)])
        candidate = dict(schema="cryptogenesis.genesis-candidate.v1", genesis=self.chain.genesis,
                         chain_id=self.chain.chain_id, ports={n: ports[n] for n in SEATS})
        approvals = [genesis_ceremony.approve(candidate, self.chain.chain_id, role, name, self.keys[name])
                     for role, name in sorted(genesis_ceremony.consent_roles(self.chain))]
        bundle = dict(ports=candidate["ports"], chain_id=self.chain.chain_id, approvals=approvals)
        genesis_ceremony.verify_native_consents(self.chain, bundle)
        refuse(lambda: genesis_ceremony.verify_native_consents(self.chain,
               dict(bundle, approvals=approvals[:-1])), "missing consent")
        self.client = self.tls.client(peer_tls_fixture.OBSERVER)
        for n in self.ids:
            home = root / n
            (home / n).mkdir(parents=True, mode=0o700)
            for name, value in (("genesis", self.initial.genesis), ("consents", bundle), ("peers", topology)):
                wallet.write_json(home / (name + ".json"), value)
            credentials = self.tls.credentials[n]
            for name, src in (("ca.pem", credentials.ca), ("peer.pem", credentials.certificate),
                              ("peer-key.pem", credentials.key)):
                shutil.copyfile(src, home / name)
            wallet.write_json(home / "profile.json", dict(scope="disposable-constitutional-rc7", role=n,
                topology=digest(home / "peers.json"), ca=digest(home / "ca.pem"),
                chain=self.chain.chain_id, expiry=self.deadline))
            self.pins[n] = digest(home / "profile.json")
            self.route(n, self.keys[n], first=True)
        pool = stack.enter_context(ThreadPoolExecutor(1))
        self.watch = pool.submit(self.witness.renew, self.seals)
        stack.callback(self.close)

    def route(self, n, keys, *, first):
        devices = self.devices[n] = self.stack.enter_context(ExitStack())
        routes = {}
        for i, (alg, k) in enumerate(sorted(keys.items())):
            path = self.root / (n + str(i) + ".sock")
            devices.enter_context(broker(path, self.initial, n, k, self.root / "journals", self.witness, first=first))
            routes[alg] = dict(socket=str(path), uid=os.getuid(), public_key=k.public_key)
        registry = self.root / n / n / "signers-1.json"
        if first:
            wallet.write_json(registry, dict(schema=native_signer.SCHEMA, keys=routes))
        else:
            need(wallet.read_json(registry)["keys"] == routes, "restored broker routes")

    def command(self, mode, n):
        return [*COMMAND, mode, str(self.root / n), self.pins[n]]

    def start(self, *names):
        for n in names:
            need(n not in self.members, "duplicate")
            self.members[n] = subprocess.Popen(self.command("validator", n))
        for n in names:
            wait(lambda: self.status(n) and self.fetch(n, "/messages") is not None, n + " ready")

    def status(self, n):
        if self.watch.done():
            self.watch.result()
        proc = self.members[n]
        need(proc.poll() is None, n + " exited " + str(proc.returncode))
        path = self.root / n / n / "status.json"
        if path.exists():
            value = wallet.read_json(path)
            if value["pid"] == proc.pid:
                return value

    def stop(self, n, *, crash=False, hold=False):
        proc = self.members[n]
        if hold:
            subprocess.run(self.command("stop", n), check=True, stdout=subprocess.PIPE, timeout=15)
        elif crash:
            proc.kill()
        else:
            proc.terminate()
        code = proc.wait(timeout=15)
        del self.members[n]
        need(code == (-9 if crash else 0), f"unclean stop {n} code {code}")

    def close(self):
        self.witness.stop.set()
        for proc in self.members.values():
            if proc.poll() is None:
                proc.terminate()
        for proc in self.members.values():
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        self.watch.result()

    def fetch(self, n, route):
        return self.client.fetch(self.tls.endpoints[n], route)

    def intake(self, n, item):
        return submit(self.root / n / n, item, governed=True, standard=True)

    def collect(self, item, names):
        height = self.chain.height + 1
        states = [wait(lambda: self.status(n) if self.status(n)["height"] >= height else None,
                       n + " height " + str(height)) for n in names]
        seal = self.fetch(names[0], f"/certified/{height}")
        advanced = verify_certified(self.chain, seal)
        need(seal["native_block"]["body"]["transactions"] == [item]
             and len(seal["native_block"]["certificate"]) == 3 and
             any(s["sources"].get(str(height)) == "local-quorum" for s in states) and
             all(s["height"] == s["store_height"] == height and s["tip"] == advanced.tip for s in states),
             "peer convergence")
        self.chain = advanced
        self.seals.append(seal)
        wait(lambda: self.witness.anchor and self.witness.anchor["height"] == height or
             (self.watch.done() and self.watch.result()), "witness")
        print("Certified", height, file=sys.stderr, flush=True)
        return seal

    def include(self, item, names):
        need(self.intake(names[0], item)["accepted"], "failed admission")
        return self.collect(item, names)


def pay(fleet, vault, phrase, amount):
    chain = fleet.chain
    plan = wallet_sdk.prepare_transfer_handoff(chain, dict(schema=wallet_sdk.TRANSFER_HANDOFF,
        chain_id=chain.chain_id, actor="founder", recipient=wallet_sdk.address(chain.chain_id, "ecosystem"),
        amount=str(amount), fee="9"), "founder")
    approval = plan["review"]["request_id"]
    parts = vault.prove("owner", phrase, chain, plan["request"], approval, "authorize")
    return wallet_sdk.assemble(chain, plan["request"], approval, parts)


def handover(fleet):
    chain = fleet.chain
    outgoing = SEATS[-1]
    body = chain.transaction("replace_validator", "governance", dict(outgoing=outgoing, incoming=EXTRA,
        policy=ledger.make_policy(fleet.keys[EXTRA].values()), payee=PAYEES[-1]), valid_for=2)
    def sign(name, message):
        return wallet.sign_message(chain.crypto, fleet.keys[name], message)
    request = chain.transaction(founder_authority.KIND, authority_drill.HOLDER,
        dict(decision="authorize", action=body, through_height=chain.height+2,
             evidence=codec.digest("disposable-seat-review", body)))
    approvals = {name: sign(name, ledger.tx_message(body)) for name in GOV[:3]}
    replacement = ledger.envelope(body, proof=sign(EXTRA, ledger.proof_message(body)), approvals=approvals)
    refuse(lambda: chain.prepare_block([replacement]), "missing institutional permission")
    fleet.include(ledger.envelope(request, sign(authority_drill.HOLDER, founder_authority.message(request))), SEATS)
    weak = dict(replacement, approvals={n: approvals[n] for n in GOV[:2]})
    need(not fleet.intake(SEATS[0], weak)["accepted"], "insufficient governance")
    fleet.include(replacement, SEATS)
    need(outgoing in fleet.chain.state["retired_validators"] and EXTRA in fleet.chain.state["validators"],
         "handover failed")
    fleet.stop(outgoing, hold=True)
    check = subprocess.run(fleet.command("validator", outgoing), capture_output=True, timeout=15)
    need(check.returncode and b"HOLD" in check.stderr and b"STOP" in check.stderr, "durable stop")
    for alg, key in fleet.keys[outgoing].items():
        with device_broker.SignerJournal(fleet.root/"journals"/outgoing/alg, chain.chain_id, outgoing,
                                         alg, key.public_key, read_only=True) as retired:
            refuse(lambda: retired.require_seat(fleet.chain), "retired credential")
    fleet.start(EXTRA)
    wait(lambda: fleet.status(EXTRA)["height"] == 3, "new validator catch-up")
    state = fleet.status(EXTRA)
    need(state["initial_height"] == 0 and state["store_height"] == 3 and state["tip"] == fleet.chain.tip
         and state["active"] and set(state["sources"].values()) == {"peer-sync"}, "replacement sync")


def play(fleet):
    a, b, c, d = SEATS
    phrase = secrets.token_hex(32)
    owner = fleet.keys.pop("founder")
    ciphertext = backup._seal(codec.canonical(wallet.wallet_document(owner)), phrase)
    del owner
    vault = wallet_sdk.Vault(fleet.root / "restored", fleet.initial.crypto)
    vault.restore("owner", ciphertext, phrase)
    first = pay(fleet, vault, phrase, 7)
    supervisor = Supervisor(fleet.root / a, fleet.pins[a])
    pool = fleet.stack.enter_context(ThreadPoolExecutor(1))
    background = pool.submit(supervisor.run)
    fleet.stack.callback(supervisor.done.set)
    def child(previous):
        if background.done():
            background.result()
            raise RuntimeError("supervisor ended early")
        return supervisor.child if supervisor.child is not previous else None
    first_peer = fleet.members[a] = wait(lambda: child(None), "supervised launch")
    fleet.start(b)
    wait(lambda: fleet.status(a) and fleet.fetch(a, "/messages") is not None, "supervised readiness")
    bad = subprocess.run(fleet.command("validator", a), capture_output=True, timeout=15)
    need(bad.returncode and b"AlreadyLocked" in bad.stderr, "duplicate validator")
    queued = fleet.intake(a, first["envelope"])
    need(queued["accepted"] and queued["id"] == codec.digest("unified-live-transfer-v1", first["envelope"])
         and first["id"] == wallet_sdk.transaction_id(first["envelope"]), "queue and WALLET bindings")
    wait(lambda: fleet.fetch(b, "/transfer-intake") == [first["envelope"]], "two-peer delivery")
    fleet.stop(a, crash=True)
    fleet.members[a] = wait(lambda: child(first_peer), "unattended restart")
    wait(lambda: fleet.status(a) and fleet.fetch(a, "/messages") is not None, "restored intake")
    need(supervisor.restarts == 1, "supervisor restart count")
    reply = fleet.intake(a, first["envelope"])
    need(reply["duplicate"] and reply["id"] == queued["id"] and
         all(fleet.status(n)["height"] == 0 for n in (a, b)), "lost intake or minority finality")
    fleet.start(c, d)
    fleet.collect(first["envelope"], SEATS)
    peers = json.loads(subprocess.check_output(fleet.command("discover", a), timeout=20))
    need(peers == [b, c, d], "pinned peer discovery")
    from dataclasses import replace
    entry = fleet.tls.endpoints[a]
    need(fleet.client.fetch(replace(entry, pin="0"*64), "/messages") is None
         and fleet.client.fetch(replace(entry, name="wrong.cryptogenesis.test"), "/messages") is None
         and fleet.tls.client(peer_tls_fixture.UNLISTED).fetch(entry, "/messages") is None,
         "peer accepted unapproved TLS credentials")
    need(not fleet.intake(a, first["envelope"])["accepted"], "settled replay")
    old = fleet.witness.anchor
    wait(lambda: fleet.witness.anchor["issued_at"] > old["issued_at"], "same-height renewal")
    need(old["block_id"] == fleet.witness.anchor["block_id"], "renewal changed finality")
    handover(fleet)
    fleet.stop(b)
    # The replacement device session must retain the actual, separate signing journals.
    # No new journal initialization is permitted, even on a fresh service process.
    secret = secrets.token_hex(32)
    sealed = backup._seal(codec.canonical(wallet.wallet_document(fleet.keys.pop(b))), secret)
    fleet.devices[b].close()
    refuse(lambda: backup._open(sealed, secrets.token_hex(32)), "foreign backup credential")
    restored = wallet.validate_wallet(backup._open(sealed, secret), fleet.chain.crypto)
    need(ledger.make_policy(restored.values()) == fleet.chain.state["validators"][b], "broker restore policy")
    fleet.route(b, restored, first=False)
    current = (EXTRA, a, c)
    next_payment = pay(fleet, vault, phrase, 11)
    final = fleet.include(next_payment["envelope"], current)
    need(set(final["native_block"]["certificate"]) == set(current), "successor quorum")
    fleet.start(b)
    wait(lambda: fleet.status(b)["height"] == 4, "returning seat")
    need(fleet.status(b)["sources"]["4"] == "peer-sync" and fleet.status(b)["initial_height"] == 3,
         "returning seat continuity")
    for n in (a, b, c, EXTRA):
        fleet.stop(n, hold=True)
    background.result(timeout=10)
    return first["id"]


def wallet_readback(fleet, bundle, receipt):
    from cryptogenesis import archive, wallet_app
    folder = fleet.root / "wallet-reader"
    seals = folder / "seals"
    for i, seal in enumerate(fleet.seals, 1):
        wallet.write_json(seals / f"{i:08d}.json", seal)
    archive.write_archive(folder/"history.jsonl", fleet.initial.genesis,
                          [s["native_block"] for s in fleet.seals], crypto=fleet.initial.crypto)
    history_renewal.bootstrap(folder/"trust", folder/"history.jsonl", fleet.witness.policy,
                              fleet.witness.pin, bundle, at_unix=int(time.time()), minimum_height=4)
    app = wallet_app.WalletHistory(fleet.initial.genesis, seals, folder/"trust", fleet.initial.chain_id)
    try:
        proof = app.receipt(receipt)
        need(proof["height"] == 1 and app.ledger().tip == fleet.chain.tip, "desktop receipt continuity")
    finally:
        app.history.close()


def recover(fleet, receipt, destination):
    public = fleet.root / "archive"
    public.mkdir()
    bundle = wallet.read_json(fleet.root / "checkpoint.json")
    anchor, _ = history.authenticate(fleet.witness.policy, fleet.witness.pin, bundle,
        at_unix=int(time.time()), minimum_height=4)
    wallet_readback(fleet, bundle, receipt)
    binding = dict(chain=fleet.chain.chain_id, policy=fleet.witness.pin, payment=receipt, height=4, anchor=anchor)
    for k, v in {"genesis": fleet.chain.genesis, "checkpoint": bundle, "policy": fleet.witness.policy,
                 "anchor": binding, **{str(i): s for i, s in enumerate(fleet.seals, 1)}}.items():
        wallet.write_json(public / (k + ".json"), v)
    pin = digest(public / "anchor.json")
    observer(public, pin)
    refuse(lambda: observer(public, "0"*64), "foreign pins")
    fetched = fleet.root / "recovered"
    transfer = replicate(public, pin, fetched)
    # All validators are stopped. Remove the temporary public source before the cold reader.
    shutil.rmtree(public)
    restored = json.loads(subprocess.check_output([*COMMAND, "observer", fetched, pin,
                                                  "--restore", fleet.root / "new-reader"], timeout=90))
    need(restored["tip"] == fleet.chain.tip and restored["restored"], "wrong cold tip")
    if destination is not None:
        destination.mkdir(mode=0o700)
        for name in ["genesis.json", "policy.json", "checkpoint.json", "anchor.json",
                     *(f"{i}.json" for i in range(1, len(fleet.seals) + 1))]:
            wallet.write_json(destination / name, wallet.read_json(fetched / name))
        observer(destination, pin)
    wallet.write_json(fetched / "4.json", fleet.seals[0], replace=True)
    refuse(lambda: observer(fetched, pin), "replaced terminal certificate")
    return dict(transfer, cold=restored)


def run(destination=None):
    if destination is not None:
        need(destination.is_absolute() and destination.resolve() == destination
             and not destination.is_relative_to(HERE) and not os.path.lexists(destination),
             "fresh absolute proof destination outside installation")
    with TemporaryDirectory(prefix="omega-", dir="/tmp") as temp, ExitStack() as stack:
        fleet = Fleet(Path(temp), stack)
        receipt = play(fleet)
        fleet.witness.stop.set()
        fleet.watch.result()
        result = recover(fleet, receipt, destination)
        return dict(scope="single-host disposable constitutional TEST", release="8.8.8rc7", authorization="NONE",
                    mTLS=True, enrolled_peers=5, initial_validators=4, replaced=1, journal_brokers=10,
                    interrupted_intake_recovered=True, minority_held=True, receipt=receipt,
                    supervisor_restarts=1, wallet_history=True, encrypted_broker_restore=True,
                    witness_checkpoints=fleet.witness.count, witnessed_height=fleet.witness.anchor["height"],
                    ipfs=result, live_hours=0, independent_custody=False)
