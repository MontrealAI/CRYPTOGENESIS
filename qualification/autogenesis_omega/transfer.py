"""Apply source-bound decision coverage to public observer routing without a network."""

import ast
from hashlib import sha256
import json
from pathlib import Path

from cryptogenesis.frontier_change import body as retained_body
from cryptogenesis.public_observations import PUBLIC_SOURCES
from cryptogenesis.research_storage import retained
from cryptogenesis.source_monitor import poll
from .lock_certificate import ROOT, _same_ast

CONTRACT = Path(__file__).with_name("transfer_contract.json")
RELEASE_RECEIPT = ROOT / "evidence/libsodium-requalification.json"
IDENTIFIER = "libsodium_publisher_release"

FRAGMENT = '''
if observation["status"] != "observed":
    change = "unavailable"
elif last_seen_hash is None:
    change = "first_observation"
elif observation["sha256"] == last_seen_hash:
    change = "same_bytes"
else:
    change = "review_source_change"
'''


def coverage(contract):
    for name, pin in contract["source_sha256"].items():
        if sha256((ROOT / name).read_bytes()).hexdigest() != pin:
            raise ValueError(f"unreviewed routing source {name}")
    body = ast.parse((ROOT / "cryptogenesis/public_observations.py").read_bytes())
    branches = [node for node in ast.walk(body) if isinstance(node, ast.If) and _same_ast([node], FRAGMENT)]
    if len(branches) != 1:
        raise ValueError("expected one reviewed decoded observation branch")
    classes = [
        (False, False, False, "unavailable"),
        (False, True, False, "unavailable"),
        (True, False, False, "first_observation"),
        (True, True, False, "review_source_change"),
        (True, True, True, "same_bytes"),
    ]
    return [{"observed": observed, "last_seen": last_seen, "matches": matches, "expected": expected}
            for observed, last_seen, matches, expected in classes]


def trial(root, *, qualify_source):
    contract = json.loads(CONTRACT.read_bytes())
    declared = coverage(contract) if qualify_source else []
    source = RELEASE_RECEIPT.read_bytes()
    release = json.loads(source)
    payloads = {arm: json.dumps({"tag_name": release[arm]["libsodium_version"]}, sort_keys=True).encode()
                for arm in ("incumbent", "candidate")}
    observed, advisories = [], []
    for arm, expected in contract["scenarios"]:
        def fetch(url):
            if url != PUBLIC_SOURCES[IDENTIFIER] or arm == "unavailable":
                return {"status": "unavailable", "error": "disposable offline observation"}
            body = payloads[arm]
            return {"status": "observed", "sha256": sha256(body).hexdigest(), "bytes": len(body), "_payload": body}

        result = poll(root, fetch=fetch)
        if (result["source_outcomes"][IDENTIFIER] != expected
                or any(status != "unavailable" for name, status in result["source_outcomes"].items()
                       if name != IDENTIFIER)):
            raise ValueError("actual routing diverged from the frozen oracle")
        observed.append(expected)
        if result["advisory"]:
            advisories.append((len(observed), result["advisory"]))
    if len(advisories) != 1 or advisories[0][0] != 6:
        raise ValueError("offline sequence did not yield exactly the expected new review")
    advisory = retained(root / "advisories", advisories[0][1])
    previous, current = (sha256(payloads[arm]).hexdigest() for arm in ("incumbent", "candidate"))
    row = advisory["changed_sources"][IDENTIFIER]
    if (set(advisory["changed_sources"]) != {IDENTIFIER} or advisory["approval_authority"] is not False
            or row["previous_sha256"] != previous or row["observed_sha256"] != current):
        raise ValueError("advisory omitted the old-to-new observation or expanded authority")
    for arm, identity in (("incumbent", previous), ("candidate", current)):
        if retained_body(root / "source-bodies", identity, len(payloads[arm])) != payloads[arm]:
            raise ValueError("retained disposable body does not match the fixture")
    return {"observed": observed, "advisory_count": len(advisories), "decoded_classes": declared,
            "historical_receipt_sha256": sha256(source).hexdigest(), "input_sha256": [previous, current],
            "scope": "disposable projections of public qualification versions, no publisher contact",
            "production_authority": False}
