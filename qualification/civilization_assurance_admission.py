"""Compare an original technical result with an opened native job before depositing the reviewer's public decision."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from cryptogenesis import codec, wallet
from qualification import civilization_assurance as roles
from sovereign_compute import frontier_capture as capture, omega_capital


def read(path):
    return wallet.read_json(path)


def hashfile(path):
    return sha256(path.read_bytes()).hexdigest()


def receive(
    *,
    campaign,
    custody,
    anchors,
    receipt_path,
    expected_receipt,
    report_path,
    expected_stage,
    expected_funding,
    successor_funding=None,
    successor_assignment=None,
    expected_assignment=None,
    route="ordinary",
    amendment_sha=None,
    scientific_output=None,
    scientific_envelope=None,
    scientific_sha=None,
):
    actual = receipt_path.read_bytes()
    receipt = read(receipt_path)
    roles.require(
        sha256(actual).hexdigest() == expected_receipt
        and roles.portable(receipt) == actual,
        "reviewer did not receive the complete canonical independently selected technical receipt",
    )
    stage = receipt["stage"]
    actor = receipt["reviewer_address"]
    roles.require(
        stage == expected_stage
        and receipt["funding_checkpoint_sha256"] == expected_funding
        and hashfile(report_path) == receipt["evaluation_sha256"],
        "different stage, funded head or complete evaluation",
    )
    charter = read(campaign / "charter.json")
    mission = charter["mission"]
    original = json.loads((anchors / "evaluation-contract.json").read_bytes())
    roles.require(
        hashfile(anchors / "evaluation-contract.json")
        == receipt["contract_sha256"]
        == mission["evaluation"]["contract_sha256"]
        and original["population_commitment"] == receipt["population_commitment"]
        and original["stage_population_sha256"][stage]
        == receipt["stage_population_sha256"]
        and original["stages"][stage]["role"] == actor,
        "different charter, prospectively frozen stage or addressed reviewer",
    )
    intent = read(campaign / "review-intents" / (stage + ".json"))
    roles.require(
        intent["binding"] == receipt,
        "reviewer inbox differs from independently supplied public receipt",
    )
    if stage == "FC-S":
        roles.require(
            successor_funding
            and successor_assignment
            and expected_assignment
            and hashfile(successor_funding) == expected_funding
            and hashfile(successor_assignment) == expected_assignment
            and expected_funding != hashfile(anchors / "funded.json"),
            "successor review requires separate genuine sale-funded checkpoint and assignment",
        )
        separate = read(successor_assignment)
        opening = read(campaign / "successor/charter.json")
        terms = read(campaign / "successor/commission-terms.json")
        sale = separate["sale"]["transaction"]
        identity = omega_capital.job_id(sale)
        roles.require(
            separate == read(campaign / "successor/funding-receipt.json")
            and separate["head"] == read(successor_funding)
            and separate["opening"] == opening
            and separate["native_job"] == identity
            and separate["disposition"]["basis"]["purchase"] == sale
            and terms["reviewer"] == actor
            and terms["spec"]
            == codec.digest("civilization-native-sale-funded-fc-s-v1", opening)
            and receipt["parent_sha256"]
            == opening["qualified_origin_instrument_sha256"]
            == read(campaign / "evaluations/FC-I.json")["instrument_sha256"]
            and receipt["instrument_sha256"] != receipt["parent_sha256"],
            "different native sale, commissioned successor or retained parent",
        )
        evidence = codec.digest(
            "civilization-native-successor-evidence-v1",
            [
                terms["spec"],
                expected_receipt,
                receipt["delivery_sha256"],
                receipt["parent_sha256"],
            ],
        )
        verdict = codec.digest(
            "civilization-native-successor-verdict-v1",
            [evidence, expected_receipt, receipt["decision"]],
        )
        native = {
            "job": identity,
            "spec": terms["spec"],
            "evidence": evidence,
            "verdict": verdict,
            "approve": receipt["eligible"],
        }
        roles.require(
            intent["native_input"] == native,
            "successor native input differs from original sale-funded evaluation",
        )
    else:
        roles.require(
            expected_funding == hashfile(anchors / "funded.json")
            and not any((successor_funding, successor_assignment, expected_assignment)),
            "ordinary review requires its original prospective funding floor",
        )
        claim = read(campaign / "claims" / (stage + ".json"))
        roles.require(
            claim["technical_receipt_sha256"] == expected_receipt,
            "reviewer inbox conflicts with the original public result",
        )
        (order,) = [o for o in mission["terms"]["entitlements"] if o["stage"] == stage]
        agreement = charter["agreements"][order["label"]]
        evidence = capture.evidence_id(agreement, claim["evidence"], claim["salt"])
        bound = codec.digest(
            "civilization-native-technical-receipt-v1", expected_receipt
        )
        native = {
            "job": capture.job_id(agreement),
            "spec": capture.agreement_id(agreement),
            "evidence": evidence,
            "verdict": capture.verdict_id(agreement, evidence, claim["verdict"]),
            "approve": receipt["eligible"],
        }
        roles.require(
            agreement["reviewer"] == actor
            and claim["evidence"]["measurements"] == bound
            and claim["verdict"]["review"] == bound
            and claim["verdict"]["approve"] is receipt["eligible"]
            and intent["native_input"] == native,
            "native job, submitted evidence, scope-limited verdict or prospective signer was substituted",
        )
    if stage in ("FC-D", "FC-I", "FC-C"):
        report = read(report_path)
        folder = report_path.parent
        cases = report["results"]
        roles.require(
            report["stage"] == stage
            and report["lock"]["funded_checkpoint_sha256"] == expected_funding
            and hashfile(folder / "submitted-solver.py") == receipt["instrument_sha256"]
            and hashfile(folder / "delivery.json") == receipt["delivery_sha256"],
            "the independently published instrument, delivery or funding lock differs",
        )
        if receipt["decision"] == "GO":
            expected = original["stages"][stage]
            roles.require(
                all(isinstance(case.get("physical"), dict) for case in cases),
                "the registered measured cases do not support this positive verdict",
            )
            positive = [
                case for case in cases
                if case["physical"].get("classification") == "verified-complete"
            ]
            negative = [
                case for case in cases
                if case["physical"].get("classification") == "verified-infeasible"
            ]
            roles.require(
                receipt["eligible"]
                and report["all_cases_passed"]
                and len(positive) == expected["positive"]
                and len(negative) == expected["negative"]
                and len(cases) == len(positive) + len(negative)
                and all(
                    v["accepted"]
                    and v["agrees_with_exact_wire"]
                    and v["execution"]["exit_code"] == 0
                    for v in cases
                )
                and any(v.get("adverses") for v in positive)
                and all(all(v.get("adverses", {}).values()) for v in positive)
                and all(
                    v["physical"]["billed_bytes"] == v["minimum_billed_bytes"]
                    for v in positive
                ),
                "the registered measured cases do not support this positive verdict",
            )
    if stage == "FC-X":
        report = read(report_path)
        selected = report["original_selected"]
        negative = report["negative_plan"]
        roles.require(
            report["stage"] == stage
            and report["permitted_global_bytes"]
            == report["receiver_attested_initial_objects"]
            == 0
            and selected["bytes"] > 0
            and report["positive_control_body_bytes"] == selected["bytes"]
            and selected["sha256"] == report["positive_control_response_sha256"]
            and report["minimum_response_plus_framing"] > selected["bytes"]
            and report["positive_only_changed_budget"]
            == report["minimum_response_plus_framing"]
            and report["two_implementations_agree"]
            and negative["status"] == "infeasible"
            and len(negative["unserved"]) == 1
            and receipt["decision"] == "NO-GO"
            and receipt["eligible"] is False,
            "the positive control, unattainable delivery or deliberate nonpayment changed",
        )
    technical_digest = None
    if stage == "FC-S" and separate.get("absent_earlier_escrow_amendment_sha256"):
        from qualification import civilization_assurance_amendment as revised

        roles.require(
            amendment_sha == separate["absent_earlier_escrow_amendment_sha256"]
            and hashfile(campaign / "successor/prospective-dual-review-amendment.json")
            == amendment_sha,
            "prospective successor reviewer authority differs",
        )
        if route == "scientific":
            roles.require(
                scientific_output and not scientific_envelope and not scientific_sha,
                "supply a new public destination for the detached scientific signature",
            )
            revised.approve_technical(
                custody, actor, receipt, native, amendment_sha256=amendment_sha
            )
            signed = roles.sign_technical_decision(
                custody, actor, receipt, native, amendment_sha256=amendment_sha
            )
            wallet.write_json(scientific_output, signed)
            technical_digest = hashfile(scientific_output)
            digest = roles.fingerprint(receipt)
        else:
            roles.require(
                route == "native"
                and scientific_envelope
                and scientific_sha
                and not scientific_output
                and hashfile(scientific_envelope) == scientific_sha,
                "native adjudication requires the separately retained technical signature",
            )
            actor = "reviewer-3"
            technical_digest = revised.receive_scientific(
                custody, actor, receipt, native, read(scientific_envelope)
            )
            roles.require(
                technical_digest == scientific_sha,
                "separate scientific envelope canonical digest differs",
            )
            digest = roles.approve_review(custody, actor, receipt, native)
    else:
        roles.require(
            route == "ordinary"
            and not any(
                (amendment_sha, scientific_sha, scientific_envelope, scientific_output)
            ),
            "additional detached scientific authority requires a prospective amended successor",
        )
        digest = roles.approve_review(custody, actor, receipt, native)
    roles.require(digest == expected_receipt, "different canonical reviewer receipt")
    return {
        "schema": "sovereign.civilization.separate-review-intake.v1",
        "stage": stage,
        "reviewer": actor,
        "native_job": native["job"],
        "funding_sha256": expected_funding,
        "evaluation_sha256": receipt["evaluation_sha256"],
        "evaluation_receipt_sha256": digest,
        "native_review_input_sha256": roles.fingerprint(native),
        "decision": receipt["decision"],
        "eligible": receipt["eligible"],
        "native_signature_issued_by_intake": False,
        "detached_scientific_authorization_sha256": technical_digest,
        "role_route": route,
        "common_administrators": 1,
    }


def main():
    p = ArgumentParser(description=__doc__)
    for k in (
        "campaign",
        "custody",
        "anchors",
        "receipt-path",
        "report-path",
        "output",
    ):
        p.add_argument("--" + k, type=Path, required=True)
    for k in ("expected-stage", "expected-receipt", "expected-funding"):
        p.add_argument("--" + k, required=True)
    p.add_argument("--successor-funding", type=Path)
    p.add_argument("--successor-assignment", type=Path)
    p.add_argument("--expected-assignment")
    p.add_argument(
        "--route", choices=("ordinary", "scientific", "native"), default="ordinary"
    )
    p.add_argument("--amendment-sha")
    p.add_argument("--scientific-sha")
    p.add_argument("--scientific-output", type=Path)
    p.add_argument("--scientific-envelope", type=Path)
    args = vars(p.parse_args())
    out = args.pop("output")
    result = receive(**args)
    wallet.write_json(out, result)
    print(hashfile(out), result["stage"], result["decision"])


if __name__ == "__main__":
    main()
