"""Adversarial controls for optional open TEST grants (disposable only)."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from cryptogenesis import ledger, submission, wallet, wallet_enrollment, wallet_sdk
from qualification.sovereign_key_recovery.reference import candidate_account_id
from qualification.wallet_journey import SealingFixture
from qualification.unified_rules import StandardNativeLedger
import test_wallet_enrollment as inherited

class OpenTestGrant(TestCase):
    setUpClass=classmethod(inherited.SponsoredEnrollmentTests.setUpClass.__func__)
    sponsor_fragments=inherited.SponsoredEnrollmentTests.sponsor_fragments
    def test_open_budget_and_recovery(self):
        self.sponsor_signs=0
        chain=self.chain.fork(); issuer_calls=[]
        with TemporaryDirectory() as d:
            root=Path(d);pool=submission.TransactionPool(root/'pool',chain.chain_id)
            pin=wallet_enrollment.policy_pin(self.policy)
            def make(): return wallet_enrollment.SponsoredEnrollment(root/'journal',self.policy,pin,pool,self.sponsor_fragments)
            b=make()
            def card(owner,account=None):
                k=self.keys[owner]
                return wallet_sdk.receive_card(chain.chain_id,account or candidate_account_id(chain.chain_id,k),ledger.make_policy(k.values()))
            def issue(stmt):
                issuer_calls.append(stmt["card"])
                return wallet.sign_message(self.crypto,self.keys["issuer"],wallet_enrollment.grant_message(stmt))
            first,second=card("first"),card("second")
            with self.assertRaisesRegex(ValueError,"initial public policy"):
                b.open_test_grant(chain,card("first","arbitrary-identity"),issue)
            with self.assertRaises(ValueError):
                b.open_test_grant(chain,{**first,"chain_id":"wrong"},issue)
            self.assertEqual(issuer_calls,[])
            grant=b.open_test_grant(chain,first,issue)
            p=b.prepare(chain,first,grant)
            request,review=p["request"],p["review"]
            proofs=[wallet_sdk._fragment(chain,request,review["request_id"],key,"proof") for key in self.keys["first"].values()]
            with self.assertRaisesRegex(ValueError,"invalid possession receipt"):
                b.enroll(chain,first,grant,request,[{**proofs[0],"receipt":"AAAA"},proofs[1]])
            self.assertEqual(self.sponsor_signs,0)
            with patch.object(pool,"submit",side_effect=OSError("lost response before pool enqueue")):
                with self.assertRaises(OSError):b.enroll(chain,first,grant,request,proofs)
            self.assertEqual(self.sponsor_signs,1)
            b=make()
            repeat=b.open_test_grant(chain,first,issue)
            queued=b.resume(chain,first,repeat)
            self.assertEqual(queued["state"],"queued")
            before=len(issuer_calls)
            with self.assertRaisesRegex(ValueError,"budget is exhausted"):b.open_test_grant(chain,second,issue)
            self.assertEqual(len(issuer_calls),before)
            _,proposal=pool._plans(chain,[],reserve=False,count=1)[0]
            native=SealingFixture(chain,self.roles,self.keys)
            native.include(proposal["transactions"][0])
            verified=native.ledger
            pool._plans(verified,[native.seals[0]["native_block"]],reserve=False,count=1)
            b=make()
            r=b.resume(verified,first,b.open_test_grant(verified,first,issue))
            self.assertEqual(r["state"],"certified")
            self.assertEqual(r["id"],queued["id"])
            self.assertEqual(verified.state["accounts"][first["account"]]["balance"],100)
            self.assertGreater(verified.state["accounts"]["sponsor"]["balance"],114)
            before=len(issuer_calls)
            with self.assertRaisesRegex(ValueError,"budget is exhausted"):b.open_test_grant(verified,second,issue)
            self.assertEqual(len(issuer_calls),before)
            self.assertEqual(self.sponsor_signs,1)
    def test_open_never_sov(self):
        other=StandardNativeLedger({**self.chain.genesis,"native_asset":{"symbol":"SOV","decimals":9}},self.crypto)
        with TemporaryDirectory() as d:
            root=Path(d);pool=submission.TransactionPool(root/'pool',other.chain_id)
            policy={**self.policy,"chain_id":other.chain_id}
            b=wallet_enrollment.SponsoredEnrollment(root/'journal',policy,wallet_enrollment.policy_pin(policy),pool,self.sponsor_fragments)
            calls=[]
            with self.assertRaisesRegex(ValueError,"explicitly configured TEST"):
                b.open_test_grant(other,{},lambda stmt:calls.append(stmt))
            self.assertEqual(calls,[])
