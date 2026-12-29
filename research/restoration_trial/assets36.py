"""Compare explicit TEST licensing with optional atomic purchase on a separate compute fixture."""
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns

from cryptogenesis.codec import digest
from sovereign_compute import omega_assets
from tests.test_omega_commerce import OmegaCommerceTest
from bind32 import need


def exercise():
    source = Path(__file__).read_bytes()
    # The capability is a fixed audit function over a retained record, never downloaded code.
    terms = ["worker", "operate", "test-only", "revocable", 20]
    document = dict(schema=omega_assets.SCHEMA, type="receipt-audit", version="v1",
                    capabilities=["audit-receipt"], implementation=digest("code", b64encode(source).decode()),
                    provenance=[digest("source", sha256(source).hexdigest())], rights=digest("scope", terms))
    evidence = []
    for paid in (False, True):
        OmegaCommerceTest.setUpClass()
        x = OmegaCommerceTest()
        x.setUp()
        x.document = document
        start = perf_counter_ns()
        balances = lambda: {k:v["balance"] for k,v in x.chain.state["accounts"].items()}
        initial = balances()
        x.register()

        def inspect():
            return omega_assets.inspect(x.chain, 1, document, account="worker")["principal"]

        need(not inspect()["can_operate"], "registration implied permission")
        if paid:
            quote = x.quote()
            before = balances()
            x.send("worker", "buy-licence", quote=quote)
            need(balances()["member"] - before["member"] == 517, "seller credit")
        else:
            x.send("member", "offer-licence", recipient="worker", rights=["operate"],
                   until=20, exclusive=False, revocable=True)
            x.send("worker", "accept-licence", exact_terms=inspect()["offer_terms"])
        x.send("worker", "operate", capability=1)

        def audit(record, description):
            need(description == document and inspect()["can_operate"], "unauthorized")
            need(set(record) == {"principal","fees","debit"} and
                 all(type(v) is int and v >= 0 for v in record.values()), "closed effects")
            return record["debit"] == record["principal"] + record["fees"]

        sample = dict(principal=100, fees=9, debit=109)
        need(audit(sample, document) and not audit(dict(sample, debit=100), document), "audit")
        for row, desc in [(sample, dict(document, rights=digest("scope", ["all"]))),
                          (dict(sample, redemption=1), document)]:
            try:
                audit(row, desc)
            except ValueError:
                continue
            raise ValueError("unexpected effect")
        x.send("member", "revoke-licence", recipient="worker")
        need(not inspect()["can_operate"], "revocation")
        delta = {k:v-initial[k] for k,v in balances().items()}
        need(sum(delta.values()) == 0 and delta["collector"] > 0, "conservation")
        evidence.append(dict(paid=paid, price=517 if paid else 0, elapsed_ns=perf_counter_ns()-start, delta=delta,
                             origin=x.chain.chain_id, tip=x.chain.tip, height=x.chain.height))
    return dict(artifact=sha256(source).hexdigest(), document=document, alternatives=evidence)


if __name__ == "__main__":
    print(json.dumps(exercise(), indent=2))
