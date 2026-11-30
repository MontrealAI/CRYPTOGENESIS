"""Run the correlated-capability and fail-closed signing rehearsal on disposable chains."""

from __future__ import annotations

import argparse
from contextlib import ExitStack, contextmanager
import json
import multiprocessing
from pathlib import Path
import tempfile
from time import monotonic_ns

from . import operations, sovereign_portfolio
from .archive import verify_archive, write_archive
from .codec import canonical
from .crypto import SUPPORTED_ALGORITHMS
from .ledger import LedgerError, RESEARCH_RESERVE_ALGORITHM, block_message, envelope, make_policy, proof_message, tx_message
from .network import Coordinator, LocalNetwork
from .node import NodeError, ResearchServer, Store
from .regeneration import initialize
from .wallet import load_wallet, new_keys, read_json, save_wallet, sign_message, write_json

PQ_FAMILIES = sovereign_portfolio.POST_QUANTUM
SHOR_FAMILIES = sovereign_portfolio.SHOR
SCHEMA = "cryptogenesis.quantum-catastrophe.v1"


def _reject(expected_error, action, reason=None):
    try:
        action()
    except expected_error as error:
        return reason is None or reason in str(error)
    return False


def _wallet(root, chain, identity):
    validators = chain.state["validators"]
    policy = validators[identity] if identity in validators else chain.state["accounts"][identity]["policy"]
    versioned = operations._wallet_path(root, identity, policy["version"])
    path = versioned if versioned.is_file() else operations._wallet_path(root, identity)
    keys = load_wallet(path, chain.crypto)
    if any(key.public_key != policy["keys"].get(name) for name, key in keys.items()):
        raise LedgerError("experiment wallet does not match its certified role")
    return keys


def _signature(chain, keys, message, families):
    allowed = {name: key for name, key in keys.items() if SUPPORTED_ALGORITHMS[name].family in families}
    return sign_message(chain.crypto, allowed, message)


def _transfer(chain, keys, families, amount):
    body = chain.transaction("transfer", "alice", {"to": "bob", "amount": amount})
    return envelope(body, _signature(chain, keys, tx_message(body), families))


def _stop(process):
    process.terminate()
    process.join(5)
    if process.is_alive():
        process.kill()
        process.join(5)


def _serve_observer(root, identity, ready):
    """Expose an authenticated local replay without opening any signing wallet."""
    root = Path(root)
    genesis = read_json(root / "genesis.json")
    token = read_json(root / "control.json")["tokens"][identity]
    store = Store(root / "nodes" / identity, genesis, validator=identity)
    try:
        with ResearchServer(("127.0.0.1", 0), store, token, read_only=True) as server:
            with ready:
                ready.send(f"http://127.0.0.1:{server.server_port}")
            server.serve_forever(poll_interval=0.2)
    finally:
        store.close()


@contextmanager
def _observe_only(root, identities):
    context = multiprocessing.get_context("spawn")
    endpoints = {}
    with ExitStack() as exits:
        for identity in identities:
            receiver, sender = context.Pipe(duplex=False)
            exits.callback(receiver.close)
            with sender:
                process = context.Process(target=_serve_observer, args=(str(root), identity, sender), daemon=True)
                process.start()
            exits.callback(_stop, process)
            if not receiver.poll(30):
                raise NodeError(f"read-only validator {identity} did not report readiness")
            try:
                endpoints[identity] = receiver.recv()
            except EOFError as exc:
                raise NodeError(f"read-only validator {identity} could not replay its database") from exc
        write_json(root / "endpoints.json", endpoints, replace=True)
        yield Coordinator(root)


def _capture_boundary(root, coordinator, chain, capability, check):
    """Exercise policies with genuine, authorized fixture keys for one modeled capability."""
    roles = coordinator.validators[:chain.quorum]
    wallets = {role: _wallet(root, chain, role) for role in (*roles, "alice")}
    reserve_eligible = RESEARCH_RESERVE_ALGORITHM in chain.active_algorithms
    expected_capability = sovereign_portfolio.RSA if reserve_eligible else sovereign_portfolio.EDWARDS
    tag = "reserve eligible" if reserve_eligible else "genesis"
    partial = _transfer(chain, wallets["alice"], capability, 41)
    check(f"{tag}: fixture signs with the expected single eligible family",
          {SUPPORTED_ALGORITHMS[name].family for name in partial["signatures"]} == {expected_capability})
    check(f"{tag}: capability alone cannot authorize an asset transfer",
          _reject(LedgerError, lambda: coordinator.submit(partial), "insufficient distinct active"))

    validator = roles[0]
    current = chain.state["validators"][validator]
    replacement = new_keys(chain.crypto, chain.active_algorithms)
    policy = make_policy(replacement.values(), version=current["version"] + 1, threshold=current["threshold"])
    body = chain.transaction("rotate_validator", "governance", {"validator": validator, "policy": policy})
    proof = sign_message(chain.crypto, replacement, proof_message(body))
    approvals = {role: _signature(chain, keys, tx_message(body), capability)
                 for role, keys in wallets.items() if role in roles}
    check(f"{tag}: capability cannot authorize governance even with a valid replacement proof",
          _reject(LedgerError, lambda: coordinator.submit(envelope(body, proof=proof, approvals=approvals)),
                  "insufficient distinct active"))

    proposal = chain.prepare_block([_transfer(chain, wallets["alice"], PQ_FAMILIES, 53)])
    votes = {role: _signature(chain, wallets[role], block_message(proposal), capability) for role in roles}
    certificate = {"body": proposal, "certificate": votes}
    check(f"{tag}: certificate with quorum identities but one affected family is refused offline",
          _reject(LedgerError, lambda: chain.fork().commit(certificate), "insufficient distinct active"))
    check(f"{tag}: each live validator rejects that incomplete certificate",
          all(_reject(NodeError, lambda: coordinator._request(url, "/commit", token=coordinator.control["tokens"][role],
                                                             data=certificate))
              for role, url in coordinator.endpoints().items()))
    check(f"{tag}: rejected account, governance and certificate attempts leave the live head unchanged",
          all(coordinator._matches(coordinator._status(role, url), chain)
              for role, url in coordinator.endpoints().items()))


def run_case(output: Path, disabled_family: str):
    if disabled_family not in PQ_FAMILIES:
        raise ValueError("qualification requires an explicitly modeled PQ family")
    started = monotonic_ns()
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    results = []
    surviving = PQ_FAMILIES - {disabled_family}

    def check(name, condition):
        passed = bool(condition)
        results.append({"name": name, "passed": passed})
        write_json(output / "progress.json", {"disabled_family": disabled_family, "checks": results}, replace=True)
        if not passed:
            raise LedgerError(f"{disabled_family}: {name}")

    with tempfile.TemporaryDirectory(prefix="sovereign-quantum-qualification-") as work:
        root = Path(work) / "chain"
        genesis = initialize(root)
        with LocalNetwork(root):
            coordinator = Coordinator(root)
            identities = coordinator.validators

            def committed(receipt):
                if set(receipt["committed_nodes"]) != set(identities):
                    raise NodeError("qualification requires every validator to acknowledge this block")
                return receipt["block"]

            committed(operations.transfer(root, "alice", "bob", 19))
            initial, _ = coordinator.snapshot()
            _capture_boundary(root, coordinator, initial, SHOR_FAMILIES, check)
            curve = committed(operations.retire(root, sovereign_portfolio.EDWARDS))
            check("Edwards retirement certifies with both post-quantum families", _certificate_families(curve) == {PQ_FAMILIES})
            committed(operations.admit_reserve(root))
            for account in ("alice", "bob"):
                committed(operations.rotate(root, account))
            for identity in identities:
                committed(operations.rotate_validator(root, identity))
            regenerated, _ = coordinator.snapshot()
            check("classical reserve is enrolled in every spending and validator policy",
                  all(RESEARCH_RESERVE_ALGORITHM in policy["keys"] for policy in (
                      *(item["policy"] for item in regenerated.state["accounts"].values()),
                      *regenerated.state["validators"].values(),
                  )))
            _capture_boundary(root, coordinator, regenerated, SHOR_FAMILIES, check)

            rsa = committed(operations.retire(root, sovereign_portfolio.RSA))
            check("RSA retirement governance and finality require both post-quantum families",
                  _certificate_families(rsa) == {PQ_FAMILIES}
                  and _bundle_families(rsa["body"]["transactions"][0]["approvals"]) == {PQ_FAMILIES})
            restored, _ = coordinator.snapshot()
            wallet = _wallet(root, restored, "alice")
            outgoing = _transfer(restored, wallet, PQ_FAMILIES, 7)
            next_block = committed(coordinator.submit(outgoing))
            check("both trusted post-quantum families authorize spending and finality after classical retirement",
                  _bundle_families({"alice": outgoing["signatures"]}) == {PQ_FAMILIES}
                  and _certificate_families(next_block) == {PQ_FAMILIES})

            final, blocks = coordinator.snapshot()
            anchor = {"chain_id": final.chain_id, "tip": final.tip, "height": final.height}
            full_wallet = _wallet(root, final, "alice")
            retained = _transfer(final, full_wallet, PQ_FAMILIES, 11)
            partial = _transfer(final, full_wallet, surviving | {sovereign_portfolio.RSA}, 11)
            check("disabling a post-quantum family leaves insufficient trusted authorization despite retained RSA material",
                  _reject(LedgerError, lambda: final.prepare_block([partial]), "insufficient distinct active"))
            check("the platform rejects policy retirement below the published two-family floor",
                  _reject(LedgerError, lambda: final.governance_retired_families(disabled_family), "at least two"))

        # Remove the unavailable key from each writable current fixture. A
        # retired RSA key remains deliberately present but is ineligible.
        for identity in (*identities, "alice", "bob"):
            wallet = _wallet(root, final, identity)
            available = {name: key for name, key in wallet.items()
                         if SUPPORTED_ALGORITHMS[name].family != disabled_family}
            policy = final.state["validators"][identity] if identity in identities else final.state["accounts"][identity]["policy"]
            for version in (None, policy["version"]):
                save_wallet(operations._wallet_path(root, identity, version), available, replace=True)
            if identity in identities:
                check(f"{identity}: signing role refuses the impaired wallet against durable history",
                      _reject(NodeError, lambda: _open_signer(root, identity, genesis, available), "lacks the current active keys"))

        with _observe_only(root, identities) as coordinator:
            prefix, _ = coordinator.snapshot()
            check("all four signing nodes reopen as read-only observers on the same certified head",
                  prefix.tip == final.tip and coordinator.synchronize(prefix, blocks).keys() == set(identities))
            check("even a previously authorized account envelope cannot gain finality in read-only operation",
                  _reject(NodeError, lambda: coordinator.submit(retained), "fewer than three valid validator votes"))
            after, _ = coordinator.snapshot()
            check("halt preserves finalized identity, balances and certified history",
                  after.height == final.height and after.tip == final.tip and after.state == final.state
                  and {name: item["balance"] for name, item in after.state["accounts"].items()} == {"alice": 974, "bob": 26})

        archive = output / "ledger.jsonl"
        write_archive(archive, genesis, blocks)
        replay = verify_archive(archive, expected_chain_id=anchor["chain_id"], expected_tip=anchor["tip"])
        check("independent replay reproduces the terminal commitment recorded before the halt",
              replay.height == final.height and canonical(replay.state) == canonical(final.state))

    report = {
        "schema": SCHEMA, "status": "passed", "disabled_family": disabled_family,
        "retired_families": sorted(SHOR_FAMILIES), "trusted_signing_family_available": sorted(surviving),
        "stop_reason": "one_post_quantum_signing_family_unavailable", "result": "secure_operational_halt",
        "anchor": anchor, "checks": results, "archive_bytes": archive.stat().st_size,
        "elapsed_ms": (monotonic_ns() - started) // 1_000_000,
        "qualified_post_quantum_replacement": False,
    }
    write_json(output / "report.json", report)
    return report


def _open_signer(root, identity, genesis, keys):
    store = Store(root / "nodes" / identity, genesis, validator=identity, keys=keys)
    store.close()


def _bundle_families(bundles):
    return {frozenset(SUPPORTED_ALGORITHMS[name].family for name in bundle) for bundle in bundles.values()}


def _certificate_families(block):
    return _bundle_families(block["certificate"])


def verify(directory):
    reports = []
    for disabled in sorted(PQ_FAMILIES):
        output = directory / disabled
        item = read_json(output / "report.json")
        if item["schema"] != SCHEMA or item["disabled_family"] != disabled or item["status"] != "passed":
            raise LedgerError("report does not match the requested qualification case")
        anchor = item["anchor"]
        transitions = []

        def observe(chain, _block):
            state = chain.state
            phase = (tuple(state["retired_families"]), tuple(state["admitted_reserves"]))
            if not transitions or phase != transitions[-1]:
                transitions.append(phase)

        chain = verify_archive(output / "ledger.jsonl", expected_chain_id=anchor["chain_id"], expected_tip=anchor["tip"],
                               observe_state=observe)
        if (chain.height != anchor["height"] or chain.state["retired_families"] != sorted(SHOR_FAMILIES)
                or transitions != [((), ()), ((sovereign_portfolio.EDWARDS,), ()),
                                   ((sovereign_portfolio.EDWARDS,), (RESEARCH_RESERVE_ALGORITHM,)),
                                   (tuple(sorted(SHOR_FAMILIES)), (RESEARCH_RESERVE_ALGORITHM,))]
                or {name: item["balance"] for name, item in chain.state["accounts"].items()} != {"alice": 974, "bob": 26}):
            raise LedgerError("replayed terminal state does not match the qualification profile")
        reports.append({"disabled_family": disabled, "height": chain.height, "tip": chain.tip, "verified": True})
    return {"status": "passed", "verification_scope": "replay against the live run's recorded terminal commitment",
            "scenarios": reports}


def run(directory):
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    results = [run_case(directory / disabled, disabled) for disabled in sorted(PQ_FAMILIES)]
    summary = {"schema": SCHEMA, "status": "passed", "scenarios": results,
               "qualified_post_quantum_replacement": False}
    write_json(directory / "public-summary.json", summary)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    result = verify(args.directory) if args.verify_only else run(args.directory)
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
