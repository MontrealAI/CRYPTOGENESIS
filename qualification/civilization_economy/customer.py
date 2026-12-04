"""Enroll a private exercise buyer, compare procurement bids, sign or refuse one actual delivery."""

import argparse
import base64
import hashlib
import json
import re
import stat
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIELDS = (
    "contract_sha256",
    "population_commitment",
    "funding_checkpoint_sha256",
    "instrument_sha256",
    "delivery_sha256",
)
TOKEN = re.compile(r"[0-9a-f]{64}\Z")


def require(condition, why):
    if not condition:
        raise ValueError(why)


def encode(value):
    return (
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    ).encode("ascii")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "duplicate JSON field")
        return result

    return json.loads(Path(path).read_bytes(), object_pairs_hook=unique)


def openssl(args, data=None):
    return subprocess.run(
        ["openssl", *map(str, args)],
        input=data,
        capture_output=True,
        check=True,
        timeout=20,
    ).stdout


def enroll(terms_path, private, public):
    require(
        not private.exists() and not public.exists(),
        "fresh customer enrollment requires new paths",
    )
    private.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(
        not stat.S_IMODE(private.parent.stat().st_mode) & 0o077,
        "private buyer directory must be restricted to its owner",
    )
    openssl(["genpkey", "-algorithm", "ED25519", "-out", private])
    require(
        not stat.S_IMODE(private.stat().st_mode) & 0o077,
        "private buyer key mode differs",
    )
    der = openssl(["pkey", "-in", private, "-pubout", "-outform", "DER"])
    record = {
        "schema": "sovereign.civilization.customer-enrollment.v1",
        "role": "separate simulated purchaser / one administrator",
        "native_account": "sponsor-2",
        "terms_sha256": sha(terms_path.read_bytes()),
        "spki_sha256": sha(der),
        "algorithm": "Ed25519",
        "public_key_der_b64": base64.b64encode(der).decode(),
        "external_customer": False,
        "real_currency_authority": False,
    }
    public.parent.mkdir(parents=True, exist_ok=True)
    with public.open("xb") as dst:
        dst.write(encode(record))
    return record


def tender(
    terms,
    *,
    eligible,
    native_bid=None,
    cheaper_equivalent_bids=(),
    incumbent=False,
    self_service_satisfies_contract=False,
):
    buyer = terms["buyer"]
    native = terms["native_offer"]
    ordinary = terms["ordinary_offer"]
    rate = buyer["credit_per_allocated_staff_minute"]
    cap = buyer["wallet_ceiling_test"]
    wtp = buyer["value_per_complete_site_test"]
    require(
        cap == wtp == buyer["allowed_minutes_per_incident"] * rate
        and native["price_test"] == native["service_minutes"] * rate,
        "inconsistent precommitted tender",
    )
    price = native["price_test"] if native_bid is None else native_bid
    require(type(price) is int and price >= 0, "invalid quoted price")
    native_all = price + native["purchase_fee_test"] + native["use_fee_test"]
    new_minutes = sum(ordinary["new_vendor_handoff_minutes"].values())
    alternative = (
        ordinary["service_minutes"] * rate
        + ordinary["direct_payment_fee_test"]
        + (0 if incumbent else new_minutes * rate)
    )
    offers = [
        {"supplier": "ordinary signed SQLite service", "all_in_test": alternative}
    ]
    for bid in cheaper_equivalent_bids:
        require(
            type(bid["all_in_test"]) is int and bid["all_in_test"] >= 0,
            "invalid third-party quote",
        )
        if bid["equivalent_rights"] is True and bid["complete_service"] is True:
            offers.append(
                {"supplier": bid["supplier"], "all_in_test": bid["all_in_test"]}
            )
    if self_service_satisfies_contract:
        offers.append(
            {
                "supplier": "existing free self-service, complete equivalent obligation",
                "all_in_test": 0,
            }
        )
    best = min(offers, key=lambda r: (r["all_in_test"], r["supplier"]))
    if not eligible:
        decision = "REFUSE"
        reason = "complete independently pinned technical delivery is absent"
    elif price != native["price_test"]:
        decision = "REFUSE"
        reason = "supplier quote differs from the frozen licence offer"
    elif native_all > min(cap, wtp, buyer["endowment_test"]):
        decision = "REFUSE"
        reason = "all-in native quote exceeds the incident value or budget"
    elif best["all_in_test"] <= native_all:
        decision = "ORDINARY"
        reason = (
            "an equivalent ordinary supplier or self-provisioning is cheaper or tied"
        )
    else:
        decision = "BUY"
        reason = "verified managed delivery fits the frozen budget and strictly beats each eligible equivalent bid for this specific tender"
    return {
        "decision": decision,
        "reason": reason,
        "only_complete_site_units": int(eligible),
        "incident_value_test": wtp,
        "budget_test": cap,
        "native_price_test": price,
        "native_all_in_test": native_all,
        "lowest_ordinary": best,
        "native_buyer_budget_headroom_test": cap - native_all,
        "native_value_after_purchase_and_use_test": wtp - native_all,
        "ordinary_minus_native_test": best["all_in_test"] - native_all,
        "ordinary_new_vendor_minutes_used": 0 if incumbent else new_minutes,
        "matched_core_supplier_minutes": ordinary["service_minutes"],
        "native_onboarding_break_even_minutes": (
            native_all
            - ordinary["service_minutes"] * rate
            - ordinary["direct_payment_fee_test"]
        )
        / rate,
    }


def prepare(terms_path, technical_path, pins, *, ordinary_proof, outside_offers=()):
    terms = load(terms_path)
    r = load(technical_path)
    raw = technical_path.read_bytes()
    expected = pins["technical_receipt_sha256"]
    require(
        TOKEN.fullmatch(expected) and sha(raw) == expected,
        "technical receipt differs from the separate evaluation handoff",
    )
    require(
        r["schema"] == "sovereign.civilization.evaluation-receipt.v1"
        and r["stage"] == terms["stage"] == "FC-C",
        "wrong economic event or technical stage",
    )
    for field in FIELDS:
        require(
            isinstance(pins[field], str)
            and TOKEN.fullmatch(pins[field])
            and r[field] == pins[field],
            "independent technical commitment differs: " + field,
        )
    require(
        ordinary_proof["schema"] == "sovereign.civilization.ordinary-procurement.v1"
        and ordinary_proof["technical_receipt_sha256"] == expected
        and ordinary_proof["ordinary_renewal_winner"]
        and ordinary_proof["provenance"]["external_customers"] == 0
        and ordinary_proof["functional_controls"]["substituted_checkpoint_rejected"],
        "ordinary signed procurement benchmark unavailable for the same work",
    )
    from .ordinary import readback

    ordinary_cold = readback(
        ordinary_proof, pins["ordinary_checkpoint_sha256"], expected
    )
    require(
        ordinary_cold["two_checkpoint_signatures"] is True,
        "ordinary detached checkpoint not verifiable",
    )
    eligible = (
        r["decision"] == "GO"
        and r["eligible"] is True
        and r.get("correctness", {}).get("complete_delivery") is True
    )
    quote = pins["certified_native_offer"]
    require(
        quote["schema"] == "sovereign.civilization.prospective-certified-quote.v1"
        and sha(encode(quote)) == pins["certified_native_offer_sha256"]
        and quote["asset_registration_sha256"]
        == r["matched_references"]["registration_sha256"]
        and quote["technical_instrument_sha256"] == r["instrument_sha256"]
        and quote["eligible_qualification"] == "exact-settled-job"
        and quote["buyer"] == "sponsor-2"
        and quote["seller"] == r["matched_references"]["registered_owner"]
        and quote["buyer_preexisting_operation_right"] is False
        and quote["buyer_balance_before_purchase_test"]
        == terms["buyer"]["endowment_test"]
        and quote["rights"]
        == {
            "rights": ["operate"],
            "exclusive": False,
            "revocable": False,
            "expires": 180,
        }
        and TOKEN.fullmatch(quote["native_transaction"])
        and TOKEN.fullmatch(quote["source_checkpoint_sha256"]),
        "certified offer, registered right or recipient differs",
    )
    result = tender(
        terms,
        eligible=eligible,
        native_bid=quote["amount_test"],
        cheaper_equivalent_bids=outside_offers,
    )
    same = tender(
        terms, eligible=eligible, cheaper_equivalent_bids=outside_offers, incumbent=True
    )
    lower = tender(
        terms,
        eligible=eligible,
        cheaper_equivalent_bids=[
            {
                "supplier": "independently priced equivalent managed bid",
                "all_in_test": 10000,
                "equivalent_rights": True,
                "complete_service": True,
            }
        ],
    )
    free = tender(terms, eligible=eligible, self_service_satisfies_contract=True)
    return {
        "schema": "sovereign.civilization.customer-decision.v1",
        "economic_scope": "SIMULATED MARKET / one administrator / zero external commerce",
        "buyer_native_account": "sponsor-2",
        "terms_sha256": sha(terms_path.read_bytes()),
        "technical_receipt_sha256": expected,
        "technical_pins": {f: pins[f] for f in FIELDS},
        "certified_native_offer": quote,
        "certified_native_offer_sha256": pins["certified_native_offer_sha256"],
        "productive_service": r.get("productive_service", {}),
        "technical_eligible": eligible,
        "exact_order_id": sha(
            encode(
                [
                    terms["opportunity"],
                    expected,
                    sha(terms_path.read_bytes()),
                    "one-site-order",
                ]
            )
        ),
        "paid_now": False,
        "native_amount_authorized_test": result["native_price_test"]
        if result["decision"] == "BUY"
        else 0,
        "primary": result,
        "mandatory_incumbent_counterfactual": same,
        "cheaper_qualified_bid_control": lower,
        "self_service_equivalence_control": free,
        "ordinary_proof_sha256": sha(encode(ordinary_proof)),
        "ordinary_checkpoint_sha256": ordinary_cold["checkpoint_sha256"],
        "actual_external_paid_usd": 0,
        "true_external_organization": False,
    }


def sign(record, enrollment, secret):
    der = openssl(["pkey", "-in", secret, "-pubout", "-outform", "DER"])
    require(
        enrollment["spki_sha256"] == sha(der)
        and record["terms_sha256"] == enrollment["terms_sha256"],
        "wrong buyer or pre-enrolled tender",
    )
    payload = encode(record)
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "statement"
        f.write_bytes(payload)
        sig = openssl(["pkeyutl", "-sign", "-inkey", secret, "-rawin", "-in", f])
    return {
        "schema": "sovereign.civilization.signed-customer-authorization.v1",
        "buyer_spki_sha256": sha(der),
        "statement": record,
        "signature_ed25519_b64": base64.b64encode(sig).decode(),
    }


def verify(packet, enrollment, expected_key, expected_terms=None):
    require(
        enrollment["schema"] == "sovereign.civilization.customer-enrollment.v1"
        and enrollment["native_account"] == "sponsor-2"
        and enrollment["algorithm"] == "Ed25519"
        and enrollment["external_customer"] is False
        and enrollment["real_currency_authority"] is False,
        "buyer role or financial scope differs",
    )
    pub = base64.b64decode(enrollment["public_key_der_b64"], validate=True)
    s = packet["statement"]
    require(
        packet["schema"] == "sovereign.civilization.signed-customer-authorization.v1"
        and s["schema"] == "sovereign.civilization.customer-decision.v1",
        "wrong customer statement type",
    )
    require(
        packet["buyer_spki_sha256"]
        == enrollment["spki_sha256"]
        == sha(pub)
        == expected_key
        and s["terms_sha256"] == enrollment["terms_sha256"]
        and (not expected_terms or s["terms_sha256"] == expected_terms),
        "buyer enrollment or precommitted contract differs",
    )
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "key").write_bytes(pub)
        (t / "message").write_bytes(encode(s))
        (t / "signature").write_bytes(
            base64.b64decode(packet["signature_ed25519_b64"], validate=True)
        )
        openssl(
            [
                "pkeyutl",
                "-verify",
                "-pubin",
                "-keyform",
                "DER",
                "-inkey",
                t / "key",
                "-rawin",
                "-in",
                t / "message",
                "-sigfile",
                t / "signature",
            ]
        )
    require(
        s["buyer_native_account"] == enrollment["native_account"]
        and s["primary"]["decision"] in {"BUY", "REFUSE", "ORDINARY"}
        and s["certified_native_offer_sha256"]
        == sha(encode(s["certified_native_offer"]))
        and s["certified_native_offer"]["amount_test"]
        == s["primary"]["native_price_test"]
        and type(s["technical_eligible"]) is bool
        and s["exact_order_id"]
        == sha(
            encode(
                [
                    "R01",
                    s["technical_receipt_sha256"],
                    s["terms_sha256"],
                    "one-site-order",
                ]
            )
        ),
        "unexpected customer account, order or tender outcome",
    )
    require(
        s["actual_external_paid_usd"] == 0
        and s["true_external_organization"] is False
        and s["paid_now"] is False,
        "wrong economic or settlement boundary",
    )
    require(
        s["native_amount_authorized_test"]
        == (
            s["primary"]["native_price_test"]
            if s["primary"]["decision"] == "BUY" and s["technical_eligible"] is True
            else 0
        ),
        "unearned native spending authority",
    )
    return s


def main():
    p = argparse.ArgumentParser(description=__doc__)
    verbs = p.add_subparsers(dest="action", required=True)
    e = verbs.add_parser("enroll")
    e.add_argument("--terms", type=Path, default=HERE / "terms.json")
    e.add_argument("--private-key", type=Path, required=True)
    e.add_argument("--public", type=Path, required=True)
    a = verbs.add_parser("authorize")
    a.add_argument("--terms", type=Path, default=HERE / "terms.json")
    a.add_argument("--technical", type=Path, required=True)
    a.add_argument("--pins", type=Path, required=True)
    a.add_argument("--ordinary", type=Path, required=True)
    a.add_argument("--bids", type=Path)
    a.add_argument("--private-key", type=Path, required=True)
    a.add_argument("--enrollment", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    v = verbs.add_parser("verify")
    v.add_argument("--authorization", type=Path, required=True)
    v.add_argument("--enrollment", type=Path, required=True)
    v.add_argument("--public-key-sha256", required=True)
    v.add_argument("--terms-sha256")
    args = p.parse_args()
    if args.action == "enroll":
        ret = enroll(args.terms, args.private_key, args.public)
    elif args.action == "verify":
        ret = verify(
            load(args.authorization),
            load(args.enrollment),
            args.public_key_sha256,
            args.terms_sha256,
        )
    else:
        value = prepare(
            args.terms,
            args.technical,
            load(args.pins),
            ordinary_proof=load(args.ordinary),
            outside_offers=load(args.bids) if args.bids else [],
        )
        ent = load(args.enrollment)
        ret = sign(value, ent, args.private_key)
        verify(ret, ent, ent["spki_sha256"])
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("xb") as dst:
            dst.write(encode(ret))
    print(json.dumps(ret, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
