"""Prospectively funded native proof work across a populated, governed Prague transition."""

from time import process_time_ns

from cryptogenesis import application_storage, evolution_registry as registry, ledger, sdk, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from sovereign_compute import frontier_capture as capture, native_jobs


PROFILE = "sovereign.populated-frontier-continuity.v2"
ARTIFACT = "prospective-frontier.json"
REVIEWED = ("qualification/populated_frontier_capture.py", "qualification/native_history.py",
            "qualification/populated_process_interruption.py", "sovereign_compute/native_sdk.py",
            "sovereign_compute/workflow.py", "cryptogenesis/sdk.py")
CASES = ("single-unit", "two-units")
PHASES = {"single-unit": ("submit", "review", "accept", "settle"), "two-units": ("submit", "review", "refund")}
ROLES = ("sponsor", "worker", "reviewer")
BUDGET = {"evidence_bytes": 256 * 1024, "verification_cpu_ms": 60_000}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pin(kind, value):
    return digest("populated-frontier-" + kind + "-v2", value)


def enroll(genesis):
    genesis["native_compute"][native_jobs.BOUND_FIELD] = native_jobs.BOUND_PROFILE


def charter(anchor, source, population, opening, prior):
    """Freeze both threshold judgments before governance can produce the proof target."""
    owner = f"member-{population - opening:07d}"
    mandate = {"anchor": anchor, "population": population, "owner": owner, "source": source,
               "work": "Deliver a portable membership and balance proof for the newest funded owner at the witnessed "
                       "post-Prague, post-storage checkpoint before any escrow is resolved.",
               "baseline": "Read the exact account directly from the native state independently replayed from genesis.",
               "beneficiary": "A keyless observer checking the enrolled owner's recovered balance.",
               "acceptance": "Authenticate the native proof at that checkpoint, match the full-state balance and "
                             "meet the prospectively selected minimum within the portable proof budget.",
               "prior_capture": prior, "budgets": BUDGET}
    opportunity = capture.opportunity_id("populated-frontier", "portable-balance-proof", pin("origin", mandate))
    revision = capture.revision_id(opportunity, None, pin("mandate", mandate))
    rights = {"schema": capture.RIGHTS, "mode": "public", "asset": None,
              "attribution": pin("attribution", {"source": source, "workers": ["worker-2", "worker-3"]}),
              "licence": pin("licence", "Public reproduction of this valueless proof and its recorded observations."),
              "operations": pin("operations", "Read and verify a public membership and balance proof."),
              "ownership": pin("ownership", "No transfer of the member account or its governing authority."),
              "revenue": pin("revenue", "Only the named fixed native test principal in each signed agreement.")}
    policies, agreements = {}, {}
    for index, name in enumerate(CASES):
        minimum = index + 1
        policy = {"schema": capture.POLICY, "classes": ["A", "B"],
                  "criterion": pin("criterion", [mandate["acceptance"], minimum]),
                  "baseline": pin("baseline", mandate["baseline"]), "method": pin("method", [source, revision]),
                  "trust": pin("trust", "Disposable, distinct signers administered by one qualification operator."),
                  "disputes": pin("disputes", "Existing native reviewer, arbiter, sponsor and expiry rules."),
                  "limits": BUDGET}
        policies[name] = policy
        agreements[name] = {"schema": capture.AGREEMENT, "route": capture.BOUND_ROUTE, "source": source,
                            "chain_id": anchor["chain_id"], "opportunity": opportunity, "revision": revision,
                            "reward_class": "FC-I", "milestone": name, "amount": (17, 5)[index],
                            **{role: f"{role}-{index + 2}" for role in ROLES}, "arbiter": "arbiter",
                            "expires": anchor["height"] + (24, 15)[index], "policy": capture.policy_id(policy),
                            "rights": capture.rights_id(rights), "dependencies": [prior]}
    return {"mandate": mandate, "policies": policies, "rights": rights, "agreements": agreements}


def governance_evidence(terms):
    return pin("governance", {"prior_capture": terms["mandate"]["prior_capture"],
                              "agreements": {k: capture.agreement_id(v) for k, v in terms["agreements"].items()}})


def new_case(chain, source, prior):
    terms = charter(state_head(chain), source, len(chain._state["accounts"]), len(chain.genesis["accounts"]), prior)
    return {"schema": PROFILE, "charter": terms, "stages": {name: {} for name in CASES}}


def commission(study, submit):
    for name, agreement in study["charter"]["agreements"].items():
        study["stages"][name]["commission"] = submit(agreement, "commission")


def probe(chain, terms, proof):
    head = state_head(chain)
    owner = terms["mandate"]["owner"]
    before = process_time_ns()
    value = sdk.verify_balance_proof(proof, chain_id=head["chain_id"], height=head["height"], tip=head["block_id"],
                                     state_root=head["state_root"], account=owner)
    elapsed = process_time_ns() - before
    size = len(canonical(proof))
    direct = chain._state["accounts"][owner]
    require(int(value) == direct["balance"] and size <= BUDGET["evidence_bytes"]
            and elapsed <= BUDGET["verification_cpu_ms"] * 1_000_000, "portable proof differs from baseline or budget")
    observed = {"head": head, "owner": owner, "proof_balance": value, "direct_balance": str(direct["balance"]),
                "direct_nonce": direct["nonce"], "proof_bytes": size, "population": len(chain._state["accounts"]),
                "custody": sdk.native_supply(chain)}
    return observed, elapsed


def disclosure(terms, name, proof, observation, salt):
    a = terms["agreements"][name]
    minimum = CASES.index(name) + 1
    approved = int(observation["proof_balance"]) >= minimum
    evidence = {"schema": capture.EVIDENCE, "agreement": capture.agreement_id(a),
                "artifact": pin("portable-proof", proof), "inputs": pin("inputs", [terms["mandate"], a["milestone"]]),
                "outputs": pin("output", {"met": approved, "observed": observation["proof_balance"], "minimum": minimum}),
                "measurements": pin("observation", observation),
                "costs": pin("proof-cost", {"canonical_bytes": observation["proof_bytes"], "budgets": BUDGET}),
                "adverse": pin("adverse", {"threshold_met": approved, "minimum": minimum}),
                "attribution": pin("worker", a["worker"]), "availability": pin("availability", [ARTIFACT, PROFILE]),
                "retention": None}
    verdict = {"schema": capture.VERDICT, "agreement": capture.agreement_id(a),
               "evidence": capture.evidence_id(a, evidence, salt), "policy": a["policy"], "reviewer": a["reviewer"],
               "review": pin("review", {"verified": observation, "minimum": minimum, "approve": approved}),
               "approve": approved}
    return evidence, verdict


def recover_proof(chain, study):
    terms = study["charter"]
    study["proof"] = sdk.balance_proof(chain, terms["mandate"]["owner"])
    study["observation"], _ = probe(chain, terms, study["proof"])


def resolve(study, submit, refuse_resolution):
    terms = study["charter"]
    study["disclosures"] = {}
    for name in CASES:
        agreement = terms["agreements"][name]
        salt = capture.new_salt()
        evidence, verdict = disclosure(terms, name, study["proof"], study["observation"], salt)
        require(verdict["approve"] == (name == CASES[0]), "controlled recovery thresholds did not diverge")
        study["disclosures"][name] = {"salt": salt, "evidence": evidence, "verdict": verdict}
        for phase in PHASES[name]:
            options = {"evidence": evidence, "salt": salt} if phase in ("submit", "review", "accept") else {}
            if phase in ("review", "accept"):
                options["verdict"] = verdict
            study["stages"][name][phase] = submit(agreement, phase, **options)
        action = "job_settle" if verdict["approve"] else "job_refund"
        refuse_resolution(agreement["sponsor"], action, capture.job_id(agreement))


def seal_certificates(directory, history, source):
    study = wallet.read_json(directory / ARTIFACT)
    packets = {}
    for name in CASES:
        a = study["charter"]["agreements"][name]
        stages = study["stages"][name]
        if name == CASES[0]:
            d = study["disclosures"][name]
            packets[name] = capture.certificate(history, a, d["evidence"], d["salt"], d["verdict"], stages)
        else:
            refs = {"commission": stages["commission"], "resolution": stages["refund"]}
            packets[name] = capture.refund_certificate(history, state_head(history.ledger), source, a, refs)
    study["certificates"] = packets
    wallet.write_json(directory / ARTIFACT, study, replace=True)


def verify_open(chain, study):
    for a in study["charter"]["agreements"].values():
        job = capture._job(chain, a)
        require(job["status"] == "open" and job["escrow"] == a["amount"] and job["evidence"] is None,
                "prospective agreement was not open and fully funded across governance")


def control(operation, reason=None):
    try:
        operation()
    except (ValueError, ledger.LedgerError) as error:
        if reason is not None:
            require(reason in str(error), f"another control failed: {error}")
        return str(error)
    raise ValueError("prospective Frontier Capture negative control unexpectedly passed")


def governance(chain, seal, component, source, terms):
    envelope, = seal["native_block"]["body"]["transactions"]
    body = envelope["body"]
    payload = body["payload"]
    reviewer = registry.authority(component)
    active = registry.active(chain._state, component)
    require(body["kind"] == registry.KIND and body["actor"] == "governance" and payload["component"] == component
            and payload["successor"] == active and active["source"] == source
            and active["evidence"] == governance_evidence(terms)
            and payload["constitution"] == chain.genesis[registry.FIELD]["constitution"],
            "governed transition does not bind the prospectively commissioned work")
    return {"component": component, "head": state_head(chain), "transaction": transaction_id(envelope),
            "motion": payload, "governors": sorted(envelope["approvals"]), "review_domain": reviewer,
            "review_policy": pin("review-policy", chain.genesis[registry.FIELD]["reviewers"][reviewer]),
            "certificate_validators": sorted(seal["native_block"]["certificate"])}


def inspect_certificates(history, study, source):
    terms = study["charter"]
    head = state_head(history.ledger)
    receipts, controls = {}, {}
    for name in CASES:
        a = terms["agreements"][name]
        packet = study["certificates"][name]
        stages, d = study["stages"][name], study["disclosures"][name]
        evidence, verdict = disclosure(terms, name, study["proof"], study["observation"], d["salt"])
        require(d == {"salt": d["salt"], "evidence": evidence, "verdict": verdict} and packet["agreement"] == a,
                "disclosed evidence or threshold verdict differs from the measured recovery")
        if name == CASES[0]:
            require(packet["transactions"] == stages and packet["evidence"] == evidence
                    and packet["verdict"] == verdict and packet["salt"] == d["salt"], "paid packet differs from the trial")
        else:
            require(packet["transactions"] == {"commission": stages["commission"], "resolution": stages["refund"]}
                    and not verdict["approve"], "adverse refund differs from the trial")
            common = {"job": capture.job_id(a), "spec": capture.agreement_id(a), "evidence": verdict["evidence"]}
            capture._transaction(history, stages["submit"], "submit", {a["worker"]}, common)
            capture._transaction(history, stages["review"], "review", {a["reviewer"]},
                                 {**common, "verdict": capture.verdict_id(a, verdict["evidence"], verdict), "approve": False})
        receipt = capture.verify(history, head, source, packet, policy=terms["policies"][name], rights=terms["rights"])
        success = name == CASES[0]
        accounting = receipt["accounting"]
        require(accounting["paid"] == (a["amount"] if success else 0)
                and accounting["refunded"] == (0 if success else a["amount"])
                and (receipt["beneficiary"] == a["worker"] if success else
                     receipt["refund_recipient"] == a["sponsor"] and receipt["reason"] == "expired"),
                "certified award beneficiary or refund recipient differs")
        phase = "settle" if success else "refund"
        controls[name + "_duplicate"] = control(lambda: capture.prepare(history.ledger, a, phase), "already resolved")
        receipts[name] = receipt
    first = CASES[0]
    controls["wrong_policy"] = control(lambda: capture.verify(history, head, source, study["certificates"][first],
                                        policy=terms["policies"][CASES[1]]), "disclosed policy")
    bad_refs = {**study["stages"][first], "settle": study["stages"][CASES[1]]["refund"]}
    controls["substituted_payment"] = control(lambda: capture.verify(history, head, source,
        {**study["certificates"][first], "transactions": bad_refs}), "signed native settle")
    return receipts, controls


class Audit:
    """Reproduce the disclosures and track the funded participants from certified state."""

    def __init__(self, study, source, start, prior):
        require(set(study) == {"schema", "charter", "stages", "proof", "observation", "disclosures", "certificates"}
                and study["schema"] == PROFILE, "unsupported prospective archive schema")
        for group in ("stages", "disclosures", "certificates"):
            require(set(study[group]) == set(CASES), "prospective archive omits or adds a funded case")
        for name in CASES:
            require(set(study["stages"][name]) == {"commission", *PHASES[name]},
                    "prospective archive omits or adds a funded phase")
        self.study, self.source, self.start, self.prior = study, source, start, prior
        self.custody, self.governance, self.charges = {}, {}, {}
        self.accounts, self.supply = {}, {}
        self.proof_cpu_ns = None

    def observe(self, chain, seal):
        offset = chain.height - self.start
        if offset < -2:
            return
        terms = self.study["charter"]
        if offset == -2:
            expected = charter(state_head(chain), self.source, len(chain._state["accounts"]),
                               len(chain.genesis["accounts"]), self.prior)
            require(terms == expected and chain.compute_config().get(native_jobs.BOUND_FIELD) == native_jobs.BOUND_PROFILE,
                    "charter differs from the source-bound prospective terms at the enrolled funding checkpoint")
        names = list(chain.genesis["accounts"])
        current = {key: (chain._state["accounts"][key]["balance"], chain._state["accounts"][key]["nonce"]) for key in names}
        supply = sdk.native_supply(chain)
        label = {-2: "funding_anchor", 0: "before", 1: "prague", 2: "storage_recovery", 3: "vault_withdrawal",
                 4: "duplicate_withdrawal", 5: "generic_payment", 6: "generic_refund", 7: "licensed_operation",
                 14: "terminal"}.get(offset)
        if label is not None:
            self.custody[label] = supply
        if 0 <= offset <= 2:
            verify_open(chain, self.study)
        if offset in (1, 2):
            component = "evm" if offset == 1 else application_storage.COMPONENT
            self.governance[component] = governance(chain, seal, component, self.source, terms)
        if offset == 2:
            observed, self.proof_cpu_ns = probe(chain, terms, self.study["proof"])
            require(observed == self.study["observation"] and observed["proof_balance"] == "1" and observed["direct_nonce"] == 1,
                    "checkpoint membership proof or baseline differs from the disclosed recovery outcome")
            bad = {**self.study["proof"], "height": self.start}
            self.wrong_checkpoint = control(lambda: probe(chain, terms, bad), "checkpoint")
        schedule = ((-1, CASES[0], "commission"), (0, CASES[1], "commission"),
                    *((8 + i, CASES[0], phase) for i, phase in enumerate(PHASES[CASES[0]])),
                    *((12 + i, CASES[1], phase) for i, phase in enumerate(PHASES[CASES[1]])))
        for height, case, phase in schedule:
            if height != offset:
                continue
            a = terms["agreements"][case]
            item, = seal["native_block"]["body"]["transactions"]
            body, tx = item["body"], transaction_id(item)
            actor = a[{"submit": "worker", "review": "reviewer"}.get(phase, "sponsor")]
            row = chain._state["compute"]["receipts"][tx]
            require(self.study["stages"][case][phase] == {"height": chain.height, "transaction": tx}
                    and body["kind"] == "compute" and body["actor"] == actor and row["status"] == "committed"
                    and body["payload"]["action"] == "job_" + phase and body["payload"]["input"]["job"] == capture.job_id(a)
                    and body["payload"]["fee"] == row["fee"], "prospective signed native action or fee differs")
            fee = row["fee"]
            credits = {actor: -fee, "collector": fee}
            escrow = 0
            if phase in ("commission", "settle", "refund"):
                recipient = a["worker"] if phase == "settle" else a["sponsor"]
                escrow = a["amount"] if phase == "commission" else -a["amount"]
                credits[recipient] = credits.get(recipient, 0) - escrow
            for who, (balance, nonce) in self.accounts.items():
                require(current[who] == (balance + credits.get(who, 0), nonce + int(who == actor)),
                        "prospective actor nonce, collector fee or native principal does not reconcile")
            delta = {"accounts": -escrow, "job_escrow": escrow}
            require(set(self.supply) == set(supply) and all(int(supply[k]) == int(v) + delta.get(k, 0)
                    for k, v in self.supply.items()), "a native custody bucket diverged from the signed amount")
            if case == CASES[1] and phase == "review":
                job = chain._state["compute"]["jobs"][capture.job_id(a)]
                require(job["status"] == "rejected" and job["escrow"] == a["amount"] and chain.height == a["expires"],
                        "adverse review did not retain the principal through the signed deadline")
            self.charges[case + "." + phase] = {"payer": actor, "fee": fee, "head": state_head(chain)}
            self.custody[case + "." + phase] = supply
        self.accounts, self.supply = current, supply

    def finish(self, history):
        require(self.study["schema"] == PROFILE and self.proof_cpu_ns is not None
                and self.custody["storage_recovery"] == self.custody["before"] == self.custody["prague"]
                and self.custody["terminal"]["job_escrow"] == self.custody["terminal"]["evm_contracts"] == "0",
                "prospective transition custody or disclosures are incomplete")
        receipts, controls = inspect_certificates(history, self.study, self.source)
        controls["substituted_proof_checkpoint"] = self.wrong_checkpoint
        return {"prospective_frontier": {"schema": PROFILE, "source": self.source, "certificates": receipts,
                "governance": self.governance, "custody": self.custody, "native_charges": self.charges, "controls": controls,
                "proof_observation": self.study["observation"], "verification_proof_cpu_ns": self.proof_cpu_ns}}
