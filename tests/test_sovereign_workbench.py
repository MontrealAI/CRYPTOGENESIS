from hashlib import sha256
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import extensions, ledger, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.crypto import OpenSSLCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.verification_lab import aggregate, disclosure, jobs
from sovereign_compute.frontier import OPPORTUNITY
from sovereign_compute.workflow import Workbench
from tests import test_native_compute


@unittest.skipUnless(find_spec("wasmtime"), "the opt-in Compute engine is not installed")
class WorkbenchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_native_compute.NativeComputeTests.setUpClass()
        fixture = test_native_compute.NativeComputeTests
        cls.crypto, cls.keys, cls.validators, cls.genesis = fixture.crypto, fixture.keys, fixture.validators, fixture.genesis

    def certify(self, chain, proposal):
        body = chain.transaction("compute", proposal["actor"], proposal["payload"])
        item = ledger.envelope(body, wallet.sign_message(self.crypto, self.keys[body["actor"]], ledger.tx_message(body)))
        block = chain.prepare_block([item])
        votes = {actor: wallet.sign_message(self.crypto, self.keys[actor], ledger.block_message(block))
                 for actor in self.validators[:3]}
        chain.commit({"body": block, "certificate": votes})

    def docket(self, folder):
        stamp = aggregate.digest("fixture")
        instrument = aggregate.Instrument({"source_sha256": stamp, "program_sha256": stamp, "domain": "workbench"},
                                          [3, 4], [19, 7])
        queries = [[0, 2]]
        crypto = OpenSSLCrypto()
        roles = {role: crypto.generate("ed25519") for role in jobs.ROLES}
        policy = {"schema": jobs.POLICY, "reviewers": {role: pair.public_key for role, pair in roles.items()},
                  "disclosure": disclosure.enroll(instrument.anchor, queries)}
        job = jobs.define("workbench", instrument.anchor, policy, queries)
        packet = instrument.issue(queries)
        reviews = []
        for role, pair in roles.items():
            body = jobs.review_body(job, packet, role, [7])
            reviews.append({"body": body, "signature": crypto.sign(pair, jobs.signing_bytes(body))})
        for name, data in (("anchor", instrument.anchor), ("review-policy", policy),
                           ("job-docket", {"schema": jobs.DOCKET, "job": job, "packet": packet, "reviews": reviews})):
            wallet.write_json(folder / (name + ".json"), data)
        return {"anchor_sha": aggregate.digest(instrument.anchor), "policy_sha": aggregate.digest(policy),
                "job_sha": aggregate.digest(job)}

    def test_certified_transitions_resume_and_invalidation_is_scoped(self):
        chain = StandardNativeLedger(self.genesis, self.crypto)
        before = chain.fork()
        keys = {name: wallet.new_keys(self.crypto, ledger.PQ_ONLY_ALGORITHMS)
                for name in ("frontier", "living-capability-graph")}
        registry = {"schema": extensions.REGISTRY, "chain_id": chain.chain_id, "version": 2, "extensions": {
            name: {"capabilities": [capability], "policy": ledger.make_policy(keys[name].values())}
            for name, capability in (("frontier", "opportunity-brief"), ("living-capability-graph", "capability-receipt"))}}
        pin = extensions.registry_pin(registry)

        def attest(name, capability, path):
            raw = path.read_bytes()
            body = {"schema": extensions.RECORD, "chain_id": chain.chain_id, "height": chain.height,
                    "tip": chain.tip, "registry": pin, "principal": name, "capability": capability,
                    "sequence": 1, "issued_at": 100, "expires_at": 200,
                    "artifact": {"sha256": sha256(raw).hexdigest(), "size": len(raw), "format": "application/json"}}
            return {"body": body, "signatures": wallet.sign_message(self.crypto, keys[name], extensions.message(body))}

        with TemporaryDirectory() as scratch:
            folder = Path(scratch)
            trust = self.docket(folder)
            artifact = folder / "frontier.json"
            wallet.write_json(artifact, {"schema": OPPORTUNITY, "opportunity": "verify-source",
                                         "objective": "Verify the original aggregate",
                                         "acceptance": ["Compare the exact pinned result"], "artifact": "source-fixture"})
            envelope = attest("frontier", "opportunity-brief", artifact)
            data = {"now": 120, "sponsor": "member", "worker": "worker", "reviewer": "reviewer", "arbiter": "arbiter",
                    "job": "fixture", "amount": 13, "expires": 30, "docket_pins": trust}
            with Workbench(folder / "workbench", chain.chain_id) as service:
                enrolled = service.enroll(chain, registry, pin, envelope, artifact, **data)
                with self.assertRaises(ValueError):
                    service.enroll(chain, registry, pin, envelope, artifact, **{**data, "amount": 14})
                with self.assertRaises(ValueError):
                    service.next(chain, "fixture", "worker")
                self.assertEqual(service.next(chain, "fixture", "member")["proposal"], enrolled["proposal"])
                self.certify(chain, enrolled["proposal"])
                submitted = service.next(chain, "fixture", "worker", docket=folder)
                self.certify(chain, submitted["proposal"])
            with Workbench(folder / "workbench", chain.chain_id) as service:
                decision = {"action": "review", "commitment": digest("local-verdict-fixture", "accepted"), "approve": True}
                with self.assertRaises(ValueError):
                    service.next(chain, "fixture", "worker", docket=folder, decision=decision)
                review = service.next(chain, "fixture", "reviewer", docket=folder, decision=decision)
                self.certify(chain, review["proposal"])
                accept = service.next(chain, "fixture", "member", docket=folder)
                self.certify(chain, accept["proposal"])
                settle = service.next(chain, "fixture", "worker")
                self.certify(chain, settle["proposal"])
                retained = service.retain(chain, "fixture", folder)
                self.assertEqual(retained["node"]["authority"], "evidence-only")
                self.assertTrue(service.eligible(retained["id"]))
                with self.assertRaisesRegex(ValueError, "older"):
                    service.next(before, "fixture", "member")
                revoked = folder / "revoke.json"
                wallet.write_json(revoked, {"schema": "sovereign.capability-invalidation.v1", "reference": retained["id"],
                                            "reason": digest("invalidation-fixture", "scope changed")})
                signed = attest("living-capability-graph", "capability-receipt", revoked)
                service.invalidate(chain, registry, pin, signed, revoked, now=120)
                self.assertFalse(service.eligible(retained["id"]))
                self.assertEqual(chain.state["compute"]["jobs"]["fixture"]["status"], "settled")
