"""Loopback test driver only. No HTTP control surface or change to peer rules."""
from pathlib import Path
import runpy
import sys

from cryptogenesis import history, ledger, wallet, wallet_network
from qualification.unified_network import StandardCrypto

NEW = "validator-4"


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def main():
    entry = runpy.run_path(str(Path(__file__).with_name("service.py")))["main"]
    lab = entry.__globals__
    root = Path(sys.argv[1]).resolve()
    first = "--init" in sys.argv
    original = lab["ROLES"]
    spare, outgoing = original[-2:]
    after = (*original[:-1], NEW)
    crypto = StandardCrypto()
    peers = None
    if not first:
        # No startup with a caller-declared list. Check the retained history
        # before choosing which four durable signer stores to reopen.
        profile = wallet.read_json(root / "profile.json")
        require(wallet_network.profile_pin(profile) == sys.argv[sys.argv.index("--pin")+1], "profile")
        checkpoint = wallet.read_json(root / "6.json")
        recovered, _ = history.verify_history(root / "history.jsonl", profile["witness_policy"],
            profile["witness_pin"], checkpoint, at_unix=checkpoint["statement"]["issued_at"], minimum_height=6)
        require(recovered.height == 6 and set(recovered.state["validators"]) == set(after)
                and outgoing in recovered.state["retired_validators"], "unexpected recovery roster")
        lab["ROLES"] = after

    class Exercise(lab["Cohort"]):
        def __init__(self, directory, initial, keys):
            nonlocal peers
            if first:
                keys[NEW] = wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
                wallet.save_wallet(root / NEW, keys[NEW])
            super().__init__(directory, initial, keys)
            peers = self

        def stage_wallet(self, identity, version, keys):
            if first:
                return super().stage_wallet(identity, version, keys)
            saved = wallet.load_wallet(self.root / identity / f"wallet-{version}.json", crypto)
            expected = recovered.state["validators"][identity]
            require(ledger.make_policy(saved.values()) == ledger.make_policy(keys.values()) == expected,
                    "unexpected recovered policy")

    class Driver(lab["Service"]):
        def drive(self):
            super().drive()
            if not first:
                return
            h = self.chain.height
            if h == 3 and spare in peers.members:
                # Force D to certify the first payment and the handover, then
                # force E to certify the return. Never count passive observers.
                peers.status(spare, 3)
                peers.stop(spare)
            if h == 4 and (root / "replace").is_file() and outgoing in peers.members:
                entrant = wallet.load_wallet(root / NEW, crypto)
                body = self.chain.transaction("replace_validator", "governance", {
                    "incoming": NEW, "outgoing": outgoing, "policy": ledger.make_policy(entrant.values())})
                approvals = {n: wallet.sign_message(crypto, wallet.load_wallet(root / n, crypto),
                             ledger.tx_message(body)) for n in sorted(self.chain.state["governors"])[:3]}
                item = ledger.envelope(body, approvals=approvals,
                    proof=wallet.sign_message(crypto, entrant, ledger.proof_message(body)))
                require(self.relay.offer(item)["accepted"], "replacement refused")
                for name in tuple(peers.members):
                    peers.status(name, 5)
                peers.stop(outgoing)
                peers.start([NEW])
                require(peers.status(NEW, 5)["sources"] == {str(i): "peer-sync" for i in range(1, 6)},
                        "entrant failed to sync")
                self.refresh()
                require(self.chain.height == 5 and set(self.chain.state["validators"]) == set(after), "roster")
                (root / "switched").touch(exist_ok=False)
            if h == 6 and spare not in peers.members:
                peers.start([spare])
                require(peers.status(spare, 6)["sources"]["6"] == "peer-sync", "rejoin failed")
                for name in after:
                    require(peers.status(name, 6)["tip"] == self.chain.tip, "tip mismatch")
                (root / "rejoined").touch(exist_ok=False)

    lab.update(Cohort=Exercise, Service=Driver)
    entry()


if __name__ == "__main__":
    main()
