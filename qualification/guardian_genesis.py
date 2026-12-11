"""Qualify enrollment, live observation and retirement against actual TEST operators."""

from argparse import ArgumentParser
from contextlib import ExitStack, closing
from dataclasses import asdict
from hashlib import file_digest
import json
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep, time
from unittest.mock import patch

from cryptogenesis import genesis_ceremony, governance, guardian_service, guardian_test, ledger, wallet
from cryptogenesis import history as witness_history
from cryptogenesis.guardian_recovery import SCHEMA as RECOVERY_SCHEMA
from cryptogenesis.codec import digest as commitment
from cryptogenesis.peer_tls import PeerClient, certificate_pin
from cryptogenesis.validator_status import verify
from . import proof_components
from .component_operator import HEAD_PATH
from .component_topology import FORMAT
from .consensus_scale_ramp import checkpoint, source_identity
from .live_admission import submit
from .peer_tls_fixture import OBSERVER, lab_transport
from .unified_network import StandardCrypto
from .unified_rules import StandardNativeLedger
from .validation_transcendence import require


def digest(path):
    with Path(path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def wait_for(probe, description, seconds=100):
    deadline = monotonic() + seconds
    while monotonic() < deadline:
        result = probe()
        if result:
            return result
        sleep(.2)
    raise RuntimeError(f"timed out waiting for {description}")


def reserve(names):
    with ExitStack() as stack:
        ports = {}
        for name in names:
            sock = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_STREAM))
            sock.bind(("127.0.0.1", 0))
            ports[name] = sock.getsockname()[1]
        return ports


def witnessed_targets(output, private, crypto, earlier, terminal):
    keys = {f"recovery-witness-{index}": wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
            for index in range(1, 3)}
    policy = {"schema": witness_history.POLICY, "chain_id": terminal["chain_id"], "version": 1,
              "witness_threshold": 2, "minimum_height": earlier["height"], "maximum_age_seconds": 180,
              "witnesses": {name: {"threshold": 2, "keys": {family: key.public_key for family, key in pairs.items()}}
                            for name, pairs in keys.items()}}
    pin = witness_history.policy_digest(policy)
    issued = int(time())

    def sign(target, path):
        statement = {"schema": witness_history.STATEMENT, "policy_digest": pin, "policy_version": 1,
                     "chain_id": target["chain_id"], "height": target["height"], "block_id": target["tip"],
                     "state_root": target["state_root"], "issued_at": issued, "valid_until": issued + 180}
        message = witness_history.checkpoint_message(statement)
        witness = {"schema": witness_history.BUNDLE, "statement": statement,
                   "approvals": {name: wallet.sign_message(crypto, pairs, message) for name, pairs in keys.items()}}
        wallet.write_json(path, witness)
        return witness

    policy_path = output / "recovery-witness-policy.json"
    previous = output / "recovery-prior-anchor.json"
    current = output / "recovery-witness-checkpoint.json"
    different_state = private / "different-signed-state.json"
    wallet.write_json(policy_path, policy)
    prior_bundle = sign(earlier, output / "recovery-prior-witness-checkpoint.json")
    anchor, _ = witness_history.authenticate(policy, pin, prior_bundle, at_unix=issued, backend=crypto)
    wallet.write_json(previous, anchor)
    sign(terminal, current)
    sign({**terminal, "state_root": commitment("guardian-test-different-root", terminal["state_root"])}, different_state)
    return policy_path, pin, previous, current, different_state


def run(output, library, *, graphical=None, supervised=False, retirement_cutover=False, departing_role_offline=False,
        quorum_loss=False):
    require(not departing_role_offline or retirement_cutover, "the offline departure requires the retirement cutover")
    require(not quorum_loss or departing_role_offline, "the retirement pause requires the departing role already offline")
    source, tree = source_identity()
    output.mkdir(mode=0o700)
    role = "guardian-01"
    peer_roles = ["operator-01", "operator-02", "operator-03", "operator-04"]
    owners = ["alice", "bob"]
    governors = [f"governor-{n:02d}" for n in range(1, 5)]
    crypto = StandardCrypto()
    keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for name in owners + peer_roles + governors}
    policies = {name: ledger.make_policy(pairs.values()) for name, pairs in keys.items()}
    genesis = ledger.make_genesis(
        {name: {"balance": 1000 if name == "alice" else 0, "policy": policies[name]} for name in owners},
        {name: policies[name] for name in peer_roles}, name="Guardian Genesis isolated native TEST",
        pq_only=True, native_asset={"symbol": "TEST", "decimals": 0}, validator_replacement=True,
        governors={name: policies[name] for name in governors}, native_rounds=True, sustained_rounds=True,
        validator_capacity=ledger.COMPONENT_TEST_PROFILE,
    )
    chain = StandardNativeLedger(genesis, crypto)
    genesis_file = output / "genesis.json"
    wallet.write_json(genesis_file, genesis)
    pin = output / "opening-checkpoint.json"
    wallet.write_json(pin, checkpoint(chain))
    ports = reserve([*peer_roles, role])
    genesis_ports = {name: ports[name] for name in peer_roles}
    candidate = {"schema": "cryptogenesis.genesis-candidate.v1", "genesis": genesis,
                 "chain_id": chain.chain_id, "ports": genesis_ports}
    consents = [genesis_ceremony.approve(candidate, chain.chain_id, kind, name, keys[name])
                for kind, names in (("owner", owners), ("validator", peer_roles), ("governor", governors))
                for name in names]
    history = []
    cutover = None
    pause_receipt = None

    with TemporaryDirectory(prefix="guardian-test-", dir=output.parent) as disposable, ExitStack() as stack:
        private = Path(disposable)
        state = private / "states"
        state.mkdir(mode=0o700)
        desktop = None
        if graphical is not None:
            from .guardian_desktop import DesktopCampaign

            desktop = DesktopCampaign(graphical)
            stack.callback(desktop.close)
        wrong_pin = private / "wrong-checkpoint.json"
        wallet.write_json(wrong_pin, {**checkpoint(chain), "chain_id": commitment("qualification-other-genesis", role)})
        try:
            guardian_test.create_identity(output, wrong_pin, role, state)
        except ledger.LedgerError:
            require(not (state / role).exists(), "foreign genesis created local credentials")
        else:
            raise ValueError("the enrollment accepted a foreign genesis")
        run_command = subprocess.run

        def fail_transport(cmd, *args, **kwargs):
            if list(cmd[:2]) == ["openssl", "req"]:
                raise subprocess.TimeoutExpired(cmd, timeout=20)
            return run_command(cmd, *args, **kwargs)

        with patch("cryptogenesis.guardian_test.subprocess.run", side_effect=fail_transport):
            try:
                guardian_test.create_identity(output, pin, role, state)
            except subprocess.TimeoutExpired:
                require(not (state / role).exists(), "interrupted enrollment left credentials behind")
            else:
                raise ValueError("the qualification transport interruption was not exercised")
        prepare = desktop.create if desktop else guardian_test.create_identity
        public = prepare(output, pin, role, state)
        registration = wallet.read_json(public)
        guardian_test.verify_identity(chain, registration)
        require(registration["role"] == role, "the app did not generate the intended role")
        checks = ("PRIVATE KEY", "private_pem")
        require(not any(marker in public.read_text() for marker in checks),
                "public enrollment contains private material")
        try:
            guardian_test.verify_identity(chain, {**registration, "transport_csr": registration["transport_csr"] + "\n"})
        except ledger.LedgerError:
            pass
        else:
            raise ValueError("modified transport request escaped the native possession check")
        for name in peer_roles:
            (state / name).mkdir(mode=0o700)
            wallet.save_wallet(state / name / "wallet-1.json", keys[name])
        transport = lab_transport(private / "tls", ports, enrolled_csrs={role: state / role / "transport.csr"})
        topology = private / "topology.json"
        wallet.write_json(topology, {"format": FORMAT, "chain_id": chain.chain_id,
                                     "peers": {name: {key: value for key, value in asdict(endpoint).items()
                                                      if key != "alternate_pins"}
                                               for name, endpoint in transport.endpoints.items()},
                                     "observer_pins": [certificate_pin(transport.credentials[OBSERVER].certificate)]})
        possession = private / "genesis-possession.json"
        wallet.write_json(possession, {"chain_id": chain.chain_id, "ports": genesis_ports, "approvals": consents})
        library = library.resolve(strict=True)
        library_pin = digest(library)
        service_profile = private / "guardian-service.json"
        service_leaf = transport.credentials[role]
        wallet.write_json(service_profile, {
            "schema": guardian_service.SCHEMA, "identity": role, "chain_id": chain.chain_id,
            "genesis": str(genesis_file), "genesis_possession": str(possession), "topology": str(topology),
            "topology_sha256": digest(topology), "state": str(state), "ca": str(service_leaf.ca),
            "ca_sha256": digest(service_leaf.ca), "certificate": str(service_leaf.certificate),
            "listen": "127.0.0.1", "libcrypto": str(library), "libcrypto_sha256": library_pin,
        })
        service_pin = digest(service_profile)
        service = guardian_service.checked(service_profile, service_pin)[0]
        flags = ["-I"] if sys.flags.isolated else []
        guardian_command = [sys.executable, *flags, "-m", "cryptogenesis.guardian_service", "run",
                            str(service_profile), service_pin]
        rendered = private / service.name
        rendered.write_bytes(service.config())
        analyzer = Path("/usr/bin/systemd-analyze")
        analyzed = analyzer.is_file()
        if analyzed:
            subprocess.run([analyzer, "verify", str(rendered)], capture_output=True, check=True, timeout=20)
        peers = {}
        service_observations = {}
        if supervised:
            require(sys.flags.isolated, "user-service qualification needs the installed candidate under isolated Python")
            require(guardian_service.current(service)["status"] == "not_installed",
                    "user-service qualification requires a fresh role on a disposable user session")

        def stop(name):
            if name == role and supervised:
                return guardian_service.stop(service)
            process = peers.pop(name, None)
            if process is None or process.poll() is not None:
                return
            process.terminate()
            try:
                process.wait(timeout=12)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)

        def start(name):
            if name == role and supervised:
                observed = guardian_service.install_and_start(service)
                require(observed.get("active") == "active" and observed["enabled"],
                        "the enrolled user service did not reach readiness")
                stack.callback(stop, name)
                return observed
            credentials = transport.credentials[name]
            cmd = [sys.executable, *flags, "-m", "qualification.component_operator", "run",
                   "--genesis", str(genesis_file), "--genesis-possession", str(possession),
                   "--chain-id", chain.chain_id, "--topology", str(topology), "--topology-sha256", digest(topology),
                   "--ca", str(credentials.ca), "--certificate", str(credentials.certificate),
                   "--tls-key", str(credentials.key), "--listen", "127.0.0.1", "--state", str(state),
                   "--identity", name, "--libcrypto", str(library), "--libcrypto-sha256", library_pin]
            if name == role:
                cmd = guardian_command
            with (output / f"{name}.log").open("ab") as log:
                peers[name] = subprocess.Popen(cmd, stdout=log, stderr=log)
            stack.callback(stop, name)

        def status(name, height, *, alive=True):
            if alive and name in peers and peers[name].poll() is not None:
                raise RuntimeError(f"{name} exited. See the public operator log.")
            path = state / name / "status.json"
            value = wallet.read_json(path) if path.is_file() else {}
            return value if value.get("height", -1) >= height else None

        for name in [*peer_roles, role]:
            started = start(name)
            if supervised and name == role:
                service_observations["installed"] = started
        for name in [*peer_roles, role]:
            wait_for(lambda: status(name, 0), name)
        observer_cred = transport.credentials[OBSERVER]
        profile = private / "live-profile.json"
        wallet.write_json(profile, {"schema": guardian_test.LIVE_SCHEMA, "role": role,
                                    "readback_peer": peer_roles[0], "evidence": str(output),
                                    "checkpoint": checkpoint(chain), "topology": str(topology),
                                    "topology_sha256": digest(topology), "ca": str(observer_cred.ca),
                                    "ca_sha256": digest(observer_cred.ca),
                                    "observer_certificate": str(observer_cred.certificate),
                                    "observer_tls_key": str(observer_cred.key)})
        with closing(guardian_test.LiveObserver(profile)) as observer:
            initial = wait_for(lambda: (value if all((value := observer.refresh())["peers_authenticated"].values())
                                        else None), "initial live synchronization")
            require(initial["status"] == "awaiting_admission", "transport enrollment conferred voting authority")
            if desktop:
                desktop.connect(profile)

            def certify(envelope, names, *, submitted=False):
                if not submitted:
                    require(submit(state / peer_roles[0], envelope, standard=True)["accepted"], "native offer rejected")
                height = observer.chain.height + 1
                if retirement_cutover:
                    for name in names:
                        wait_for(lambda: status(name, height), f"{name} durably retained height {height}")
                wait_for(lambda: (value if (value := observer.refresh())["height"] == height else None),
                         f"native certificate {height}")
                for name in names:
                    wait_for(lambda: status(name, height), f"{name} retained height {height}")
                parent = proof_components.anchor(chain_at_parent(height))
                record = observer.pull.packet(observer.peers[peer_roles[0]], parent, "seal")
                require(record["seal"]["native_block"]["body"]["transactions"] == [envelope],
                        "native certificate differs from the exact authorized envelope")
                proof_components.publish(output / "seals" / f"{height:08d}",
                                         proof_components.prepare(record, "seal", parent))
                history.append(observer.chain)
                return wait_for(lambda: (value if (value := observer.refresh())["status"] != "synchronizing"
                                         else None), "matching fresh operator and readback reports")

            def chain_at_parent(height):
                return history[height - 2] if height > 1 else chain

            def approvals(body):
                return {name: wallet.sign_message(crypto, keys[name], ledger.tx_message(body))
                        for name in governors[:3]}

            request = governance.prepare_request(chain, "add_validator", {
                "parent": chain.tip, "incoming": role, "policy": registration["policy"]}, valid_for=1)
            request_file = output / "reviewed-admission.json"
            wallet.write_json(request_file, request)
            proof_file = output / "admission-proof.json"
            consent = desktop.approve if desktop else guardian_test.approve_enrollment
            consent(output, pin, state / role, request_file, proof_file)
            reviewed = governance.inspect_request(chain, request)
            fragments = wallet.read_json(proof_file)
            # The operation is authorized here by the disposable qualification governors.
            # The app supplies only the entrant's independently verified possession proof.
            proof = {item["algorithm"]: item["signature"] for item in fragments}
            for item in fragments:
                require(item["request_id"] == reviewed["request_id"] and item["purpose"] == "proof",
                        "public proof is detached from the reviewed admission")
            admission = request["transaction"]
            assigned = certify(ledger.envelope(admission, approvals=approvals(admission), proof=proof), [*peer_roles, role])
            if retirement_cutover:
                assigned = wait_for(lambda: (value if (value := observer.refresh())["status"] == "assigned" else None),
                                    "the admitted role reaches matching authenticated live heads")
            require(assigned["status"] == "assigned", "certification did not assign the role")
            if desktop:
                desktop.observe("assigned")
            stop(peer_roles[3])
            body = observer.chain.transaction("transfer", "alice", {"to": "bob", "amount": 19})
            payment = ledger.envelope(body, wallet.sign_message(crypto, keys["alice"], ledger.tx_message(body)))
            active = certify(payment, [*peer_roles[:3], role])
            if retirement_cutover:
                payment_seal = proof_components.load(output / "seals" / "00000002", "seal",
                                                     proof_components.anchor(history[-2]))["seal"]
                require(role in payment_seal["native_block"]["certificate"],
                        "the native payment certificate does not include the admitted operator")
            else:
                require(active["status"] == "validating" and active["last_observed_cosignature_height"] == 2,
                        "live observation did not verify the assigned role's current co-signature")
            if desktop:
                desktop.observe("validating")
            stopped = stop(role)
            if supervised:
                require(stopped.get("active") == "inactive" and not stopped["enabled"],
                        "the managed role did not stop safely")
                service_observations["stopped"] = stopped
            degraded = observer.refresh()
            require(degraded["status"] == "degraded" and not degraded["peers_authenticated"][role],
                    "stopped validator retained live healthy status")
            if desktop:
                desktop.observe("degraded")
            start(role)
            wait_for(lambda: observer.refresh()["peers_authenticated"][role], "restarted validator mTLS")
            require(status(role, 2)["tip"] == observer.chain.tip, "restart lost the retained signing history")
            if supervised:
                before_restart = guardian_service.current(service)
                after_restart = guardian_service.restart(service)
                require(before_restart["MainPID"] != after_restart["MainPID"],
                        "the managed restart did not replace the process")
                service_observations["restarted"] = after_restart
                guardian_service.control("kill", "--signal=SIGKILL", "--kill-whom=main", "--", service.name)

                def autorestarted():
                    observed = guardian_service.current(service)
                    if (observed.get("active") == "active" and observed["MainPID"] != after_restart["MainPID"]
                            and int(observed["NRestarts"]) > int(after_restart["NRestarts"])):
                        return observed
                    return None

                service_observations["after_process_loss"] = wait_for(
                    autorestarted, "systemd recovery after disposable process loss")
                wait_for(lambda: observer.refresh()["peers_authenticated"][role], "recovered validator mTLS")
                require(status(role, 2)["tip"] == observer.chain.tip, "automatic restart lost certified state")
            start(peer_roles[3])
            wait_for(lambda: status(peer_roles[3], 2), "returning peer catch-up")
            if retirement_cutover:
                entrant_client = PeerClient(service_leaf)

                def head(client, name):
                    return client.fetch(transport.endpoints[name], HEAD_PATH)

                for name in peer_roles:
                    wait_for(lambda: (head(entrant_client, name) or {}).get("height") == 2,
                             f"{name} authenticates the admitted entrant before retirement")
                if departing_role_offline:
                    stop(role)
            # Retirement is certified by governors and the existing native quorum.
            request = governance.prepare_request(observer.chain, "retire_validator",
                                                 {"parent": observer.chain.tip, "outgoing": role}, valid_for=1)
            retirement = request["transaction"]
            envelope = ledger.envelope(retirement, approvals=approvals(retirement))
            if quorum_loss:
                returning = peer_roles[-1]
                stop(returning)
                held = checkpoint(observer.chain)
                voting = len(peer_roles) - 1
                quorum = observer.chain.quorum
                require(voting < quorum, "the test did not drop below the certified quorum")
                require(submit(state / peer_roles[0], envelope, standard=True)["accepted"],
                        "native intake did not retain the staged retirement during quorum loss")
                pause_started = monotonic()
                samples = 0
                while monotonic() - pause_started < 5:
                    heads = [head(observer.client, name) for name in peer_roles[:-1]]
                    require(all(report and (report["height"], report["tip"]) == (held["height"], held["tip"])
                                for report in heads), "a remaining authenticated peer advanced or failed during the pause")
                    observer.refresh()
                    require(checkpoint(observer.chain) == held, "certified state advanced below quorum")
                    samples += 1
                    sleep(.2)
                pause_ms = int((monotonic() - pause_started) * 1000)
                start(returning)
                resumed_at = monotonic()
            retired = certify(envelope, peer_roles, submitted=quorum_loss)
            if quorum_loss:
                pause_receipt = {
                    "retained_checkpoint": held, "resumed_checkpoint": checkpoint(observer.chain),
                    "pause_ms": pause_ms, "resume_ms_after_peer_start": int((monotonic() - resumed_at) * 1000),
                    "active_processes_during_pause": voting, "certified_quorum": quorum, "authenticated_samples": samples,
                    "identical_queued_retirement_certified_after_restart": True,
                }
            require(retired["status"] == "retired", "retirement did not clear active participation")
            if desktop:
                desktop.observe("retired")
                desktop.verify_copy()
            if retirement_cutover:
                retirement_checkpoint = checkpoint(observer.chain)
                for name in peer_roles:
                    wait_for(lambda: (head(observer.client, name) or {}).get("tip") == retirement_checkpoint["tip"],
                             f"the enrolled observer reaches {name} at the certified retirement")
                    require(head(entrant_client, name) is None,
                            "the same previously authenticated leaf still reaches a surviving operator")
                if not departing_role_offline:
                    stop(role)
                retained_retirement = state / role / "seals" / "00000003"
                received_before_stop = (retained_retirement / "manifest.json").is_file()
                if departing_role_offline:
                    require(not received_before_stop, "the offline retiring role should require the public proof handoff")
                if not received_before_stop:
                    # The previously authorized leaf may already be refused. Deliver
                    # the exact public retirement certificate through the local handoff.
                    parent = proof_components.anchor(history[-2])
                    certified = proof_components.load(output / "seals" / "00000003", "seal", parent)
                    proof_components.publish(retained_retirement, proof_components.prepare(certified, "seal", parent))
                refused = subprocess.run(guardian_command, capture_output=True, timeout=15)
                require(refused.returncode != 0 and b"retained certified retirement holds" in refused.stderr,
                        "a retired TEST operator reopened its retained state")
                survivor = peer_roles[0]
                stop(survivor)
                start(survivor)
                wait_for(lambda: (head(observer.client, survivor) or {}).get("tip") == retirement_checkpoint["tip"],
                         "survivor restores the retirement checkpoint over pinned transport")
                require(head(entrant_client, survivor) is None,
                        "the restarted survivor lost the certified leaf fence")
                remaining = observer.chain.transaction("transfer", "alice", {"to": "bob", "amount": 7})
                payment = ledger.envelope(remaining, wallet.sign_message(crypto, keys["alice"], ledger.tx_message(remaining)))
                certify(payment, peer_roles)
                terminal_checkpoint = checkpoint(observer.chain)
                policy, witness_pin, previous, current, wrong_state = witnessed_targets(
                    output, private, crypto, retirement_checkpoint, terminal_checkpoint,
                )
                restored_network = output / "network-reconstruction"
                command = [sys.executable, *flags, "-m", "qualification.component_operator", "reconstruct",
                           "--genesis", str(genesis_file), "--chain-id", chain.chain_id, "--topology", str(topology),
                           "--topology-sha256", digest(topology), "--ca", str(observer_cred.ca),
                           "--ca-sha256", digest(observer_cred.ca),
                           "--certificate", str(observer_cred.certificate), "--tls-key", str(observer_cred.key),
                           "--minimum-height", str(retirement_checkpoint["height"]),
                           "--witness-policy", str(policy), "--output", str(restored_network)]

                def reconstruct(checkpoint_path, pin, *, prior=previous, check=True):
                    return subprocess.run([*command, "--checkpoint", str(checkpoint_path), "--witness-pin", pin,
                                           "--previous-checkpoint", str(prior)],
                                          check=check, timeout=60, capture_output=True)

                def retains_no_partial_result(result, reason):
                    require(result.returncode != 0 and reason in result.stderr and not restored_network.exists(),
                            "a rejected keyless recovery left a partial result or failed for the wrong reason")

                if desktop:
                    recovery_profile = private / "recovery-profile.json"
                    wallet.write_json(recovery_profile, {
                        "schema": RECOVERY_SCHEMA, "chain_id": chain.chain_id, "genesis": str(genesis_file),
                        "topology": str(topology), "topology_sha256": digest(topology), "ca": str(observer_cred.ca),
                        "ca_sha256": digest(observer_cred.ca), "observer_certificate": str(observer_cred.certificate),
                        "observer_tls_key": str(observer_cred.key), "witness_policy": str(policy),
                    })
                    profile_pin = digest(recovery_profile)

                def refused_recovery(target, pin, state, reason, *, prior=previous):
                    if desktop:
                        desktop.recover(recovery_profile, profile_pin, pin, target, prior, restored_network, state)
                        require(not restored_network.exists(), "blocked graphical recovery published an output")
                    else:
                        retains_no_partial_result(reconstruct(target, pin, prior=prior, check=False), reason)

                if desktop:
                    desktop.recover(recovery_profile, "0" * 64, witness_pin, current, previous, restored_network,
                                    "recovery_profile_blocked")
                    require(not restored_network.exists(), "wrong network profile pin published an output")
                refused_recovery(current, commitment("guardian-wrong-pin", witness_pin), "recovery_witness_blocked",
                                 b"independently trusted digest")
                for name in peer_roles:
                    stop(name)
                refused_recovery(current, witness_pin, "recovery_unavailable", b"lacks a valid native certificate")
                backup = peer_roles[1]
                start(backup)
                wait_for(lambda: (head(observer.client, backup) or {}).get("tip") == terminal_checkpoint["tip"],
                         "the surviving proof provider serves the retained terminal history")
                earlier = wallet.read_json(previous)
                altered_prior = private / "incorrect-retained-anchor.json"
                wallet.write_json(altered_prior, {**earlier, "state_root": commitment("guardian-prior", earlier["state_root"])})
                refused_recovery(current, witness_pin, "recovery_witness_blocked",
                                 b"does not contain the independently retained earlier checkpoint", prior=altered_prior)
                refused_recovery(wrong_state, witness_pin, "recovery_witness_blocked",
                                 b"differs from the trusted checkpoint")
                if desktop:
                    desktop.recover(recovery_profile, profile_pin, witness_pin, current, previous, restored_network,
                                    "recovery_done")
                    original = (restored_network / "reconstruction.json").read_bytes()
                    desktop.recover(recovery_profile, profile_pin, witness_pin, current, previous, restored_network,
                                    "recovery_destination_blocked")
                    require((restored_network / "reconstruction.json").read_bytes() == original,
                            "a repeated recovery replaced the stored receipt")
                else:
                    reconstruct(current, witness_pin)
                reconstruction = wallet.read_json(restored_network / "reconstruction.json")
                require(reconstruction["checkpoint"] == terminal_checkpoint and reconstruction["native_signer"] is False
                        and reconstruction["manifest_providers"] == [backup]
                        and reconstruction["witness_anchor"]["policy_digest"] == witness_pin
                        and reconstruction["previous_witness_anchor"]["block_id"] == retirement_checkpoint["tip"],
                        "separate transport reconstruction differs from the retained terminal checkpoint")
                require(not list(restored_network.rglob("wallet-*.json")), "public reconstruction exported a signer")
                final_seal = proof_components.load(output / "seals" / "00000004", "seal",
                                                   proof_components.anchor(history[-2]))["seal"]
                signers = sorted(final_seal["native_block"]["certificate"])
                require(role not in signers and set(signers) <= set(peer_roles) and len(signers) == observer.chain.quorum,
                        "post-retirement settlement differs from the remaining certified roster")
                cutover = {"retirement_checkpoint": retirement_checkpoint, "transport_revocations": len(peer_roles),
                           "retired_startup_refused": True, "survivor_restart_retained_revocation": True,
                           "departing_role_offline_at_certification": departing_role_offline,
                           "retiring_role_received_certificate_before_stop": received_before_stop,
                           "pre_retirement_live_state": active["status"], "pre_retirement_cosignature_verified": True,
                           "witness_scope": "two disposable dual-family identities in the same administrator's TEST trial",
                           "reconstruction_refusals_left_no_partial_state": ["wrong witness pin", "provider outage",
                                                                            "inconsistent retained prior state root",
                                                                            "signed inconsistent state root"],
                           "post_retirement_payment_test": 7, "post_retirement_certifiers": signers,
                           "keyless_transport_reconstruction": reconstruction}
            terminal = checkpoint(observer.chain)
    terminal_pin = output / "terminal-checkpoint.json"
    wallet.write_json(terminal_pin, terminal)
    restored = verify(output, terminal_pin, role, destination=output.parent / (output.name + "-restored"))
    require(restored["public_state_restored"] and restored["roster_status"] == "retired", "keyless restore failed")
    balances = {name: record["balance"] for name, record in history[-1].state["accounts"].items()}
    expected = {"alice": 974, "bob": 26} if retirement_cutover else {"alice": 981, "bob": 19}
    require(balances == expected, "TEST balances were not conserved")
    require(source_identity() == (source, tree), "qualification source changed")
    result = {"source": source, "tree": tree, "scope": "Five loopback processes, one host, one administrator",
              "observations": [initial, assigned, active, degraded, retired], "provider_sha256": library_pin,
              "terminal_checkpoint": terminal, "balances_test": balances, "keyless_restore": True,
              "restarted_native_signer_with_same_durable_store": True, "real_value_rewards_active": False,
              "applicant_signed_native_binding_to_transport_csr": True,
              "foreign_genesis_rejected": True, "interrupted_enrollment_cleanup": True,
              "pinned_service_entrypoint_certified_payment": True,
              "systemd_unit_static_verification": analyzed,
              "systemd_supervised_execution": supervised,
              "user_service_observations": service_observations}
    if desktop:
        result.update(graphical_language=desktop.language, graphical_observations=desktop.observations)
        if retirement_cutover:
            result["graphical_recovery"] = desktop.recoveries
    if cutover is not None:
        result["retirement_cutover"] = cutover
    if pause_receipt is not None:
        result["quorum_loss"] = pause_receipt
    wallet.write_json(output / "receipt.json", result)
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--libcrypto", type=Path, required=True)
    parser.add_argument("--gui", choices=("en", "fr"), help="exercise the graphical controls on the active display")
    parser.add_argument("--user-service", action="store_true",
                        help="use and exercise a native user manager on a disposable system")
    parser.add_argument("--retirement-cutover", action="store_true",
                        help="continue after certified retirement and independently reconstruct the TEST checkpoint")
    parser.add_argument("--departing-role-offline", action="store_true",
                        help="exercise the retirement cutover with the departing TEST role already stopped")
    parser.add_argument("--quorum-loss", action="store_true",
                        help="stage the same retirement below quorum before restoring another TEST peer")
    args = parser.parse_args()
    print(json.dumps(run(args.output, args.libcrypto, graphical=args.gui, supervised=args.user_service,
                         retirement_cutover=args.retirement_cutover, departing_role_offline=args.departing_role_offline,
                         quorum_loss=args.quorum_loss),
                     sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
