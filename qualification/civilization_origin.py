"""Produce or cold-read a single, local, valueless allocation rehearsal per directory."""

from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis import genesis_ceremony, wallet
from cryptogenesis.wallet_storage import private_directory, private_lock, sync_directory

from .founding_bootstrap import proposal
from .founding_monetary_rehearsal import VerifyOnlyCrypto, certify_test_allocations, exact_allocations
from .native_history import NativeHistory


def replay(directory, pin):
    """The supplied pin identifies a TEST case, never a live witness or opening decision."""
    root = Path(directory)
    sealed = root / "sealed-test"
    origin = wallet.read_json(sealed / "genesis.json")
    approvals = wallet.read_json(sealed / "consents.json")
    seal = wallet.read_json(root / "seal.json")
    amount, expected = exact_allocations(proposal())
    if origin.get("native_asset") != {"symbol": "TEST", "decimals": 9} or "financial_authority" in origin:
        raise ValueError("a valueless TEST origin is required")
    with closing(NativeHistory(origin, pin["chain_id"], lambda _: seal, backend=VerifyOnlyCrypto())) as reader:
        genesis_ceremony.verify_native_consents(reader.ledger, approvals)
        def balances():
            return {k: a["balance"] for k, a in reader.ledger.state["accounts"].items()}
        if expected != balances() or amount != 10**18:
            raise ValueError("unexpected opening allocation")
        reader.advance(1, pin["tip"])
        expected["treasury"] -= 1
        expected["ecosystem"] += 1
        if balances() != expected or sum(expected.values()) != amount:
            raise ValueError("TEST accounting mismatch")
        state = reader.ledger.state_commitment()
        return {"chain_id": reader.ledger.chain_id, "tip": reader.ledger.tip, "state_root": state,
                "height": reader.ledger.height, "supply_atoms": str(amount),
                "balances_atoms": {k: str(v) for k, v in expected.items()},
                "approvals": len(approvals["approvals"]), "native_asset": "TEST",
                "post_genesis_issuance": "0", "independently_witnessed": False,
                "production_authorized": False}


def establish(directory, case):
    """Persist the certificate and case before returning. A lost reply resumes the same origin."""
    root = private_directory(directory, "private TEST workspace required")
    target = root / "origin"
    with private_lock(root / "origin.lock"):
        if not target.exists():
            with TemporaryDirectory(dir=root) as staging:
                ready = Path(staging) / "ready"
                receipt = certify_test_allocations(proposal(), ready)
                pin = {"chain_id": receipt["test_chain_id"], "tip": receipt["certified_tip"], "case": case}
                wallet.write_json(ready / "pin.json", pin)
                proof = replay(ready, pin)
                wallet.write_json(ready / "checkpoint.json", proof)
                sync_directory(ready / "sealed-test")
                sync_directory(ready)
                ready.rename(target)
                sync_directory(root)
                return proof
        private_directory(target, "private TEST origin required", create=False)
        pin = wallet.read_json(target / "pin.json")
        if pin["case"] != case:
            raise ValueError("case does not match retained test origin")
        proof = replay(target, pin)
        if proof != wallet.read_json(target / "checkpoint.json"):
            raise ValueError("retained checkpoint does not match TEST history")
        return proof


def continuity(directory, pin):
    """Read the certified balances and model loss of new signing capabilities only."""
    from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS

    if not pin or replay(directory, pin) != pin:
        raise ValueError("first obtain and verify the local TEST checkpoint")
    root = Path(directory)
    genesis = wallet.read_json(root / "sealed-test" / "genesis.json")
    seal = wallet.read_json(root / "seal.json")
    with closing(NativeHistory(genesis, pin["chain_id"], lambda _: seal, backend=VerifyOnlyCrypto())) as history:
        history.advance(pin["height"], pin["tip"])
        chain = history.ledger
        if chain.state_commitment() != pin["state_root"]:
            raise ValueError("retained ownership differs from checkpoint")
        state = chain.state
        def loss(missing):
            excluded = set(state["retired_families"]) | {chain._family(alg) for alg in missing}
            def count(group):
                return sum(chain._policy_ready(policy, excluded) for policy in state[group].values())
            locked = sorted(name for name, account in state["accounts"].items()
                            if not chain._account_ready(account, excluded))
            voters = count("validators")
            governors = count("governors")
            return {"unavailable": list(missing), "voters": voters, "governors": governors, "locked": locked,
                    "hold": bool(locked) or voters < chain.quorum or governors * 3 <= 2 * len(state["governors"])}
        families = tuple(PQ_ONLY_ALGORITHMS)
        trials = [loss(()), *(loss((alg,)) for alg in families), loss(families)]
        return {"schema": "sovereign.studio.continuity-test.v1", "state_root": pin["state_root"],
                "balances_atoms": pin["balances_atoms"], "quorum": chain.quorum, "trials": trials,
                "enrolled_recovery": sorted(k for k, v in state["accounts"].items() if v.get("recovery")),
                "scope": "Modeled signing loss. Historical verifiers and their shared provider remain available.",
                "migration_approved": False, "signing_authorized": False, "production_authorized": False}
