"""Control regressions for the structural CHAINID inventory."""

import unittest

from inspect_constructor import inventory


BLOCK_CHAIN = {"nodeType": "MemberAccess", "memberName": "chainid",
               "expression": {"nodeType": "Identifier", "name": "block"}, "src": "2:13:0"}


class ConstructorInventoryTests(unittest.TestCase):
    def test_conditional_constructor_and_runtime_context_differ(self):
        ast = {"nodes": [
            {"nodeType": "FunctionDefinition", "kind": "constructor", "body": {
                "nodeType": "IfStatement", "condition": BLOCK_CHAIN,
            }},
            {"nodeType": "FunctionDefinition", "kind": "function", "name": "domain", "body": BLOCK_CHAIN},
        ]}
        constructor, runtime = inventory({"Scope.sol": ast})
        self.assertEqual(constructor["function"], "constructor")
        self.assertTrue(constructor["in_condition"])
        self.assertEqual(runtime["function"], "domain")
        self.assertFalse(runtime["in_condition"])

    def test_assembly_built_in_and_text_are_distinguished(self):
        condition = {"nodeType": "YulFunctionCall", "functionName": {"name": "chainid"}, "src": "8:9:0"}
        unrelated = {**BLOCK_CHAIN, "expression": {"nodeType": "Identifier", "name": "config"}}
        result = inventory({"Example.sol": {"nodes": [
            {"nodeType": "Literal", "value": "block.chainid"}, unrelated, condition,
        ]}})
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["form"], "assembly-chainid")


if __name__ == "__main__":
    unittest.main()
