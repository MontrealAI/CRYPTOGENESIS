"""Run an actual valueless CometBFT and native CRYPTOGENESIS network pair."""

from __future__ import annotations

import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import time

from cryptogenesis import comet_orderer, crypto, ledger, wallet
from cryptogenesis.archive import verify_archive, write_archive
from cryptogenesis.network import Coordinator, LocalNetwork

COMET_RELEASE = "v0.40.0"
COMET_REVISION = "0880b4d378f347ab16e54ec677ff50d803f37d62"


def _ports(count):
    with ExitStack() as stack:
        sockets = [stack.enter_context(socket.socket()) for _ in range(count)]
        for item in sockets:
            item.bind(("127.0.0.1", 0))
        return [sock.getsockname()[1] for sock in sockets]


def _stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


class Orderer:
    def __init__(self, binary, helper, root, stack, count):
        self.binary, self.helper, self.root = binary, helper, root
        self.count = count
        self.quorum = (2 * count) // 3 + 1
        ports = _ports(count * 2)
        self.origins = [f"http://127.0.0.1:{port}" for port in ports[:count]]
        subprocess.run((str(helper), "init", str(root), *[
            ",".join(map(str, group)) for group in (ports[:count], ports[count:])]), check=True, timeout=60)
        self.processes = {}
        self.addresses = {}
        self.homes = [root / f"node{i}" for i in range(count)]
        for index, home in enumerate(self.homes):
            key_data = json.loads((home / "config" / "priv_validator_key.json").read_text())
            self.addresses[key_data["address"].upper()] = index
            log = stack.enter_context((home / "node.log").open("wb"))
            process = subprocess.Popen((str(binary), "start", "--home", str(home)),
                                       stdout=log, stderr=subprocess.STDOUT)
            stack.callback(_stop, process)
            self.processes[index] = process
        self.genesis = self.homes[0] / "config" / "genesis.json"
        self.pin = sha256(self.genesis.read_bytes()).hexdigest()

    def height(self, index):
        result = comet_orderer._rpc(self.origins[index], "/status")
        return int(result["sync_info"]["latest_block_height"])

    def wait_height(self, index, minimum):
        finish = time.monotonic() + 35
        while time.monotonic() < finish:
            if self.processes[index].poll() is not None:
                raise RuntimeError(f"CometBFT node {index} exited; see {self.homes[index] / 'node.log'}")
            try:
                height = self.height(index)
                if height >= minimum:
                    return height
            except (ValueError, OSError):
                pass
            time.sleep(0.1)
        raise RuntimeError(f"CometBFT did not reach height {minimum} on node {index}")

    def observe_transaction(self, index, tx_id):
        finish = time.monotonic() + 35
        while time.monotonic() < finish:
            try:
                result = comet_orderer._rpc(self.origins[index], f"/tx?hash=0x{tx_id}")
                if result["hash"] == tx_id and result["tx_result"]["code"] == 0:
                    return int(result["height"])
            except (ValueError, OSError):
                pass
            time.sleep(0.15)
        raise RuntimeError("the real sequencer did not finalize the transaction in the expected window")


def _init_ledger(directory, count):
    directory.mkdir(mode=0o700)
    backend = crypto.OpenSSLCrypto()
    roles = tuple(f"validator-{i + 1}" for i in range(count))
    wallets = {actor: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS)
               for actor in ("alice", "bob", *roles)}
    accounts = {actor: {"balance": 500 if actor == "alice" else 0,
                        "policy": ledger.make_policy(wallets[actor].values())}
                for actor in ("alice", "bob")}
    validators = {actor: ledger.make_policy(wallets[actor].values()) for actor in roles}
    genesis = ledger.make_genesis(accounts, validators, "SOVEREIGN optional native ordering rehearsal",
                                  pq_only=True)
    wallet.write_json(directory / "genesis.json", genesis)
    wallet.write_json(directory / "control.json", {"schema": 1, "tokens": {
        role: secrets.token_urlsafe(32) for role in roles}})
    for actor, keys in wallets.items():
        wallet.save_wallet(directory / "wallets" / f"{actor}.wallet.json", keys)


def _transaction(chain, keys, amount, *, selected=None, future_nonce=None, valid_for=100):
    body = chain.transaction("transfer", "alice", {"to": "bob", "amount": amount}, valid_for=valid_for)
    if future_nonce is not None:
        body["nonce"] = future_nonce
    entries = keys if selected is None else {algorithm: keys[algorithm] for algorithm in selected}
    return ledger.envelope(body, wallet.sign_message(chain.crypto, entries, ledger.tx_message(body)))


def _collect(orderer, index, start, stop, proofs):
    for height in range(start, stop + 1):
        comet_orderer.capture(orderer.origins[index], height, proofs / f"{height:08d}.json")


def _new_relay(root, predecessor):
    root.mkdir(mode=0o700)
    for name in ("genesis.json", "control.json", "endpoints.json"):
        wallet.write_json(root / name, wallet.read_json(predecessor / name))


def _build_receipt(go, binary):
    detail = subprocess.check_output((str(go), "version", "-m", str(binary)), text=True, timeout=12)
    fields = [line.split() for line in detail.splitlines()[1:]]
    if (["path", "github.com/cometbft/cometbft/cmd/cometbft"] not in fields
            or ["mod", "github.com/cometbft/cometbft", COMET_RELEASE] not in fields
            or ["build", "vcs.revision=" + COMET_REVISION] not in fields
            or ["build", "vcs.modified=false"] not in fields):
        raise RuntimeError("CometBFT binary lacks the clean pinned source build metadata")
    return {"go": detail.splitlines()[0].split()[-1],
            "binary_sha256": sha256(binary.read_bytes()).hexdigest(),
            "cli_reports_version": subprocess.check_output((str(binary), "version"), text=True, timeout=8).strip()}


def run(binary, helper, root, *, count, go, sustained_transfers=0):
    if type(sustained_transfers) is not int or not 0 <= sustained_transfers <= 128:
        raise ValueError("sustained transfers must be between 0 and 128")
    provenance = _build_receipt(go, binary)
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    native, standby, replay = root / "native", root / "standby", root / "fresh-replay"
    public = root / "public"
    public.mkdir(mode=0o700)
    proofs = public / "proofs"
    checks = []

    def check(name, value):
        checks.append({"name": name, "passed": bool(value)})
        wallet.write_json(public / "progress.json", {"checks": checks}, replace=True)
        if not value:
            raise RuntimeError(name)

    with ExitStack() as stack:
        orderer = Orderer(binary, helper, root / "orderer", stack, count)
        orderer.wait_height(0, 1)
        _init_ledger(native, count)
        network = stack.enter_context(LocalNetwork(native))
        coordinator = Coordinator(native)
        initial, _ = coordinator.snapshot()
        keys = wallet.load_wallet(native / "wallets" / "alice.wallet.json", initial.crypto)
        expected_native_families = set(ledger.PQ_ONLY_ALGORITHMS)
        first = _transaction(initial, keys, 17)
        next_tx = _transaction(initial, keys, 23, future_nonce=1)
        weak = _transaction(initial, keys, 31, selected=ledger.PQ_ONLY_ALGORITHMS[:1], future_nonce=2)
        following = _transaction(initial, keys, 5, future_nonce=2)
        unadmitted = _transaction(initial, keys, 97, future_nonce=2)
        extension = [_transaction(initial, keys, 1, future_nonce=nonce, valid_for=max(100, sustained_transfers + 3))
                     for nonce in range(3, 3 + sustained_transfers)]
        admission = public / "admission.json"
        admission_document = {"schema": comet_orderer.ADMISSION, "native_chain_id": initial.chain_id,
                              "envelopes_sha256": [
                                  sha256(wallet.canonical(tx)).hexdigest()
                                  for tx in (first, next_tx, weak, following, *extension)
                              ]}
        wallet.write_json(admission, admission_document)
        admission_args = {"admission": admission,
                          "admission_sha256": comet_orderer.admission_commitment(admission_document)}
        first_hash = comet_orderer.broadcast(orderer.origins[0], first)
        first_height = orderer.observe_transaction(0, first_hash)
        _collect(orderer, 0, 1, first_height, proofs)
        pinned = public / "orderer-genesis.json"
        shutil.copyfile(orderer.genesis, pinned)
        run_args = helper, pinned, orderer.pin, proofs
        verified = comet_orderer.verify_proof(helper, pinned, orderer.pin, proofs / f"{first_height:08d}.json")
        check("Native CometBFT quorum verifies real ML-DSA-65 precommits",
              verified["key_type"] == "ml_dsa_65" and verified["signature_bytes"] == 3309
              and verified["votes"] >= orderer.quorum)
        check("An ordered envelope does not finalize ledger assets by itself", coordinator.snapshot()[0].height == 0)
        original = comet_orderer.reconcile(native, *run_args, through=first_height, **admission_args)
        check("First ordered envelope passes native owner and validator policy",
              len(original["native_receipts"]) == 1 and coordinator.snapshot()[0].state["accounts"]["bob"]["balance"] == 17)

        proposer = orderer.addresses[verified["proposer"]]
        _stop(orderer.processes[proposer])
        survivor = next(i for i in range(count) if i != proposer)
        following_hash = comet_orderer.broadcast(orderer.origins[survivor], next_tx)
        following_height = orderer.observe_transaction(survivor, following_hash)
        orderer_next_envelope_height = following_height
        final_order_height = orderer.wait_height(survivor, following_height + count)
        _collect(orderer, survivor, first_height + 1, final_order_height, proofs)
        _new_relay(standby, native)
        continued = comet_orderer.reconcile(standby, *run_args, through=final_order_height, **admission_args)
        repeated = comet_orderer.reconcile(native, *run_args, through=final_order_height, **admission_args)
        check("Orderer finalizes through loss of its previous proposer",
              orderer.processes[proposer].poll() is not None and following_height > first_height
              and all(block["proposer"] != verified["proposer"] for block in continued["ordered_blocks"]
                      if block["height"] >= following_height))
        check("Independent standby reconstructs the same exact stream and receipts",
              len(continued["native_receipts"]) == 2 and len(repeated["native_receipts"]) == 1
              and continued["native_receipts"][0] == original["native_receipts"][0]
              and continued["native_receipts"][1] == repeated["native_receipts"][0]
              and continued["cursor"] == repeated["cursor"]
              and not (standby / "wallets").exists())
        finished, blocks = coordinator.snapshot()
        check("Finality uses the two native CRYPTOGENESIS families at both heights",
              finished.height == 2 and all(
                  len(block["certificate"]) >= coordinator.quorum
                  and all(set(bundle) == expected_native_families for bundle in block["certificate"].values())
                  for block in blocks
              ))
        check("A fresh relay cursor does not debit the already finalized owner twice",
              finished.state["accounts"]["bob"]["balance"] == 40
              and finished.state["accounts"]["alice"]["balance"] == 460)

        weak_hash = comet_orderer.broadcast(orderer.origins[survivor], weak)
        weak_height = orderer.observe_transaction(survivor, weak_hash)
        unadmitted_hash = comet_orderer.broadcast(orderer.origins[survivor], unadmitted)
        unadmitted_height = orderer.observe_transaction(survivor, unadmitted_hash)
        following_hash = comet_orderer.broadcast(orderer.origins[survivor], following)
        next_height = orderer.observe_transaction(survivor, following_hash)
        _collect(orderer, survivor, final_order_height + 1, next_height, proofs)
        completion = comet_orderer.reconcile(standby, *run_args, through=next_height, **admission_args)
        check("Ordered one-family envelope has a deterministic native-threshold rejection",
              weak_height < unadmitted_height < next_height and len(completion["rejections"]) == 2
              and completion["rejections"][0]["reason"] == "native_family_threshold"
              and completion["rejections"][0]["native_tip"] == finished.tip)
        check("Correctly signed bytes outside the independent admission pin are refused",
              completion["rejections"][1]["reason"] == "outside_pinned_admission"
              and completion["rejections"][1]["native_tip"] == finished.tip)
        finished, blocks = coordinator.snapshot()
        check("A later admitted envelope finalizes after both rejections",
              len(completion["native_receipts"]) == 1 and completion["cursor"]["height"] == next_height
              and finished.height == 3 and finished.state["accounts"]["alice"]["balance"] == 455
              and finished.state["accounts"]["bob"]["balance"] == 45)
        _new_relay(replay, native)
        full_replay = comet_orderer.reconcile(replay, *run_args, through=next_height, **admission_args)
        check("Fresh replay reproduces the same native blocks and deterministic rejections",
              full_replay["native_receipts"] == continued["native_receipts"] + completion["native_receipts"]
              and full_replay["rejections"] == completion["rejections"]
              and full_replay["cursor"] == completion["cursor"]
              and coordinator.snapshot()[0].height == 3)
        extended = None
        if extension:
            offline = list(network.processes)[-1]
            network.stop_validator(offline)
            last_height = next_height
            for item in extension:
                item_hash = comet_orderer.broadcast(orderer.origins[survivor], item)
                last_height = orderer.observe_transaction(survivor, item_hash)
            _collect(orderer, survivor, next_height + 1, last_height, proofs)
            extended = comet_orderer.reconcile(standby, *run_args, through=last_height, **admission_args)
            check("Sustained ordered transfers retain a native quorum with one signer offline",
                  len(extended["native_receipts"]) == sustained_transfers and not extended["rejections"]
                  and all(offline not in item["native_certificate_validators"]
                          and len(item["native_certificate_validators"]) >= coordinator.quorum
                          for item in extended["native_receipts"]))
            network.start_validator(offline)
            finished, blocks = coordinator.snapshot()
            check("Returning native signer catches up to the exact certified head",
                  offline in coordinator.synchronize(finished, blocks)
                  and finished.height == 3 + sustained_transfers
                  and finished.state["accounts"]["bob"]["balance"] == 45 + sustained_transfers
                  and finished.state["accounts"]["alice"]["balance"] == 455 - sustained_transfers)
            _new_relay(root / "extended-replay", native)
            replayed = comet_orderer.reconcile(root / "extended-replay", *run_args,
                                               through=last_height, **admission_args)
            check("A fresh relay replays the complete extended stream and rejection history",
                  replayed["native_receipts"] == full_replay["native_receipts"] + extended["native_receipts"]
                  and replayed["rejections"] == full_replay["rejections"] and replayed["cursor"] == extended["cursor"])
        write_archive(public / "ledger.jsonl", finished.genesis, blocks)
        archived = verify_archive(public / "ledger.jsonl", expected_chain_id=initial.chain_id,
                                  expected_tip=finished.tip)
        replay_name = ("Offline replay independently authenticates all native certificates" if extension
                       else "Offline replay independently authenticates all three native certificates")
        check(replay_name, archived.state == finished.state and archived.height == 3 + sustained_transfers)
        wallet.write_json(public / "rejections.json", {"rejections": completion["rejections"]})
        rounds = [
            {"height": height, "round": json.loads((proofs / f"{height:08d}.json").read_text())
             ["commit"]["signed_header"]["commit"]["round"]}
            for height in range(following_height, final_order_height + 1)
        ]
        check("A certified nonzero ordering round is observed after the prior proposer stops",
              any(item["round"] > 0 for item in rounds))
        result = {"schema": "cryptogenesis.comet-orderer-qualification.v1", "status": "passed",
                  "scope": "same-host valueless processes, independent ledger and orderer key sets",
                  "upstream_release": COMET_RELEASE, "upstream_revision": COMET_REVISION,
                  "build_provenance": provenance,
                  "orderer_validator_count": count, "native_validator_count": count,
                  "consensus_key_type": verified["key_type"], "consensus_signature_bytes": 3309,
                  "p2p_node_key_type": "ed25519", "orderer_genesis_sha256": orderer.pin,
                  "orderer_first_envelope_height": first_height, "previous_proposer_stopped": proposer,
                  "orderer_next_envelope_height": orderer_next_envelope_height,
                  "orderer_rejected_envelope_height": weak_height,
                  "orderer_unadmitted_envelope_height": unadmitted_height,
                  "orderer_third_envelope_height": next_height,
                  "orderer_rounds_after_proposer_stop": rounds,
                  "admission_sha256": admission_args["admission_sha256"],
                  "native_tip": archived.tip, "native_height": archived.height,
                  "checks": checks}
        if extended is not None:
            result["sustained_transfer_count"] = sustained_transfers
            result["sustained_orderer_tip"] = extended["cursor"]["height"]
        wallet.write_json(public / "report.json", result)
    return result


def main(argv=None):
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--cometbft", type=Path, required=True)
    args.add_argument("--helper", type=Path, required=True)
    args.add_argument("--go", type=Path, required=True, help="Go toolchain executable for binary provenance")
    args.add_argument("--directory", type=Path, required=True)
    args.add_argument("--validators", type=int, choices=(4, 7), default=4)
    args.add_argument("--sustained-transfers", type=int, default=0)
    values = args.parse_args(argv)
    print(json.dumps(run(values.cometbft.resolve(strict=True), values.helper.resolve(strict=True),
                         values.directory, count=values.validators, go=values.go.resolve(strict=True),
                         sustained_transfers=values.sustained_transfers), indent=2))


if __name__ == "__main__":
    main()
