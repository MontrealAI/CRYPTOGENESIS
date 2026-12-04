"""Prepare, fund and resume a certified, valueless productive campaign with separate role custody."""

from argparse import ArgumentParser
from contextlib import contextmanager
import fcntl
from hashlib import sha256
from pathlib import Path
import re

from cryptogenesis import ledger, sdk, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.crypto import KeyPair
from cryptogenesis.submission import transaction_id
from qualification import institution_fixture
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import (
    frontier_capture as capture,
    native_jobs,
    native_sdk,
    omega_assets,
    omega_campaign,
    omega_capital,
    omega_commerce,
)


HEX = re.compile(r"[a-f0-9]{64}\Z")
BASE_SOURCE = "c28c8b96ee8aed4569fa3cecbda7c47ef7e6b997"


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(data):
    return sha256(data).hexdigest()


def pin(kind, value):
    return digest("civilization-native-" + kind + "-v1", value)


def publish(path, value):
    if path.exists():
        require(
            wallet.read_json(path) == value, f"Previously retained {path.name} differs"
        )
    else:
        wallet.write_json(path, value)


@contextmanager
def campaign_lock(folder, custody):
    require(
        folder.resolve() != custody.resolve()
        and not custody.resolve().is_relative_to(folder.resolve())
        and not folder.resolve().is_relative_to(custody.resolve()),
        "Keep the private custody outside the public campaign",
    )
    custody.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(
        not custody.is_symlink() and (custody.stat().st_mode & 0o077) == 0,
        "Private custody requires mode 0700",
    )
    with (custody / "transaction.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def initialize(folder, custody):
    """Create a fresh valueless genesis once; no enrolled secret is written under the public directory."""
    if (folder / "genesis.json").is_file():
        require(
            (custody / "enrollment.json").is_file(),
            "Existing campaign requires its original simulated custody",
        )
        return
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    retained = custody / "genesis.json"
    if not retained.exists():
        require(
            not (custody / "enrollment.json").exists(), "Incomplete custody enrollment"
        )
        crypto, validators, keys, genesis = institution_fixture.material()
        omega_campaign.policies(genesis)["native_compute"].update(
            omega_commerce=omega_commerce.PROFILE,
            **{native_jobs.BOUND_FIELD: native_jobs.BOUND_PROFILE},
        )
        genesis[omega_capital.FIELD] = omega_capital.PROFILE
        StandardNativeLedger(genesis, crypto)
        for name, ring in keys.items():
            path = custody / name / "keyring.json"
            if path.exists():
                raise ValueError(
                    "Interrupted private bootstrapping requires a new unused custody directory"
                )
            wallet.write_json(
                path,
                {
                    algorithm: {
                        "algorithm": algorithm,
                        "private_pem": item.private_pem.decode("ascii"),
                        "public_key": item.public_key,
                    }
                    for algorithm, item in ring.items()
                },
            )
        wallet.write_json(
            custody / "enrollment.json",
            {
                "validators": list(validators),
                "genesis_sha256": sha(canonical(genesis) + b"\n"),
            },
        )
        wallet.write_json(retained, genesis)
    publish(folder / "genesis.json", wallet.read_json(retained))
    (folder / "seals").mkdir(mode=0o700, exist_ok=True)
    (folder / "actions").mkdir(mode=0o700, exist_ok=True)


def validator_keys(custody, names):
    return {
        name: {
            algorithm: KeyPair(
                algorithm, item["private_pem"].encode("ascii"), item["public_key"]
            )
            for algorithm, item in wallet.read_json(
                custody / name / "keyring.json"
            ).items()
        }
        for name in names
    }


def replay(folder, expected=None, *, max_blocks=None):
    genesis = wallet.read_json(folder / "genesis.json")
    require(
        "financial_authority" not in genesis
        and genesis["native_asset"]["symbol"] == "TEST",
        "Require valueless native TEST",
    )
    initial = StandardNativeLedger(genesis, StandardCrypto())
    files = sorted((folder / "seals").glob("*"))
    if max_blocks is not None:
        require(
            type(max_blocks) is int and max_blocks >= 1,
            "Select a positive verification budget",
        )
        require(
            len(files) <= max_blocks,
            "Native history exceeds the selected verification budget; raise max_blocks to verify this exact head",
        )
    require(
        [p.name for p in files] == [f"{h:08d}.json" for h in range(1, len(files) + 1)],
        "Incomplete certified history",
    )
    history = NativeHistory(
        genesis, initial.chain_id, seal_reader(folder / "seals"), retain_blocks=False
    )
    for h in range(1, len(files) + 1):
        seal = history.read_seal(h)
        chain, _ = history.advance(h, ledger.block_id(seal["native_block"]["body"]))
        sdk.native_supply(chain)
    if expected is not None:
        require(
            state_head(history.ledger) == expected,
            "Certified state differs from the independently supplied head",
        )
    return history


def row(before, after, assignment, packet):
    actor = packet["body"]["actor"]
    state = after._state
    tx = transaction_id(packet)
    action = packet["body"]["payload"].get("action", packet["body"]["kind"])
    receipt = state.get("compute", {}).get("receipts", {}).get(tx)
    if packet["body"]["kind"] == "compute":
        require(
            receipt is not None and receipt["status"] == "committed",
            "Expected a committed Compute receipt",
        )
    change = {
        name: entry["balance"] - before._state["accounts"][name]["balance"]
        for name, entry in state["accounts"].items()
        if entry["balance"] != before._state["accounts"][name]["balance"]
    }
    return {
        "phase": assignment["phase"],
        "height": after.height,
        "transaction": tx,
        "signer": actor,
        "action": action,
        "fee": receipt["fee"] if receipt else packet["body"]["payload"].get("fee", 0),
        "account_deltas": change,
        "evidence_sha256": assignment.get("evidence_sha256"),
        "supply": sdk.native_supply(after),
        "head": state_head(after),
    }


class Campaign:
    def __init__(self, folder, custody, *, max_blocks=None):
        self.folder, self.custody = folder, custody
        self.history = replay(folder, max_blocks=max_blocks)
        roles = wallet.read_json(custody / "enrollment.json")["validators"]
        self.committee = SealingFixture(
            self.history.ledger, roles, validator_keys(custody, roles)
        )
        self.phases = []
        if self.chain.height:
            baseline = StandardNativeLedger(self.chain.genesis, self.chain.crypto)
            from qualification.unified_network import verify_certified

            for h in range(1, self.chain.height + 1):
                seal = self.history.read_seal(h)
                assignment = wallet.read_json(folder / "actions" / f"{h:08d}.json")
                (packet,) = seal["native_block"]["body"]["transactions"]
                require(
                    assignment["packet"] == packet,
                    "Certified action differs from its durable signed intent",
                )
                next_chain = verify_certified(baseline, seal)
                self.phases.append(row(baseline, next_chain, assignment, packet))
                baseline = next_chain
        self.flush()

    @property
    def chain(self):
        return self.committee.ledger

    def flush(self):
        wallet.write_json(self.folder / "phases.json", self.phases, replace=True)

    def performed(self, label):
        return next(
            (record for record in self.phases if record["phase"] == label), None
        )

    def certify(self, label, proposal, *, approval=None, evidence_sha256=None):
        done = self.performed(label)
        if done is not None:
            require(
                done["evidence_sha256"] == evidence_sha256,
                "Retry carries different external evidence",
            )
            return done
        chain = self.chain
        body = (
            chain.transaction(
                "compute",
                proposal["actor"],
                native_sdk.read_proposal(chain, proposal["actor"], proposal),
                valid_for=1,
            )
            if "actor" in proposal and "payload" in proposal and "kind" not in proposal
            else proposal
        )
        h = chain.height + 1
        pending = self.folder / "actions" / f"{h:08d}.json"
        if pending.exists():
            intent = wallet.read_json(pending)
            packet = intent["packet"]
            require(
                intent["phase"] == label
                and packet["body"] == body
                and intent["evidence_sha256"] == evidence_sha256,
                "Different operation already awaits certification at the next native height",
            )
        else:
            from qualification.civilization_assurance import sign

            signatures = sign(self.custody, body["actor"], body, approval=approval)
            packet = ledger.envelope(body, signatures)
            chain.prepare_block([packet])
            intent = {
                "phase": label,
                "packet": packet,
                "evidence_sha256": evidence_sha256,
            }
            wallet.write_json(pending, intent)
        self.committee.include(packet)
        (seal,) = self.committee.seals
        wallet.write_json(self.folder / "seals" / f"{h:08d}.json", seal)
        self.committee.seals.clear()
        self.phases.append(row(chain, self.chain, intent, packet))
        self.flush()
        return self.phases[-1]


def charter(chain, mission, mission_sha):
    require(
        mission["schema"] == "civilization.mission.v1"
        and re.fullmatch("[0-9a-f]{40}", mission["source"]),
        "Invalid prospective mission",
    )
    require(
        len(mission["inputs"]) >= 3
        and all(HEX.fullmatch(v) for v in mission["inputs"].values()),
        "Missing frozen input digests",
    )
    policy = mission["terms"]
    origin = capture.opportunity_id(
        "frontier-omega", mission["opportunity"], pin("discovery", mission["inputs"])
    )
    revision = capture.revision_id(origin, None, pin("mission", mission_sha))
    rights = {
        "schema": capture.RIGHTS,
        "mode": "public",
        "asset": omega_assets.asset_id(chain.chain_id, 1),
        **{k: pin("rights-" + k, v) for k, v in policy["rights"].items()},
    }
    rights_id = capture.rights_id(rights)
    agreements, policies = {}, {}
    for order in policy["entitlements"]:
        label = order["label"]
        require(
            label not in agreements
            and all(order[r] in chain.genesis["accounts"] for r in capture.PRINCIPALS),
            "Duplicate or unknown native entitlement principal",
        )
        statement = {
            "schema": capture.POLICY,
            "classes": ["A", "B"],
            "criterion": pin("criterion", [mission_sha, order["criterion"]]),
            "baseline": pin("comparison", mission["inputs"]),
            "method": pin("evaluation", mission["inputs"]),
            "trust": pin("roles", policy["trust"]),
            "disputes": pin("review", policy["review"]),
            "limits": {"evidence_bytes": 262144, "verification_cpu_ms": 300000},
        }
        agreement = {
            "schema": capture.AGREEMENT,
            "route": capture.BOUND_ROUTE,
            "source": mission["source"],
            "chain_id": chain.chain_id,
            "opportunity": origin,
            "revision": revision,
            "reward_class": order["reward_class"],
            "milestone": label,
            "policy": capture.policy_id(statement),
            "rights": rights_id,
            "dependencies": [],
            **{k: order[k] for k in (*capture.PRINCIPALS, "amount", "expires")},
        }
        capture.agreement_id(agreement)
        agreements[label] = agreement
        policies[label] = statement
    return {
        "schema": "civilization.native-charter.v1",
        "mission_sha256": mission_sha,
        "mission": mission,
        "rights": rights,
        "agreements": agreements,
        "policies": policies,
        "common_administrator": True,
        "financial_authority": False,
    }


def install_scopes(campaign, frozen):
    from qualification import civilization_assurance as assurance

    terms = frozen["mission"]["terms"]
    commercial = terms["commerce"]
    policy = frozen["mission"]["evaluation"]
    jobs = {}
    for order in terms["entitlements"]:
        agreement = frozen["agreements"][order["label"]]
        jobs[capture.job_id(agreement)] = {
            **{
                name: agreement[name]
                for name in (*capture.PRINCIPALS, "amount", "expires")
            },
            "spec": capture.agreement_id(agreement),
            "capture_slot": capture.entitlement_id(agreement)[:64],
            "local_verdict_class": assurance.STAGES[order["stage"]],
        }
    identities = {
        v for job in jobs.values() for k, v in job.items() if k in capture.PRINCIPALS
    } | {
        commercial["customer"],
        terms["successor"]["worker"],
        terms["successor"]["reviewer"],
    }
    grants = {}
    for order in terms["entitlements"]:
        grants.setdefault(order["sponsor"], []).append(
            {"to": order["reviewer"], "amount": terms["stipends"][order["stage"]]}
        )
    grants[commercial["owner"]] = [
        {"to": commercial["supplier"], "amount": commercial["supplier_service"]},
        {"to": terms["successor"]["reviewer"], "amount": terms["stipends"]["FC-S"]},
    ]
    scopes = {}
    for actor in sorted(identities):
        scopes[actor] = assurance.install_scope(
            campaign.custody,
            actor,
            chain_id=campaign.chain.chain_id,
            jobs=jobs,
            asset_contract=commercial["asset_contract"],
            customer_id=campaign.chain.state["accounts"][commercial["customer"]][
                "compute_id"
            ],
            maximum_purchase_units=commercial["licence_price"],
            maximum_successor_units=terms["successor"]["principal"],
            maximum_fee=max(
                commercial["asset_registration_fee"],
                commercial["customer_purchase_fee"],
            ),
            contract_sha256=policy["contract_sha256"],
            population_commitment=policy["population_commitment"],
            transfers=grants.get(actor, []),
        )
    publish(campaign.folder / "role-scope-digests.json", scopes)


def fund(folder, custody, contract, anchor, *, max_blocks=None):
    mission = wallet.read_json(contract)
    raw_sha = sha(contract.read_bytes())
    with campaign_lock(folder, custody):
        initialize(folder, custody)
        from qualification.civilization_native_commerce import preserve_external

        preserve_external(contract, folder / "prospective-mission.json")
        c = Campaign(folder, custody, max_blocks=max_blocks)
        prior = folder / "funding-receipt.json"
        if prior.is_file():
            receipt = wallet.read_json(prior)
            require(
                receipt["mission_sha256"] == raw_sha
                and receipt["charter_sha256"]
                == sha((folder / "charter.json").read_bytes()),
                "Original registered investigation or charter differs",
            )
            floor = receipt["head"]
            prefix = NativeHistory(
                c.chain.genesis,
                floor["chain_id"],
                seal_reader(folder / "seals"),
                retain_blocks=False,
            )
            try:
                original, _ = prefix.advance(floor["height"], floor["block_id"])
                require(
                    state_head(original) == floor
                    and int(sdk.native_supply(original)["job_escrow"])
                    == receipt["total_initial_escrow"],
                    "Previously certified funding floor is absent from present history",
                )
            finally:
                prefix.close()
            publish(anchor, floor)
            return receipt
        frozen = charter(c.chain, mission, raw_sha)
        publish(folder / "charter.json", frozen)
        install_scopes(c, frozen)
        capture_ids = {}
        for label, agreement in frozen["agreements"].items():
            phase = "fund-" + label
            record = c.performed(phase) or c.certify(
                phase, capture.prepare(c.chain, agreement, "commission")
            )
            job = c.chain._state["compute"]["jobs"][capture.job_id(agreement)]
            require(
                job["status"] == "open"
                and job["escrow"] == job["amount"] == agreement["amount"],
                "Prospective entitlement did not enter full escrow",
            )
            capture_ids[label] = {
                "agreement": capture.agreement_id(agreement),
                "entitlement": capture.entitlement_id(agreement),
                "job": capture.job_id(agreement),
                "principal": job["escrow"],
                "transaction": record["transaction"],
                "height": record["height"],
            }
        require(
            c.chain.height == len(capture_ids),
            "Found later activity before prospective funding checkpoint",
        )
        head = state_head(c.chain)
        receipt = {
            "schema": "civilization.prospective-funding.v1",
            "source": mission["source"],
            "mission_sha256": raw_sha,
            "charter_sha256": sha((folder / "charter.json").read_bytes()),
            "head": head,
            "escrows": capture_ids,
            "total_initial_escrow": sum(
                item["principal"] for item in capture_ids.values()
            ),
            "conserved_supply": sdk.native_supply(c.chain),
            "only_commissions": all(r["action"] == "job_commission" for r in c.phases),
            "productive_construction_observed": False,
            "external_revenue": 0,
            "common_administrator": True,
        }
        require(receipt["only_commissions"], "Unexpected action before construction")
        publish(folder / "funding-receipt.json", receipt)
        publish(anchor, head)
        return receipt


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="verb", required=True)
    for name in (
        "prepare",
        "fund",
        "submit",
        "resolve",
        "refund",
        "cancel",
        "stipend",
        "register",
        "quote",
        "order",
        "purchase",
        "operate",
        "supplier",
        "fund-successor",
    ):
        cli = commands.add_parser(name)
        cli.add_argument("--campaign", type=Path, required=True)
        cli.add_argument("--custody", type=Path, required=True)
        cli.add_argument(
            "--max-blocks",
            type=int,
            default=256,
            help="Per-invocation replay budget; increase for longer verified campaigns",
        )
        if name == "fund":
            cli.add_argument("--contract", type=Path, required=True)
            cli.add_argument("--anchor", type=Path, required=True)
        if name in {"register", "quote", "purchase", "operate", "fund-successor"}:
            cli.add_argument("--prepare-only", action="store_true")
        if name in {"submit", "resolve", "refund", "cancel", "stipend"}:
            cli.add_argument("--stage", required=True)
        if name in {"submit", "resolve"}:
            cli.add_argument("--evaluation", type=Path, required=True)
            cli.add_argument("--anchor", type=Path, required=True)
        if name in {"order", "purchase"}:
            cli.add_argument("--authorization", type=Path, required=True)
            cli.add_argument("--enrollment", type=Path, required=True)
            cli.add_argument("--customer-key", required=True)
        if name == "supplier":
            cli.add_argument("--service-receipt", type=Path, required=True)
            cli.add_argument("--technical-report", type=Path, required=True)
        if name == "fund-successor":
            cli.add_argument("--anchor", type=Path, required=True)
            for field in ("retained-source", "flywheel", "retention-receipt"):
                cli.add_argument("--" + field, type=Path, required=True)
            cli.add_argument("--amendment", type=Path)
            cli.add_argument("--additional-cost", type=Path)
    options = parser.parse_args()
    if options.verb == "prepare":
        with campaign_lock(options.campaign, options.custody):
            initialize(options.campaign, options.custody)
        output = {
            "genesis_sha256": sha((options.campaign / "genesis.json").read_bytes())
        }
    elif options.verb == "fund":
        output = fund(
            options.campaign,
            options.custody,
            options.contract,
            options.anchor,
            max_blocks=options.max_blocks,
        )
    else:
        from qualification import (
            civilization_native_settlement as settle,
            civilization_native_commerce as commerce,
        )

        with campaign_lock(options.campaign, options.custody):
            c = Campaign(
                options.campaign, options.custody, max_blocks=options.max_blocks
            )
            if options.verb in {"submit", "resolve"}:
                if options.stage == "FC-S":
                    output = commerce.resolve_successor(
                        c,
                        options.evaluation,
                        options.anchor,
                        submit_only=options.verb == "submit",
                    )
                else:
                    output = settle.adjudicate(
                        c,
                        options.stage,
                        options.evaluation,
                        options.anchor,
                        submit_only=options.verb == "submit",
                    )
            elif options.verb == "refund":
                if options.stage == "FC-S":
                    rated = wallet.read_json(c.folder / "evaluations/FC-S.json")
                    require(
                        c.performed("fc-s-review") and rated["eligible"] is False,
                        "Successor refund requires a documented negative independent review",
                    )
                    terms = wallet.read_json(
                        c.folder / "successor/funding-receipt.json"
                    )
                    output = c.performed("fc-s-refund") or c.certify(
                        "fc-s-refund",
                        native_sdk.proposal(
                            c.chain,
                            terms["disposition"]["sponsor"],
                            "job_refund",
                            {"job": terms["native_job"]},
                        ),
                        evidence_sha256=sha(
                            (c.folder / "evaluations/FC-S.json").read_bytes()
                        ),
                    )
                else:
                    output = settle.refund(c, options.stage)
            elif options.verb == "cancel":
                _, _, agreement = settle.selected(c, options.stage)
                label = options.stage.lower() + "-cancel"
                output = c.performed(label) or c.certify(
                    label, capture.prepare(c.chain, agreement, "cancel")
                )
            elif options.verb == "stipend":
                frozen = wallet.read_json(c.folder / "charter.json")
                if options.stage == "FC-S":
                    order = frozen["mission"]["terms"]["successor"]
                else:
                    _, order, _ = settle.selected(c, options.stage)
                require(
                    c.performed(options.stage.lower() + "-review"),
                    "Stipend requires the documented independent review",
                )
                result = c.folder / "evaluations" / (options.stage + ".json")
                output = settle.transfer(
                    c,
                    options.stage.lower() + "-stipend",
                    order["sponsor"],
                    order["reviewer"],
                    frozen["mission"]["terms"]["stipends"][options.stage],
                    sha(result.read_bytes()),
                )
            elif options.verb == "register":
                output = settle.asset_registration(c, prepare_only=options.prepare_only)
            elif options.verb == "quote":
                output = settle.quote(c, prepare_only=options.prepare_only)
            elif options.verb == "order":
                output = commerce.inspect_customer(
                    c, options.authorization, options.enrollment, options.customer_key
                )
            elif options.verb == "purchase":
                output = commerce.purchase(
                    c,
                    options.authorization,
                    options.enrollment,
                    options.customer_key,
                    prepare_only=options.prepare_only,
                )
            elif options.verb == "operate":
                output = commerce.operate(c, prepare_only=options.prepare_only)
            elif options.verb == "supplier":
                commerce.derive_supplier(
                    c, options.technical_report, options.service_receipt
                )
                output = commerce.admit_supplier(c, options.service_receipt)
            else:
                output = commerce.fund_successor(
                    c,
                    options.anchor,
                    retained_source=options.retained_source,
                    flywheel=options.flywheel,
                    retention_receipt=options.retention_receipt,
                    amendment=options.amendment,
                    additional_cost=options.additional_cost,
                    prepare_only=options.prepare_only,
                )
    print(canonical(output).decode("ascii"))


if __name__ == "__main__":
    main()
