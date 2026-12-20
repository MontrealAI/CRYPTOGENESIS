import json
from base64 import b64decode, b64encode
from cryptogenesis.submission import transaction_id
from sovereign_compute.native import engine

fixture = json.loads(fixture_text)
# Try a malformed authority-free input to prove unexpected bytecode fails closed.
try:
    engine()._code(b64encode(b"\x00asm\x01\x00\x00\x00").decode())
except RefusedModule:
    pass
else:
    raise AssertionError("admitted a module without required functions")

try:
    engine()._code(fixture["valid_unimplemented"])
except RefusedModule:
    pass
else:
    raise AssertionError("silently admitted a valid but unimplemented Wasm float instruction")
chain = StandardNativeLedger(fixture["genesis"], c)
out = []
for seal,expected in zip(fixture["seals"],fixture["rows"],strict=True):
    chain = verify_certified(chain,seal)
    item = seal["native_block"]["body"]["transactions"][0]
    cid = transaction_id(item)
    observed = dict(root=chain.state_commitment(), txid=cid, receipt=chain.state["compute"]["receipts"].get(cid),
                    contract=chain.state["compute"]["contracts"]["13"]["words"])
    assert observed == expected, (chain.height, observed, expected)
    out.append(dict(height=chain.height, root_equal=True,
                    status=observed["receipt"]["status"] if observed["receipt"] else item["body"]["kind"],
                    fuel=observed["receipt"]["fuel_used"] if observed["receipt"] else None,
                    signatures=len(seal["native_block"]["certificate"])))
json.dumps(out)
