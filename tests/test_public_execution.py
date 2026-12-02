"""Public, valueless governed execution checks against the installed optional providers."""

from copy import deepcopy
from hashlib import sha1, sha256
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import sys
import unittest

from cryptogenesis import evolution_constitution, evolution_registry as registry, ledger, wallet
from cryptogenesis.codec import digest
from cryptogenesis.submission import transaction_id
from qualification import public_commerce as sample
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import evm, evm_review, native_sdk, portable_runtime as guest, wasm_memory

HERE = Path(__file__).resolve()
# A synthetic 40-hex source identifier for disposable protocol-unit tests; no upstream release claim.
UNIT_SOURCE = sha1(b"source-boundary-test" + HERE.read_bytes(),usedforsecurity=False).hexdigest()


def installed(distribution):
    try:
        return bool(version(distribution))
    except PackageNotFoundError:
        return False


@unittest.skipUnless(sys.platform == "linux" and installed("wasmtime"),"Linux Wasmtime isolation required")
class PublicExecution(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        crypto,seats,keys,genesis=sample.genesis_material()
        cls.crypto,cls.seats,cls.keys=crypto,seats,keys
        cls.reviewers={name:wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS) for name in registry.BASE}
        genesis[registry.FIELD]={"constitution":evolution_constitution.pin(),
            "active":{name:registry.descriptor(implementation,UNIT_SOURCE,digest("test-dependencies",name),
                                              digest("test-specification",name),digest("test-observation",name))
                      for name,implementation in registry.BASE.items()},
            "reviewers":{name:ledger.make_policy(pair.values()) for name,pair in cls.reviewers.items()}}
        cls.genesis=genesis

    def setUp(self):
        self.net=SealingFixture(StandardNativeLedger(self.genesis,self.crypto),self.seats,self.keys)

    def transition(self,component,implementation,dependencies,specification,interpreter=None):
        chain=self.net.ledger
        successor=registry.descriptor(implementation,UNIT_SOURCE,dependencies,specification,
                                      digest("public-runtime-test",implementation),interpreter)
        previous=registry.predecessor(chain.state[registry.FIELD]["active"],component)
        request={"component":component,"previous":digest("evolution-capability-v1",previous),"successor":successor,
                 "constitution":evolution_constitution.pin(),"parent":chain.tip,"state_root":chain.state_commitment(),
                 "height":chain.height+1}
        tx=chain.transaction(registry.KIND,"governance",request,valid_for=1)
        sign=lambda keys,body:wallet.sign_message(chain.crypto,keys,body)
        votes={v:sign(self.keys[v],ledger.tx_message(tx)) for v in sorted(chain.state["governors"])[:chain.quorum]}
        proof=sign(self.reviewers[registry.authority(component)],ledger.proof_message(tx))
        with self.assertRaises(ValueError):
            chain.prepare_block([ledger.envelope(tx,approvals=votes)])
        self.net.include(ledger.envelope(tx,approvals=votes,proof=proof))
        return successor

    def test_admitted_portable_calculator_cannot_change_native_custody(self):
        wasm=self.transition("wasm",wasm_memory.COMPONENT,wasm_memory.dependencies(),wasm_memory.specification())
        self.assertEqual(wasm["specification"],wasm_memory.specification())
        wat='''(module
          (import "sovereign" "read" (func $read (param i64) (result i64)))
          (memory 1 1)
          (func (export "execute") (param i64 i64 i64 i64 i64) (result i64) (i64.const 0))
          (func (export "query") (param i64 i64 i64 i64 i64) (result i64)
            (i64.add (call $read (i64.const 1)) (local.get 2))))'''
        from sovereign_compute.runtime import compile_contract
        module=compile_contract(wat)
        impl="stock-offset-example"
        desc=self.transition(guest.slot(impl),impl,guest.dependencies(),guest.specification(impl,module),module)
        body={"component":guest.slot(impl),"pin":digest("evolution-capability-v1",desc),"program":[17],
              "call":{"operation":1,"args":[9,0,0],"fuel":80}}
        chain=self.net.ledger
        user=sample.BUYER
        pre=chain.state["accounts"][user]["balance"]
        packet=sample.include(self.net,self.keys,native_sdk.proposal(chain,user,guest.ACTION,body))
        rec=self.net.ledger.state["compute"]["receipts"][transaction_id(packet)]
        self.assertEqual((rec["result"],rec["status"]),(26,"committed"))
        self.assertEqual(self.net.ledger.state["accounts"][user]["balance"],pre-rec["fee"])
        with self.assertRaises(ValueError):
            guest.evaluate(self.net.ledger.state,user,{**body,"pin":digest("changed-guest",0)})

    @unittest.skipUnless(installed("ethereum-execution"),"install the optional pinned Prague provider")
    def test_real_prague_create_query_fee_and_scoped_code(self):
        lock=Path(evm.__file__).with_name("prague-requirements.txt").read_text()
        self.transition("evm",evm.PROFILE,digest("sovereign-prague-dependency-list-v1",lock),evm.specification())
        chain=self.net.ledger
        runtime="604960005260206000f3"
        data={"gas":9000,"value":0,"data":"600a600c600039600a6000f3"+runtime}
        who=sample.BUYER
        before=chain.state["accounts"][who]["balance"]
        packet=sample.include(self.net,self.keys,native_sdk.proposal(chain,who,"evm_create",data))
        chain=self.net.ledger
        rec=chain.state["compute"]["receipts"][transaction_id(packet)]
        address=rec["evm"]["address"]
        self.assertEqual(chain.state["compute"]["evm"][address]["code"],runtime)
        self.assertEqual(chain.state["accounts"][who]["balance"],before-rec["fee"])
        answer=evm.query(chain,who,address,evm.code_commitment(runtime),"",gas=1000)
        self.assertEqual(int(answer["output"],16),73)
        with self.assertRaises(ValueError):
            evm.query(chain,who,address,evm.code_commitment("00"),"",gas=1000)

    def test_packaged_abi_derives_from_the_public_escrow(self):
        import json
        from importlib.resources import files
        root=files("qualification").joinpath("prague")
        compiled=json.loads(root.joinpath("contracts.json").read_text())
        self.assertEqual(compiled["source_sha256"],sha256(root.joinpath("NativeCommerce.sol").read_bytes()).hexdigest())
        escrow=compiled["artifacts"]["NativeEscrow"]
        address=evm.native_address(self.net.ledger.state["accounts"][sample.PROVIDER]["compute_id"])
        data=escrow["selectors"]["withdraw(address,uint256)"] + address.rjust(64,"0") + f"{87:064x}"
        payload={"action":"evm_call","fee":32,"input":{"to":"12"*20,"code":evm.code_commitment(escrow["runtime"]),
                                                        "gas":25,"value":0,"data":data}}
        review=evm_review.signing_review(self.net.ledger,payload)
        self.assertEqual(review["evm_escrow_debit"],"87")
        self.assertIn(sample.PROVIDER,review["evm_arguments"])
        modified=deepcopy(payload)
        modified["input"]["code"]=evm.code_commitment("00")
        self.assertNotIn("evm_escrow_debit",evm_review.signing_review(self.net.ledger,modified))

    @unittest.skipUnless(installed("ethereum-execution"), "install the optional pinned Prague provider")
    def test_vyper_and_compiled_c_atomic_commit_and_rollback(self):
        import json
        from base64 import b64encode
        from importlib.resources import files
        from qualification import institution_fixture as fixture
        from sovereign_compute import native

        resources = files("qualification").joinpath("prague")
        compiled = json.loads(resources.joinpath("variance-vyper.json").read_bytes())
        self.assertEqual(compiled["source_sha256"], sha256(resources.joinpath("Variance.vy").read_bytes()).hexdigest())
        wasm = resources.joinpath("variance.wasm").read_bytes()
        self.assertEqual(sha256(wasm).hexdigest(), "454837d423619ccf01685a7efee79bf358183138380ba18223196d41bf0a222f")
        actor = sample.BUYER
        genesis = deepcopy(self.genesis)
        # This disposable profile prices the gas limit up front even when a transaction reverts.
        genesis["accounts"][actor]["balance"] += 400_000
        genesis["omega_reserve"]["ceiling"] = sum(row["balance"] for row in genesis["accounts"].values())
        self.net = SealingFixture(StandardNativeLedger(genesis, self.crypto), self.seats, self.keys)
        self.transition("wasm", wasm_memory.COMPONENT, wasm_memory.dependencies(), wasm_memory.specification())
        lock = Path(evm.__file__).with_name("prague-requirements.txt").read_text()
        self.transition("evm", evm.PROFILE, digest("sovereign-prague-dependency-list-v1", lock), evm.specification())

        def execute(action, fields):
            chain = self.net.ledger
            proposal = native_sdk.proposal(chain, actor, action, fields)
            packet = fixture.signed(chain, self.keys, "compute", actor, proposal["payload"])
            self.net.include(packet)
            return self.net.ledger.state["compute"]["receipts"][transaction_id(packet)]

        wasm_created = execute("deploy", {"contract": 1, "runtime": wasm_memory.COMPONENT,
                                          "module": b64encode(wasm).decode("ascii")})
        self.assertEqual(wasm_created["status"], "committed")
        evm_created = execute("evm_create", {"value": 0, "data": compiled["create"], "gas": 60_000})
        self.assertEqual(evm_created["status"], "committed")
        address = evm_created["evm"]["address"]
        chain = self.net.ledger
        self.assertEqual(chain.state["compute"]["evm"][address]["code"], compiled["runtime"])
        code = evm.code_commitment(compiled["runtime"])
        instrument = chain.state["compute"]["contracts"]["1"]
        wasm_leg = {"contract": 1, "code": instrument["code"], "epoch": instrument["epoch"],
                    "value": 7, "dependencies": {}, "call": {"operation": 1, "args": [5,9,4], "fuel": 100}}
        self.assertEqual(native.query(chain, 1, instrument["code"], instrument["epoch"], 1, [5,9,4], 100)["result"], 16)

        def settlement(expected, observed, order):
            arguments = "".join(f"{n:064x}" for n in (expected, observed, 4))
            evm_leg = {"to": address, "code": code, "gas": 35_000, "value": 0,
                       "data": compiled["selectors"]["record(uint256,uint256,uint256)"] + arguments}
            return execute("evm_wasm_atomic", {"first": order, "evm": evm_leg, "wasm": wasm_leg})

        before = chain.state["accounts"][actor]["balance"]
        paid = settlement(5, 9, "evm")
        self.assertEqual((paid["status"], int(paid["evm"]["output"], 16)), ("committed", 16))
        self.assertEqual(self.net.ledger.state["compute"]["contracts"]["1"]["balance"], 7)
        self.assertEqual(self.net.ledger.state["accounts"][actor]["balance"], before - paid["fee"] - 7)
        accepted_world = deepcopy(self.net.ledger.state["compute"]["evm"])
        before = self.net.ledger.state["accounts"][actor]["balance"]
        rejected = settlement(9, 5, "wasm")
        self.assertEqual((rejected["status"], rejected["evm"]["outcome"]), ("reverted", "reverted"))
        self.assertEqual(self.net.ledger.state["compute"]["contracts"]["1"]["balance"], 7)
        self.assertEqual(self.net.ledger.state["accounts"][actor]["balance"], before - rejected["fee"])
        self.assertEqual(self.net.ledger.state["compute"]["evm"], accepted_world)
        read = evm.query(self.net.ledger, actor, address, code, compiled["selectors"]["variance()"])
        self.assertEqual(int(read["output"], 16), 16)
