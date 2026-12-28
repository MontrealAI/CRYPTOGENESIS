"""Wire agreement, client authority and fail-closed discovery controls."""
from pathlib import Path
import json
from subprocess import check_output
from unittest import TestCase
from unittest.mock import Mock

from .sdk import Request, discover, parse, reconcile


HERE = Path(__file__).parent
EXAMPLE = json.loads((HERE/"participant.json").read_bytes())["example"]


class Client(TestCase):
    def test_example(self):
        self.assertEqual(parse(EXAMPLE), Request(1, 0, 7))

    def test_no_signer_options(self):
        for field in ("fee", "password", "actor", "target", "journal", "runtime", "gateway"):
            with self.assertRaises(ValueError):
                parse({**EXAMPLE, field: "1"})

    def test_amounts(self):
        for amount in (True, 1, "-1", "01", str(2**64), "1.0", "1e4", " 1", "０"):
            with self.assertRaises(ValueError):
                parse({**EXAMPLE, "amount": amount})

    def test_bytes(self):
        for data in ("ff0", "FF", "0x", "00"*49152, []):
            with self.assertRaises(ValueError):
                parse({**EXAMPLE, "data": data})

    def test_padded_input_limit(self):
        from sovereign_compute import evm
        schema = json.loads((HERE/"participant.json").read_bytes())["request"]
        self.assertEqual(schema["properties"]["data"]["maxLength"], 2*48960)
        data = "ab"*48960
        valid = parse({**EXAMPLE, "data": data})
        for method in ("execute", "permits"):
            self.assertEqual(len(valid.encode(method))//2, evm.MAX_INPUT-28)
            with self.assertRaises(ValueError):
                Request(1, 0, 7, data+"ab").encode(method)
        with self.assertRaises(ValueError):
            parse({**EXAMPLE, "data": data+"ab"})
        check_output(["node", "--input-type=module", "-e", """
          import assert from 'node:assert/strict'
          import {request} from './participant.mjs'
          const input = '0x' + 'ab'.repeat(48960)
          assert.equal(request(1n,0n,7n,input).data.length, 97920)
          assert.throws(() => request(1n,0n,7n,input+'ab'), TypeError)
        """], cwd=HERE)

    def test_standard_abi(self):
        result = json.loads(check_output(["node", "--input-type=module", "-e", """
          import {request} from './participant.mjs'
          import {Interface} from 'ethers'
          const abi = new Interface(['function execute(uint256,uint256,uint256,bytes)'])
          console.log(JSON.stringify([request(1n,0n,7n),
            abi.encodeFunctionData('execute',[1,0,7,'0x1234']).slice(2)]))
        """], cwd=HERE))
        self.assertEqual(result, [EXAMPLE, Request(1, 0, 7, "1234").encode("execute")])

    def test_refuse_financial(self):
        net = Mock()
        net.describe.return_value = {"scope": "financial"}
        with self.assertRaisesRegex(ValueError, "WRONG_CHAIN"):
            discover(net, ["first"], pin="p", chain_id="c")
        net.select_gateway.assert_not_called()

    def test_switch(self):
        net = Mock()
        net.describe.return_value = {"scope": "research", "pin": "p", "chain_id": "c"}
        net.sync.side_effect = [ValueError(), {"more": True, "verified": {"height": 1}},
                                {"more": False, "verified": {"height": 2, "chain_id": "c"}}]
        self.assertEqual(discover(net, ["a", "b"], pin="p", chain_id="c")["origin"], "b")

    def test_pending(self):
        history = Mock()
        history.ledger.return_value.chain_id = "x"
        history.receipt.return_value = None
        self.assertEqual(reconcile(history, "x", "0"*64)["status"], "unconfirmed")
