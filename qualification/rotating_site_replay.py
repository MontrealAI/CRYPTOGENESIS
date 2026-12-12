"""Keyless verification of rotating TEST domains from independently retained cuts.

Supply the archive directory, the ordered checkpoints file and its independently
retained SHA-256. Each slot supplies its opening, isolated and terminal cuts.
The optional policy file digest authenticates a signed terminal witness bundle.
Use --require-witnesses to require a current signed checkpoint in every domain.

Use --duty-window for deduplicated, replay-bound duty and roster counts.
For signed boundary checks add --window-witnesses DIR --window-sha256 PIN
as documented in qualification.rotating_window.

For the historical one-host control, extract public artifact 16564999362 and run
python -m qualification.rotating_site_replay PUBLIC_DIRECTORY
    --cuts tests/fixtures/rotating-site-cuts-48868247153.json
    --cuts-sha256 e8676fbc3767924c3d66a552a08f240c7b0778920a3eadf59fb324fcc2982b6e
    --archive-at-unix 1797020712
as one command. The control has only a source-domain TEST witness bundle.
"""

from argparse import ArgumentParser, RawDescriptionHelpFormatter
from pathlib import Path
from time import time

from cryptogenesis import codec, history, native_federation as federation, wallet
from cryptogenesis import validator_registry_governance as governance
from cryptogenesis.genesis_ceremony import verify_native_consents
from cryptogenesis.ledger import SOV_DYNAMIC_ROSTER_OPERATION, _integer, _object
from cryptogenesis.research_storage import HEX, read_bounded, sha256
from cryptogenesis.rotating_federation_history import RotatingFederationHistory

from . import rotating_window, validator_certificate_duties as duties
from .unified_network import StandardCrypto, verify_certified
from .unified_rules import StandardNativeLedger
from .validation_transcendence import require


CUTS = ("opening", "isolated", "terminal")


def read_cuts(path, pin, *, require_witnesses):
    raw = read_bounded(path, codec.MAX_BYTES)
    require(sha256(raw) == pin, "retained TEST checkpoint file differs from its independent pin")
    plan = _object(codec.loads(raw), {"schema", "domains"}, "retained TEST checkpoints")
    rows = plan["domains"]
    require(plan["schema"] == "sovereign.rotating-test-site-cuts.v1" and type(rows) is list and len(rows) >= 2,
            "expected ordered rotating TEST domain checkpoints")
    for slot, row in enumerate(rows):
        _object(row, {*CUTS, "witness_policy_sha256"}, "TEST domain cuts")
        for phase in CUTS:
            row[phase] = duties.checkpoint(row[phase], minimum_height=0 if phase == "opening" else 1)
        require(len({row[phase]["chain_id"] for phase in CUTS}) == 1, "domain cuts mix different chains")
        require(row["opening"]["height"] < row["isolated"]["height"] <= row["terminal"]["height"],
                "domain cuts are out of order")
        policy = row["witness_policy_sha256"]
        if policy is not None or require_witnesses:
            require(type(policy) is str and HEX.fullmatch(policy),
                    f"domain {slot} lacks a valid witness policy file pin")
    return rows


def initialize(root, cuts, at_unix):
    backend = StandardCrypto()
    chains, readers, witness_keys = [], [], set()
    public = root / "causal-history"
    for slot, row in enumerate(cuts):
        directory = root / f"domain-{slot}"
        genesis, fetch = duties.read_archive(directory, "component")
        chain = StandardNativeLedger(genesis, backend)
        require(federation.rotating(genesis) and federation.slot(chain) == slot
                and chain.chain_id == row["terminal"]["chain_id"], "TEST domain differs from its retained identity")
        require(codec.canonical(genesis) == codec.canonical(wallet.read_json(public / f"genesis-{slot}.json")),
                "source genesis differs from the feed")
        verify_native_consents(chain, wallet.read_json(directory / "genesis-possession.json"))
        if row["witness_policy_sha256"] is not None:
            witness = duties.WitnessFiles(directory / "recovery-witness-policy.json",
                                          directory / "recovery-witness-checkpoint.json",
                                          row["witness_policy_sha256"], at_unix)
            witness_keys.update(witness.authenticate(row["terminal"], backend))
        chains.append(chain)
        readers.append(fetch)
    # A witness credential must also be separate from roles on every other domain.
    for chain in chains:
        history._observes_history(witness_keys)(chain, None)
    index = RotatingFederationHistory(chains[0], receipt_budget=sum(row["terminal"]["height"] for row in cuts))
    require(index.registry["domains"] == len(chains), "missing TEST domain")
    for chain in chains:
        index.bind(chain)
        index.add_source(chain.genesis)
    return chains, readers, index, witness_keys


class DomainAudit:
    def __init__(self):
        self.joins = self.exits = self.payments = self.jobs = 0
        self.assigned, self.performed, self.included = set(), set(), set()
        self.handoffs, self.reservations = [], {}

    def observe(self, parent, advanced, seal, phase, window=None):
        block = seal["native_block"]
        for transaction in block["body"]["transactions"]:
            intent = transaction["body"]
            kind, payload = intent["kind"], intent["payload"]
            if kind == SOV_DYNAMIC_ROSTER_OPERATION:
                change = payload["change"]["kind"]
                self.joins += change == governance.REGISTER
                self.exits += change == governance.EXIT
            if phase == "isolated":
                self.payments += kind == "transfer"
                self.jobs += kind == "compute" and payload["action"] == "job_settle"
                if kind == "domain_reserve":
                    for position in range(len(federation._outputs(intent))):
                        self.reservations[federation.entitlement(intent, position)] = advanced.height
                elif kind.startswith("domain_"):
                    raise ValueError("a remote decision or closure was certified inside the isolated window")
        if phase == "isolated":
            if window is not None:
                window.schedule(parent)
            self.assigned.update(parent._state["validators"])
            for duty in duties._duties(parent, seal, advanced.tip):
                if window is not None:
                    window.duty(duty)
                self.performed.add(duty["validator"])
                if "application_certificate" in duty["proof_sha256"]:
                    self.included.add(duty["validator"])
            rotation = duties._rotation(parent, advanced, block)
            if rotation and set(parent._state["validators"]).isdisjoint(advanced._state["validators"]):
                self.handoffs.append(advanced.height)

    def report(self, chain):
        require(self.jobs and self.payments, "local funded work and payments must both finalize in the window")
        records = chain._state[federation.FIELD]["outgoing"]
        settled = [height for identity, height in self.reservations.items() if records[identity]["status"] == "settled"]
        spanning = [height for height in self.handoffs if any(start < height for start in settled)]
        return {"slot": federation.slot(chain), "terminal": duties._head(chain), "joins": self.joins,
                "retirements": self.exits, "disjoint_handoffs_spanned_by_settlement": spanning,
                "window_assigned": len(self.assigned), "window_performed": len(self.performed),
                "window_certificate_included": len(self.included), "window_payments": self.payments,
                "window_funded_jobs": self.jobs, "settled_window_reservations": len(settled)}


def verify(root, cuts, *, at_unix, audit_window=False, witnesses=None, observer=None):
    chains, readers, index, keys = initialize(root, cuts, at_unix)
    window = rotating_window.DutyWindow() if audit_window or witnesses is not None else None
    signed = None
    if witnesses is not None:
        signed = rotating_window.boundaries(root, cuts, *witnesses, at_unix, chains[0].crypto)
    audits = [DomainAudit() for _ in chains]
    balances = {}
    position = 0
    for phase in CUTS:
        # Consume the exact causal prefix ending at the independently pinned cut.
        end = sum(row[phase]["height"] for row in cuts)
        while position < end:
            position += 1
            path = root / "causal-history" / f"{position:012d}.json"
            event = _object(wallet.read_json(path, max_bytes=chains[0].round_envelope_budget),
                            {"slot", "block"}, "causal TEST event")
            slot = _integer(event["slot"], 0, len(chains) - 1, "source slot")
            parent = chains[slot]
            require(parent.height < cuts[slot][phase]["height"], "causal event crosses a retained cut")
            seal = readers[slot](parent, parent.height + 1)
            require(codec.canonical(event["block"], max_bytes=parent.round_envelope_budget)
                    == codec.canonical(seal["native_block"], max_bytes=parent.round_envelope_budget),
                    "causal history differs from the authenticated round seal")
            advanced = verify_certified(parent, seal, witness_keys=keys)
            index.append(slot, seal["native_block"])
            audits[slot].observe(parent, advanced, seal, phase, window)
            if observer is not None:
                observer(slot, parent, advanced, seal, phase)
            chains[slot] = advanced
        for slot, chain in enumerate(chains):
            require(duties._head(chain) == cuts[slot][phase], f"domain {slot} differs from the {phase} checkpoint")
        if window is not None:
            window.cut(phase, chains)
        balances[phase] = federation.reconcile(chains, index.registry)
    isolated, final = balances["isolated"], balances["terminal"]
    require(isolated["in_transit"] > 0 and isolated["entitlements"]["pending"] > 0
            and isolated["application_escrow"] == 0, "isolated cut lacks safe pending settlement or completed work")
    require(final["spendable"] == final["supply"] and final["in_transit"] == final["application_escrow"] == 0
            and all(final["entitlements"][name] == 0 for name in ("pending", "claimed", "cancelled")),
            "terminal TEST supply or settlement is unresolved")
    domains = [audit.report(chain) for audit, chain in zip(audits, chains, strict=True)]
    require(any(row["joins"] and row["retirements"] and row["disjoint_handoffs_spanned_by_settlement"]
                for row in domains), "missing governed lifecycle and settled transfer spanning a disjoint handoff")
    result = {"scope": "keyless TEST replay over pinned cuts", "events": position, "domains": domains,
              "balances": balances, "signed_terminal_slots": [i for i, row in enumerate(cuts)
                                                              if row["witness_policy_sha256"] is not None],
              "physical_independence_verified": False, "live_concurrency_verified": False,
              "custody_verified": False, "production_authorized": False}
    if window is not None:
        result["duty_window"] = window.report()
        result["signed_observations"] = signed
    return result


def main():
    parser = ArgumentParser(description=__doc__, formatter_class=RawDescriptionHelpFormatter)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--cuts", type=Path, required=True)
    parser.add_argument("--cuts-sha256", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--archive-at-unix", type=int, help="historical verification at a retained observation time")
    mode.add_argument("--require-witnesses", action="store_true", help="require current signatures on every terminal")
    parser.add_argument("--duty-window", action="store_true", help="count unique duties and continuous eligibility")
    parser.add_argument("--window-witnesses", type=Path, help="separate public bundles for all three cuts per site")
    parser.add_argument("--window-sha256", help="independently retained SHA-256 of observations.json")
    args = parser.parse_args()
    if (args.window_witnesses is None) != (args.window_sha256 is None):
        parser.error("both window witness directory and independent observations digest are required")
    witnesses = (args.window_witnesses, args.window_sha256) if args.window_witnesses is not None else None
    try:
        cuts = read_cuts(args.cuts, args.cuts_sha256, require_witnesses=args.require_witnesses or witnesses is not None)
        at_unix = int(time()) if args.archive_at_unix is None else args.archive_at_unix
        result = verify(args.archive, cuts, at_unix=at_unix, audit_window=args.duty_window, witnesses=witnesses)
        result.update(cuts_sha256=args.cuts_sha256, historical_at_unix=args.archive_at_unix,
                      witness_checked_at_unix=at_unix if result["signed_terminal_slots"] else None)
        print(codec.canonical(result).decode("ascii"))
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
