"""Replay certified economic actions and their independently authorized role journals, without keys."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from cryptogenesis import codec, ledger, monetary_constitution, sdk, wallet
from cryptogenesis.submission import transaction_id
from qualification import civilization_assurance as roles
from qualification.checkpoint_sync import HEAD_FIELDS, state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_network import StandardCrypto
from sovereign_compute import frontier_capture as capture, omega_capital, omega_commerce


def check(value, detail):
    if not value:
        raise ValueError(detail)


def read(path):
    return wallet.read_json(path)


def file_sha(path):
    return sha256(path.read_bytes()).hexdigest()


def validate_admission(anchors, external):
    file = anchors / "admission.json"
    check(
        file_sha(file) == external,
        "admission differs from the separately retained digest",
    )
    # Human-formatted anchors permit JSON whitespace; each complete file is externally committed.
    admission = json.loads(file.read_bytes())
    expected = {
        "genesis.json",
        "funded.json",
        "evaluation-contract.json",
        "funding-receipt.json",
        "role-scope-digests.json",
        "prospective-mission.json",
    }
    check(
        set(admission["files"]) == expected
        and all(
            file_sha(anchors / name) == digest
            for name, digest in admission["files"].items()
        ),
        "independent economic authority anchor changed",
    )
    check(
        admission["common_administrators"] == 1 and admission["revenue"] == 0,
        "different administrative scope",
    )
    return admission


def role_signature(backend, policy, signatures, message):
    check(
        policy["version"] == 1
        and policy["threshold"] == 2
        and set(policy["keys"]) == set(signatures) == roles.SUITES,
        "role requires both enrolled PQ signing families",
    )
    check(
        all(
            backend.verify(name, policy["keys"][name], signatures[name], message)
            for name in roles.SUITES
        ),
        "signature does not authenticate under the separately enrolled role",
    )


def clock_record(previous, advanced, packet, assignment):
    """Verify the distinct native monetary-clock authority on an already replayed block."""
    body = packet["body"]
    actor = body["actor"]
    utc = body["payload"]["utc"]
    proof = packet["proof"]
    profile = monetary_constitution.FIELD
    seats = set(previous.genesis[profile]["time_attestors"])
    signers = {actor, *proof}
    check(
        body["kind"] == monetary_constitution.CLOCK
        and actor not in proof
        and signers <= seats
        and len(signers) >= 2 * len(seats) // 3 + 1
        and body["payload"]["parent"] == previous.tip
        and previous.state[profile]["utc"] < utc == advanced.state[profile]["utc"]
        and assignment["evidence_sha256"] is None,
        "clock record differs from the certified native monetary authority",
    )
    prior_accounts = previous.state["accounts"]
    next_accounts = advanced.state["accounts"]
    check(
        prior_accounts.keys() == next_accounts.keys()
        and all(
            account["balance"] == next_accounts[name]["balance"]
            for name, account in prior_accounts.items()
        )
        and sdk.native_supply(previous) == sdk.native_supply(advanced),
        "clock record changed economic custody",
    )
    role_signature(
        previous.crypto, prior_accounts[actor]["policy"], packet["signatures"],
        ledger.tx_message(body),
    )
    for name, signatures in proof.items():
        role_signature(
            previous.crypto, prior_accounts[name]["policy"], signatures,
            monetary_constitution.time_message(body, name),
        )
    return {
        "actor": actor,
        "action": monetary_constitution.CLOCK,
        "body_sha256": roles.fingerprint(body),
        "nonce": body["nonce"],
        "clock_attestors": sorted(signers),
        "observed_utc": utc,
    }


def role_record(
    directory,
    scopes,
    decisions,
    deposited,
    prev,
    packet,
    joins,
    amended,
    scientific,
    stage_jobs,
):
    body = packet["body"]
    actor = body["actor"]
    nonce = body["nonce"]
    key = (actor, nonce)
    check(key not in joins, "role nonce appears twice in the certified experiment")
    joins.add(key)
    record = read(directory / "receipts" / actor / f"{nonce:08d}.json")
    note = record["statement"]
    action = body["payload"].get("action", body["kind"])
    scope = scopes[actor]
    check(
        (
            note["schema"],
            note["actor"],
            note["nonce"],
            note["action"],
            note["chain_id"],
            note["administrators"],
            note["body_sha256"],
        )
        == (
            roles.RECEIPT,
            actor,
            nonce,
            action,
            prev.chain_id,
            1,
            roles.fingerprint(body),
        )
        and note["scope_sha256"] == roles.fingerprint(scope)
        and record["native_signatures"] == packet["signatures"],
        "signed role transcript differs from native history",
    )
    policy = prev.state["accounts"][actor]["policy"]
    role_signature(prev.crypto, policy, packet["signatures"], ledger.tx_message(body))
    role_signature(
        prev.crypto,
        policy,
        record["receipt_signatures"],
        roles.DOMAIN + codec.canonical(note),
    )
    process = note["process"]
    ns = process["namespaces"]
    check(
        set(ns) == {"user", "pid", "mnt", "net"}
        and all(ns[name].startswith(name + ":[") for name in ns)
        and process["network_interfaces"] == ["lo"]
        and int(process["effective_capabilities"], 16) == 0,
        "signed role observation lacks the enrolled isolation profile",
    )
    if action == "job_review":
        data = body["payload"]["input"]
        opening = deposited[actor][roles.fingerprint(data)]
        entry = opening["binding"]
        stage = entry["stage"]
        academic = actor
        if stage == "FC-S" and amended is not None:
            from .civilization_assurance_amendment import verify as verify_science

            academic = amended["document"]["technical_reviewer"]
            check(
                actor == amended["document"]["native_reviewer"]
                and scientific.get(actor) == scientific.get(academic)
                and actor in scientific,
                "economic authority requires the distinct, enrolled scientific signature",
            )
            verify_science(amended, entry, data, scientific[actor])
        check(
            data.get("job") == stage_jobs.get(stage),
            "review belongs to a different prospectively commissioned native Job",
        )
        check(
            opening["native_input"] == data
            and roles.fingerprint(entry) == note["evaluation_receipt_sha256"]
            and stage in decisions
            and decisions[stage] == entry
            and entry["reviewer_address"] == academic
            and entry["contract_sha256"] == scope["contract_sha256"]
            and entry["population_commitment"] == scope["population_commitment"]
            and data["approve"] is entry["eligible"]
            and (not entry["eligible"] or entry["decision"] == "GO"),
            "scope-limited reviewer decision differs from evaluation or certified escrow",
        )
    else:
        check(
            note["evaluation_receipt_sha256"] is None,
            "unexpected economic reviewer approval on another action",
        )
    if action == "transfer":
        terms = body["payload"]
        check(
            note["transfer"] == terms
            and {"to": terms["to"], "amount": terms["amount"]} in scope["transfers"],
            "native transfer differs from the enrolled invoice or stipend",
        )
    else:
        check(note["transfer"] is None, "unexpected native transfer authorization")
    return {
        "actor": actor,
        "action": action,
        "body_sha256": note["body_sha256"],
        "evaluation_receipt_sha256": note["evaluation_receipt_sha256"],
        "nonce": nonce,
        "namespaces": ns,
        "boot_id": process["boot_id"],
    }


def verify(
    campaign,
    anchors,
    admission_sha,
    role_folder,
    *,
    max_blocks,
    terminal=None,
    terminal_sha=None,
    successor_head=None,
    successor_head_sha=None,
    successor_receipt=None,
    successor_receipt_sha=None,
    amendment_sha=None,
):
    admission = validate_admission(anchors, admission_sha)
    actual = admission["files"]
    for name in (
        "genesis.json",
        "funding-receipt.json",
        "role-scope-digests.json",
        "prospective-mission.json",
    ):
        check(
            file_sha(campaign / name) == actual[name],
            "original campaign input differs from the retained public copy",
        )
    funded = read(anchors / "funded.json")
    selected = funded
    if terminal is not None:
        check(
            terminal_sha and file_sha(terminal) == terminal_sha,
            "terminal checkpoint differs from the independent receiver",
        )
        selected = read(terminal)
    check(
        set(funded) == set(selected) == HEAD_FIELDS
        and type(funded["height"]) is int
        and type(selected["height"]) is int
        and type(max_blocks) is int
        and 0 < funded["height"] <= selected["height"] <= max_blocks
        and selected["chain_id"] == funded["chain_id"],
        "stale, foreign or unsupported independently supplied checkpoint",
    )
    files = sorted((campaign / "seals").iterdir())
    check(
        len(files) == selected["height"]
        and all(
            p.name == f"{i:08d}.json" and not p.is_symlink() and p.is_file()
            for i, p in enumerate(files, start=1)
        ),
        "native prefix has missing, swapped or trailing certificates",
    )
    extra = (
        successor_head,
        successor_head_sha,
        successor_receipt,
        successor_receipt_sha,
    )
    check(
        not any(extra) or all(extra),
        "supply both independently retained successor funding objects and digests",
    )
    successor, assignment = None, None
    if successor_head:
        check(
            file_sha(successor_head) == successor_head_sha
            and file_sha(successor_receipt) == successor_receipt_sha,
            "successor funding checkpoint or sale assignment differs from its separately held digest",
        )
        successor, assignment = read(successor_head), read(successor_receipt)
        check(
            set(successor) == HEAD_FIELDS
            and type(successor["height"]) is int
            and funded["height"] < successor["height"] <= selected["height"]
            and successor["chain_id"] == funded["chain_id"]
            and assignment["head"] == successor
            and successor_head_sha != actual["funded.json"],
            "successor requires its distinct, later sale-funded native checkpoint",
        )
    genesis = read(campaign / "genesis.json")
    frozen = read(campaign / "charter.json")
    mission = read(campaign / "prospective-mission.json")
    receipt = read(campaign / "funding-receipt.json")
    expected_scopes = read(anchors / "role-scope-digests.json")
    check(
        "financial_authority" not in genesis
        and genesis["native_asset"] == {"symbol": "TEST", "decimals": 0}
        and receipt["charter_sha256"] == file_sha(campaign / "charter.json")
        and receipt["mission_sha256"] == actual["prospective-mission.json"]
        and receipt["head"] == funded
        and frozen["mission"] == mission
        and mission["evaluation"]["contract_sha256"]
        == actual["evaluation-contract.json"],
        "native terms differ from the valueless prospectively funded mission",
    )
    scopes = read(role_folder / "scopes.json")
    deposited = read(role_folder / "decisions.json")
    check(
        {a: roles.fingerprint(s) for a, s in scopes.items()} == expected_scopes,
        "role scope differs from independently frozen funding",
    )
    stage_jobs = {
        o["stage"]: capture.job_id(frozen["agreements"][o["label"]])
        for o in mission["terms"]["entitlements"]
    }
    study_contract = json.loads((anchors / "evaluation-contract.json").read_bytes())
    amended = None
    scientific = {}
    if assignment is not None:
        stage_jobs["FC-S"] = assignment["native_job"]
        selected_amendment = assignment.get("absent_earlier_escrow_amendment_sha256")
        check(
            selected_amendment == amendment_sha,
            "sale-assignment amendment differs from the independently retained prospective decision",
        )
        if selected_amendment:
            document = read(
                campaign / "successor/prospective-dual-review-amendment.json"
            )
            originals = read(campaign / "successor/original-role-terms.json")
            revised = read(campaign / "successor/revised-role-terms.json")
            refusal = read(
                campaign / "adverse/original-reserved-successor-refusal.json"
            )
            enrolled = read(role_folder / "successor-amendments.json")
            scientific = read(role_folder / "scientific-decisions.json")
            amended = enrolled["reviewer-3"]
            check(
                set(enrolled)
                == {"worker-0", "worker-1", "reviewer-1", "reviewer-3", "arbiter"}
                and all(v == amended for v in enrolled.values())
                and amended["document"] == document
                and amended["amendment_sha256"]
                == roles.fingerprint(document)
                == amendment_sha
                and amended["original_terms"] == originals
                and amended["terms"]
                == revised
                == {**originals, "reviewer": "reviewer-3"}
                and originals["reviewer"] == "reviewer-1"
                and document["original_refusal_sha256"]
                == file_sha(
                    campaign / "adverse/original-reserved-successor-refusal.json"
                )
                and refusal["native_head_unchanged"]
                and refusal["native_successor_escrow"] == 0
                and not refusal["signed_and_certified"]
                and amended["technical_policy"]
                == genesis["accounts"]["reviewer-1"]["policy"]
                and amended["native_policy"]
                == genesis["accounts"]["reviewer-3"]["policy"],
                "amendment did not preserve its failed original, committee policies or immutable job terms",
            )
    else:
        check(
            amendment_sha is None,
            "a prospective amendment cannot establish a sale-funded history on its own",
        )
    technical = {p.stem: read(p) for p in (campaign / "evaluations").glob("*.json")}
    for stage, item in technical.items():
        designated_funding = (
            successor_head_sha if stage == "FC-S" else actual["funded.json"]
        )
        check(
            designated_funding is not None
            and item["stage"] == stage
            and item["reviewer_address"] == study_contract["stages"][stage]["role"]
            and type(item["eligible"]) is bool
            and item["eligible"] == (item["decision"] == "GO")
            and item["funding_checkpoint_sha256"] == designated_funding
            and item["contract_sha256"] == actual["evaluation-contract.json"]
            and item["population_commitment"]
            == mission["evaluation"]["population_commitment"]
            and item["stage_population_sha256"]
            == mission["evaluation"]["populations"][stage]
            and roles.fingerprint(item)
            == file_sha(campaign / "evaluations" / (stage + ".json")),
            "evaluation differs from separately held funding, population or canonical bytes",
        )
    history = NativeHistory(
        genesis,
        funded["chain_id"],
        seal_reader(campaign / "seals"),
        retain_blocks=False,
    )
    try:
        start = history.ledger
        supply = sdk.native_supply(start)["total"]
        observed = []
        joins = set()
        commissions = {}
        funding_reached = False
        actual_fees = 0
        jobs_at_funding = {}
        purchases = {}
        realized = None
        for height in range(1, selected["height"] + 1):
            previous = history.ledger
            seal = history.read_seal(height)
            block = seal["native_block"]
            native_body = block["body"]
            expected_tip = (
                funded["block_id"]
                if height == funded["height"]
                else (
                    selected["block_id"]
                    if height == selected["height"]
                    else ledger.block_id(native_body)
                )
            )
            advanced, _ = history.advance(
                height,
                expected_tip,
                checkpoint=funded if height >= funded["height"] else None,
            )
            check(
                sdk.native_supply(advanced)["total"] == supply
                and len(native_body["transactions"]) == 1,
                "certified custody or sole authorized action differs",
            )
            (packet,) = native_body["transactions"]
            tx = transaction_id(packet)
            row = read(campaign / "actions" / f"{height:08d}.json")
            check(
                row["packet"] == packet,
                "retained native intent differs from final certified action",
            )
            if packet["body"]["kind"] == monetary_constitution.CLOCK:
                item = clock_record(previous, advanced, packet, row)
            else:
                item = role_record(
                    role_folder,
                    scopes,
                    technical,
                    deposited,
                    previous,
                    packet,
                    joins,
                    amended,
                    scientific,
                    stage_jobs,
                )
                actual_fees += packet["body"]["payload"]["fee"]
            item.update(height=height, transaction=tx, phase=row["phase"])
            observed.append(item)
            action = item["action"]
            data = packet["body"]["payload"]
            actor = item["actor"]
            native_receipt = advanced.state["compute"]["receipts"].get(tx)
            if packet["body"]["kind"] == "compute":
                check(
                    native_receipt is not None
                    and native_receipt["status"] == "committed",
                    "economic action did not produce a committed receipt",
                )
            if action == omega_commerce.BUY:
                proven = omega_commerce.purchase_receipt(advanced, packet)["settlement"]
                check(
                    proven["transaction"] == tx and "paid_test_units" in proven,
                    "native customer purchase lacks qualified TEST settlement",
                )
                purchases[tx] = {"height": height, "actor": actor, "settlement": proven}
            if action == omega_capital.ACTION or (
                successor is not None and height == successor["height"]
            ):
                check(
                    assignment is not None
                    and successor is not None
                    and height == successor["height"]
                    and action == omega_capital.ACTION
                    and state_head(advanced) == successor
                    and realized is None,
                    "sale-derived native assignment requires its separately retained checkpoint",
                )
                purchase = data["input"]["purchase"]
                job = omega_capital.job_id(purchase)
                economic = omega_capital.inspect(advanced, purchase)
                check(
                    purchase in purchases
                    and purchases[purchase]["height"] < height
                    and actor == economic["sponsor"]
                    and assignment["sale"]["transaction"] == purchase
                    and assignment["sale"]["height"] == purchases[purchase]["height"]
                    and assignment["sale"]["signer"] == purchases[purchase]["actor"]
                    and assignment["ref"]["transaction"] == tx
                    and assignment["ref"]["height"] == height
                    and job == assignment["native_job"] == economic["job"]
                    and assignment["disposition"] == economic
                    and economic["basis"]["purchase"] == purchase
                    and int(economic["escrow_units"]) == assignment["funded_principal"]
                    and data["input"]["successor"]["amount"]
                    == assignment["funded_principal"]
                    and actor == mission["terms"]["commerce"]["owner"]
                    and purchases[purchase]["actor"]
                    == mission["terms"]["commerce"]["customer"]
                    and data["input"]["successor"]["worker"]
                    == mission["terms"]["successor"]["worker"]
                    and data["input"]["successor"]["reviewer"]
                    == (
                        amended["terms"]["reviewer"]
                        if amended
                        else mission["terms"]["successor"]["reviewer"]
                    ),
                    "certified sale, seller, deterministic successor Job, principal or proceeds disposition differs",
                )
                if amended:
                    basis = read(campaign / "successor/revised-capital-basis.json")
                    check(
                        basis["amendment_sha256"] == amendment_sha
                        and data["input"]["cost_evidence"]
                        == file_sha(campaign / "successor/revised-capital-basis.json")
                        == assignment["active_capital_basis_sha256"]
                        and basis["original_capital_basis_sha256"]
                        == file_sha(campaign / "successor/capital-basis.json")
                        and basis["technical_and_native_role_terms_sha256"]
                        == roles.fingerprint(amended["terms"]),
                        "seller-signed native cost evidence does not bind the true prospective amendment and accounting",
                    )
                realized = {
                    "sale": purchase,
                    "seller": actor,
                    "customer": purchases[purchase]["actor"],
                    "assignment": tx,
                    "native_job": job,
                    "principal_units": assignment["funded_principal"],
                    "height": height,
                }
            if action == "job_review" and data["input"].get("job") == (
                realized or {}
            ).get("native_job"):
                check(
                    "FC-S" in technical
                    and technical["FC-S"]["funding_checkpoint_sha256"]
                    == successor_head_sha,
                    "successor review lacks the separately funded actual sale assignment",
                )
            if height <= funded["height"]:
                check(
                    action == "job_commission",
                    "non-funding activity in the prospective commissioning prefix",
                )
                agreement = next(
                    (
                        a
                        for a in frozen["agreements"].values()
                        if capture.job_id(a) == data["input"]["job"]
                    ),
                    None,
                )
                check(
                    agreement
                    and actor == agreement["sponsor"]
                    and data["input"] == capture._commission(agreement),
                    "funded native escrow differs from the original sponsor-bound agreement",
                )
                commissions[data["input"]["job"]] = data["input"]["amount"]
            if height == funded["height"]:
                check(
                    state_head(advanced) == funded
                    and receipt["total_initial_escrow"] == sum(commissions.values())
                    and {r["job"]: r["principal"] for r in receipt["escrows"].values()}
                    == commissions,
                    "original funded state root, principal or work allocation differs",
                )
                jobs_at_funding = {
                    k: v["escrow"] for k, v in advanced.state["compute"]["jobs"].items()
                }
                check(
                    jobs_at_funding == commissions,
                    "certified native escrow custody differs from sponsor terms",
                )
                funding_reached = True
        check(
            bool(successor) == bool(realized),
            "independent successor assignment was not found in certified history",
        )
        check(
            funding_reached and state_head(history.ledger) == selected,
            "cold history did not reach both external commitments",
        )
        files = {
            str(p.relative_to(role_folder / "receipts"))
            for p in (role_folder / "receipts").glob("*/*.json")
        }
        check(
            files == {f"{actor}/{nonce:08d}.json" for actor, nonce in joins},
            "signed role annex contains missing or extra economic actions",
        )
        result = {
            "schema": "sovereign.civilization.keyless-history-readback.v1",
            "selected": "terminal" if terminal else "funded",
            "admission_sha256": admission_sha,
            "genesis_sha256": actual["genesis.json"],
            "funded_checkpoint_sha256": actual["funded.json"],
            "replay_budget_blocks": max_blocks,
            "terminal_checkpoint_sha256": terminal_sha,
            "successor_funding_checkpoint_sha256": successor_head_sha,
            "successor_funding_receipt_sha256": successor_receipt_sha,
            "certified_successor_sale_assignment": realized,
            "prospective_role_amendment_sha256": amendment_sha,
            "separate_scientific_pq_signatures": 2 if scientific else 0,
            "funded": funded,
            "selected_head": selected,
            "escrows_at_funding": jobs_at_funding,
            "externally_enrolled_roles": sorted(scopes),
            "native_certified_blocks": len(observed),
            "native_committee": start.validator_count,
            "native_quorum": start.quorum,
            "conserved_test_supply": supply,
            "native_fees": actual_fees,
            "economic_signatures": len(joins) * 2,
            "domain_bound_role_signatures": len(joins) * 2,
            "actions": observed,
            "administrators": 1,
            "external_institutional_approvals": 0,
            "external_commercial_revenue": 0,
        }
        clock_actions = [item for item in observed if "clock_attestors" in item]
        if clock_actions:
            result["monetary_clock_attestations"] = len(clock_actions)
            result["monetary_clock_signatures"] = sum(
                len(item["clock_attestors"]) * 2 for item in clock_actions
            )
        return result
    finally:
        history.close()


def worker():
    request = codec.loads(sys.stdin.buffer.read(codec.MAX_BYTES + 1))
    terminal = request["terminal_sha256"]
    result = verify(
        Path("/campaign"),
        Path("/anchors"),
        request["admission_sha256"],
        Path("/roles"),
        max_blocks=request["max_blocks"],
        terminal=Path("/terminal.json") if terminal else None,
        terminal_sha=terminal,
        successor_head=Path("/successor-funded.json")
        if request["successor_head_sha"]
        else None,
        successor_head_sha=request["successor_head_sha"],
        successor_receipt=Path("/successor-sale-receipt.json")
        if request["successor_receipt_sha"]
        else None,
        successor_receipt_sha=request["successor_receipt_sha"],
        amendment_sha=request["amendment_sha"],
    )
    process = roles.isolation()
    process["mounts"] = [
        "read-only public campaign",
        "read-only public role receipts",
        "separate read-only authority checkpoints",
    ]
    result["receiver_process"] = process
    if request.get("controls"):
        from qualification.civilization_assurance_controls import exercise

        result["controls"] = exercise(Path("/campaign"), Path("/roles"), result)
    sys.stdout.buffer.write(roles.portable(result))


def main():
    p = ArgumentParser(description=__doc__)
    for name in ("campaign", "anchors", "public-roles"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument(
        "--runtime-site",
        type=Path,
        help="Installed site holding the public pinned wasmtime 51.0.0 runtime",
    )
    p.add_argument(
        "--max-blocks",
        type=int,
        required=True,
        help="Explicit maximum certified heights for this invocation",
    )
    for k in ("successor-head", "successor-receipt"):
        p.add_argument("--" + k, type=Path)
        p.add_argument("--" + k + "-sha")
    p.add_argument("--admission-sha", required=True)
    p.add_argument("--terminal", type=Path)
    p.add_argument("--terminal-sha")
    p.add_argument(
        "--amendment-sha",
        help="Separately held prospective native-reviewer amendment digest, when invoked",
    )
    p.add_argument(
        "--timeout-seconds",
        type=float,
        help="Optional local runtime budget for this invocation",
    )
    p.add_argument("--output", type=Path, required=True)
    p.add_argument(
        "--controls",
        action="store_true",
        help="Also run defensive custody and cold restart controls on the signed public history",
    )
    a = p.parse_args()
    check(
        bool(a.terminal) == bool(a.terminal_sha),
        "supply both external terminal arguments",
    )
    mounts = [
        ("--ro-bind", a.campaign.resolve(strict=True), "/campaign"),
        ("--ro-bind", a.anchors.resolve(strict=True), "/anchors"),
        ("--ro-bind", a.public_roles.resolve(strict=True), "/roles"),
    ]
    if a.runtime_site is None:
        import importlib.util

        install = importlib.util.find_spec("wasmtime")
        check(
            install is not None and install.origin,
            "install the exact project compute dependency or select --runtime-site",
        )
        a.runtime_site = Path(install.origin).parents[1]
    for component in ("wasmtime", "wasmtime-51.0.0.dist-info"):
        mounts.append(
            (
                "--ro-bind",
                (a.runtime_site / component).resolve(strict=True),
                "/app/" + component,
            )
        )
    values = (
        a.successor_head,
        a.successor_head_sha,
        a.successor_receipt,
        a.successor_receipt_sha,
    )
    check(
        not any(values) or all(values),
        "supply both independent successor anchors and SHA-256 digests",
    )
    if a.successor_head:
        mounts.extend(
            [
                (
                    "--ro-bind",
                    a.successor_head.resolve(strict=True),
                    "/successor-funded.json",
                ),
                (
                    "--ro-bind",
                    a.successor_receipt.resolve(strict=True),
                    "/successor-sale-receipt.json",
                ),
            ]
        )
    if a.terminal:
        mounts.append(("--ro-bind", a.terminal.resolve(strict=True), "/terminal.json"))
    cmd = roles.isolated_command("civilization_assurance_reader", "worker", mounts)
    wire = codec.canonical(
        {
            "admission_sha256": a.admission_sha,
            "terminal_sha256": a.terminal_sha,
            "controls": a.controls,
            "max_blocks": a.max_blocks,
            "successor_head_sha": a.successor_head_sha,
            "successor_receipt_sha": a.successor_receipt_sha,
            "amendment_sha": a.amendment_sha,
        }
    )
    raw = subprocess.check_output(cmd, input=wire, timeout=a.timeout_seconds)
    parsed = json.loads(raw)
    check(roles.portable(parsed) == raw, "invalid keyless receiver output framing")
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open("xb") as out:
        out.write(raw)
    print(file_sha(a.output), parsed["native_certified_blocks"], "certified blocks")


if __name__ == "__main__":
    main()
