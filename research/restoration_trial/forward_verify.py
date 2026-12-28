"""Reconstruct two in-memory public histories. Keys and signing excluded."""
from pathlib import Path
import json
import sys
from cryptogenesis import crypto, codec, ledger, founder_authority as fa, atomic_continuity as ac
from qualification.chartered_controller import installed_host
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger


def check(test, label):
    if not test:
        raise ValueError(label)


def stop(*args, **kwargs):
    raise RuntimeError("public records only")


crypto.OpenSSLCrypto.sign = crypto.OpenSSLCrypto.generate = StandardCrypto.sign = stop
edition = {"--review36":"36", "--review34":"34", "--review35":"35"}.get(sys.argv[1], "32")
profile = f"sovereign.r{edition}.forward.test.1"
dest, receipt, target = map(Path, sys.argv[2:] if edition != "32" else sys.argv[1:])
pins = json.loads(target.read_bytes())
origins = set()
for tag, name, size in [("HOLD", "conflict", 10), ("PASS", "history", 13)]:
    root = dest/name
    line, = [x for x in receipt.read_text().splitlines() if x.startswith(tag+" ")]
    _, length, origin, tip, expected_state = line.split()
    g = codec.loads((root/"origin").read_bytes())
    cfg = g["opening_continuity"]
    plan = cfg["panel_recovery"]["restoration"]
    check(plan["profile"] == profile and cfg["admission_host"] == installed_host()
          and set(plan["pins"]) == set(pins) | {"distribution"} and "distribution" not in pins
          and all(plan["pins"][k] == v for k,v in pins.items()), "target and application")
    chain = StandardNativeLedger(g, StandardCrypto())
    check(chain.chain_id == origin and origin not in origins and int(length) == size, "unique history")
    origins.add(origin)
    check(len(list(root.glob("block-*"))) == size, "complete archive")
    for i in range(1, size+1):
        block = codec.loads((root/f"block-{i:02}").read_bytes())
        chain.commit(block)
        s = chain.state
        a = s[fa.FIELD]
        check(sum(x["balance"] for x in s["accounts"].values()) == 10**18, "supply")
        if i == 1:
            initial = a
        if i == 2:
            check(s["forward_review"]["stage"] == "enrolled", "standing mandate")
        if i == 3:
            check(a["identity"] != initial["identity"] and a["generation"] == 2, "accession")
            successor = a
        if i == 6:
            claims = s["r31"]["receipts"]
            check(len(claims) == 1, "intervening service claim")
            before = a
        if i == 7:
            check(a == before, "petition grants no authority")
        check(s["accounts"] == chain._genesis["accounts"] or
              all(s["accounts"][k]["balance"] == p["balance"] and s["accounts"][k]["policy"] == p["policy"]
                  for k,p in g["accounts"].items()), "separate owner")
        if i >= 7:
            check(s["r31"]["receipts"] == claims, "earned claim")
        if 3 <= i <= 11:
            check(a["identity"] == successor["identity"] and a["generation"] == 2, "no early transfer")
        if i == 12:
            check(a["identity"] == initial["identity"] and a["generation"] == 3
                  and a["vetoes"] == initial["vetoes"] and not a["permits"]
                  and ac.covered(a, 13), "lawful scope and fresh coverage")
            for prior in (initial, successor):
                check(set(a["continuity"]["designations"]).isdisjoint(prior["continuity"]["designations"]),
                      "old designation retired")
                check(all(codec.digest("former-founder-key-v1", k) in a["revoked_keys"]
                          for k in prior["policy"]["keys"].values()), "retired office keys")
        if i == 13:
            check(len(a["vetoes"]) == 2 and initial["vetoes"].items() <= a["vetoes"].items(), "fresh veto")
    check(chain.tip == tip and chain.state_commitment() == expected_state, "terminal commitments")
    check(s["forward_review"]["stage"] == ("conflict" if size == 10 else "restored"), "outcome")
    print("PASS signer-free replay", name, size, s["forward_review"]["stage"], origin)
