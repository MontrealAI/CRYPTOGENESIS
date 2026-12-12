"""One offline ledger projection, with no signer processes or admission rights."""
from contextlib import ExitStack
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from qualification import committee_rotation_campaign as c


def forecast(library):
    roles = tuple(f"offline-{i}" for i in range(7))
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        private = Path(tmp)
        public = private / "projection"
        public.mkdir()
        transport = c.lab_transport(private / "tls", {r: 20000+i for i, r in enumerate(roles)})
        crypto = c.ComponentCrypto(library)
        genesis, keys, policies, evidence, records, registry = c.fixture(
            crypto, transport, roles[:4], incremental_payees=True, committee_size=6)
        genesis["name"] = "Offline seven-role TEST funding projection only"
        chain = c.StandardNativeLedger(genesis, crypto)
        peers = c.Peers(public, private, chain, keys, transport, library, stack, 7, False,
                        bounded_follower_sync=True, shared_public_proofs=True, capture_duties=True,
                        public_proof_reservation=335544320)
        plan, _ = c.preflight(peers, policies, evidence, records, registry, 12, 5, False, 6,
                              forecast_only=True, paid_seven=True)
        c.require(plan is None and not peers.peers and chain.height == 0 and not list((private/"intents").iterdir()),
                  "offline preview started a role, retained intents or changed the chain")
        data = json.loads((public / "rotation-preflight.json").read_bytes())
        rewards = dict.fromkeys(roles, 0)
        for index, draw in enumerate(data["rotations"]):
            for role in draw["incoming"] if index < 2 else draw["outgoing"]:
                rewards[role] += (12 if index == 0 else 45 if index == 1 else 15 if index == 2 else 10)
        c.require(rewards == data["rewards_before_exit"] and len(data["proposal_tips"]) == 47,
                  "unreconciled fee allocation or incomplete proposal sequence")
        data.update(qualifying_trials=0, operators_started=0, certified_height=chain.height,
                    scheduled_duties=sum(3*len(d["outgoing"]) for d in data["rotations"][2:]),
                    seeds=[c.smoke_seed(i) for i in range(1, 13)])
        return data


if __name__ == "__main__":
    if not sys.flags.isolated or not __debug__:
        raise SystemExit("use the isolated installed build")
    print(json.dumps(forecast(Path(sys.argv[1])), indent=2, sort_keys=True))
