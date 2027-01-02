"""Native TEST open issuer authority, adverse and observed operation counts."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from copy import deepcopy
from time import perf_counter
import importlib.util,statistics
from hashlib import sha256
from cryptogenesis import ledger, submission, wallet, wallet_enrollment, wallet_sdk
from cryptogenesis.codec import canonical
from qualification.sovereign_key_recovery.reference import candidate_account_id
from qualification.wallet_journey import SealingFixture
from qualification.unified_rules import StandardNativeLedger
import test_wallet_enrollment as inherited

class OpenAuthority(TestCase):
    setUpClass=classmethod(inherited.SponsoredEnrollmentTests.setUpClass.__func__)
    sponsor_fragments=inherited.SponsoredEnrollmentTests.sponsor_fragments
    def card(self,chain,owner):
        keys=self.keys[owner]
        return wallet_sdk.receive_card(chain.chain_id,candidate_account_id(chain.chain_id,keys),ledger.make_policy(keys.values()))
    def authority(self,chain,policy):
        stmt=wallet_enrollment.open_authority_statement(chain,policy)
        return {"statement":stmt,"signatures":wallet.sign_message(self.crypto,self.keys["issuer"],wallet_enrollment.open_authority_message(stmt))}
    def test_baseline_repeated_signing_replaced(self):
        comparator=Path(__file__).with_name("old_open_wallet_enrollment.py")
        self.assertEqual(sha256(comparator.read_bytes()).hexdigest(),"1ace155448621fea9a7a596af39041419ef85726a308ec26b2ee5cd8826091b1", "historical open grant comparator differs")
        spec=importlib.util.spec_from_file_location("cryptogenesis.old_open_wallet_enrollment",comparator)
        old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
        self.sponsor_signs=0;chain=self.chain.fork();calls=[]
        with TemporaryDirectory() as d:
            root=Path(d);pool=submission.TransactionPool(root/"pool",chain.chain_id)
            pin=wallet_enrollment.policy_pin(self.policy)
            old_b=old.SponsoredEnrollment(root/"old",self.policy,pin,pool,self.sponsor_fragments)
            cards=[self.card(chain,"first"),self.card(chain,"second")]
            def issue(stmt):
                calls.append(stmt["card"])
                return wallet.sign_message(self.crypto,self.keys["issuer"],old.grant_message(stmt))
            legacy_times=[]
            for card in cards*4:
                start=perf_counter();old_b.open_test_grant(chain,card,issue);legacy_times.append(perf_counter()-start)
            self.assertEqual(len(calls),8)
            self.assertEqual(self.sponsor_signs,0)
            start=perf_counter();authority=self.authority(chain,self.policy);authority_s=perf_counter()-start
            b=wallet_enrollment.SponsoredEnrollment(root/"new",self.policy,pin,pool,self.sponsor_fragments,open_test_authority=authority)
            observed=[]
            for card in cards*16:
                start=perf_counter();got=b.open_test_grant(chain,card);observed.append(perf_counter()-start)
                self.assertEqual(canonical(got),canonical(authority))
            with b._connect() as c:self.assertEqual(c.execute("SELECT count(*) FROM enrollment").fetchone()[0],0)
            self.assertEqual(len(calls),8);self.assertEqual(self.sponsor_signs,0);self.assertEqual(chain.height,0)
            print("MEASURE old eight public requests issuer calls=8; new 32 public requests issuer calls=0; one offline authority setup.")
            print("MEASURE old median ms",round(statistics.median(legacy_times)*1e3,2),"new median ms",round(statistics.median(observed)*1e3,2),"offline authority ms",round(authority_s*1e3,2))
    def test_authority_budget_restart_possession(self):
        self.sponsor_signs=0;chain=self.chain.fork()
        with TemporaryDirectory() as d:
            root=Path(d);pool=submission.TransactionPool(root/"pool",chain.chain_id);pin=wallet_enrollment.policy_pin(self.policy)
            authority=self.authority(chain,self.policy)
            def make(a=authority):return wallet_enrollment.SponsoredEnrollment(root/"journal",self.policy,pin,pool,self.sponsor_fragments,open_test_authority=a)
            b=make();first,second=self.card(chain,"first"),self.card(chain,"second")
            self.assertEqual(b.activate_open_test_authority(chain),self.policy["valid_until"])
            self.assertEqual(self.sponsor_signs,0)
            grant=b.open_test_grant(chain,first)
            b2=make();self.assertEqual(b2.open_test_grant(chain,first),grant)
            bad=deepcopy(authority);bad["signatures"].pop(next(iter(bad["signatures"])))
            with self.assertRaisesRegex(ValueError,"exact open TEST authority"):make(bad)
            disabled=make(None)
            with self.assertRaisesRegex(ValueError,"not configured"):disabled.prepare(chain,first,authority)
            with self.assertRaises(ValueError):b.open_test_grant(chain,{**first,"chain_id":"wrong"})
            with self.assertRaisesRegex(ValueError,"initial public policy"):
                b.open_test_grant(chain,wallet_sdk.receive_card(chain.chain_id,"arbitrary",first["policy"]))
            tampered=deepcopy(authority);tampered["statement"]["policy"]="wrong"
            with self.assertRaisesRegex(ValueError,"not configured"):b.prepare(chain,first,tampered)
            p=b.prepare(chain,first,grant);request,review=p["request"],p["review"]
            proofs=[wallet_sdk._fragment(chain,request,review["request_id"],key,"proof") for key in self.keys["first"].values()]
            with self.assertRaisesRegex(ValueError,"invalid possession receipt"):
                b.enroll(chain,first,grant,request,[{**proofs[0],"receipt":"AAAA"},proofs[1]])
            self.assertEqual(self.sponsor_signs,0)
            with patch.object(pool,"submit",side_effect=OSError("lost after durable reservation")):
                with self.assertRaises(OSError):b.enroll(chain,first,grant,request,proofs)
            self.assertEqual(self.sponsor_signs,1)
            b=make();queued=b.resume(chain,first,b.open_test_grant(chain,first));self.assertEqual(queued["state"],"queued")
            with self.assertRaisesRegex(ValueError,"budget is exhausted"):b.open_test_grant(chain,second)
            _,proposal=pool._plans(chain,[],reserve=False,count=1)[0]
            native=SealingFixture(chain,self.roles,self.keys);native.include(proposal["transactions"][0]);verified=native.ledger
            pool._plans(verified,[native.seals[0]["native_block"]],reserve=False,count=1)
            b=make();r=b.resume(verified,first,b.open_test_grant(verified,first));self.assertEqual(r["state"],"certified")
            self.assertEqual(r["id"],queued["id"]);self.assertEqual(self.sponsor_signs,1)
            self.assertGreater(verified.state["accounts"]["sponsor"]["balance"],114)
            with self.assertRaisesRegex(ValueError,"budget is exhausted"):b.open_test_grant(verified,second)
            self.assertEqual(self.sponsor_signs,1)
            reset=wallet_enrollment.SponsoredEnrollment(root/"lost-journal",self.policy,pin,pool,self.sponsor_fragments,open_test_authority=authority)
            with self.assertRaisesRegex(ValueError,"signed opening head"):reset.open_test_grant(verified,second)
            self.assertEqual(self.sponsor_signs,1)
    def test_invalid_signature_and_real_asset(self):
        self.sponsor_signs=0;chain=self.chain.fork()
        with TemporaryDirectory() as d:
            root=Path(d);pool=submission.TransactionPool(root/"pool",chain.chain_id);pin=wallet_enrollment.policy_pin(self.policy)
            bad=self.authority(chain,self.policy);bad["signatures"].pop(next(iter(bad["signatures"])))
            b=wallet_enrollment.SponsoredEnrollment(root/"bad",self.policy,pin,pool,self.sponsor_fragments,open_test_authority=bad)
            with self.assertRaises(ValueError):b.open_test_grant(chain,self.card(chain,"first"))
            other=StandardNativeLedger({**chain.genesis,"native_asset":{"symbol":"SOV","decimals":9}},self.crypto)
            p={**self.policy,"chain_id":other.chain_id}
            with self.assertRaisesRegex(ValueError,"valueless TEST chain"):self.authority(other,p)
            stmt={"schema":wallet_enrollment.OPEN_AUTHORITY,"policy":wallet_enrollment.policy_pin(p),"chain_id":other.chain_id,
                  "valid_until":p["valid_until"],"opening":{"height":other.height,"tip":other.tip,"sponsor_nonce":0}}
            a={"statement":stmt,"signatures":wallet.sign_message(self.crypto,self.keys["issuer"],wallet_enrollment.open_authority_message(stmt))}
            b=wallet_enrollment.SponsoredEnrollment(root/"sov",p,wallet_enrollment.policy_pin(p),submission.TransactionPool(root/"sovpool",other.chain_id),self.sponsor_fragments,open_test_authority=a)
            with self.assertRaisesRegex(ValueError,"sponsored TEST chain"):b.open_test_grant(other,self.card(other,"first"))
            self.assertEqual(self.sponsor_signs,0)
