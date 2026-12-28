"""Qualify a populated TEST transition and a separate keyless replay."""
from argparse import ArgumentParser
import json
from pathlib import Path
from subprocess import check_output

from cryptogenesis import evolution_constitution, evolution_registry as registry, ledger, sdk, wallet
from cryptogenesis.codec import digest
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.prague.erc1155.native_port import NativeCampaign, StandardCrypto, out
from sovereign_compute import evm, forks, native_sdk, prague, prague_client
from sovereign_compute.ethereum_intent import require

OWNER = "sponsor-0"
# Return the gas cost of BALANCE(COINBASE), excluding surrounding opcodes.
WARM_PROBE = "5a41315a905090036004900360005260206000f3"
CLZ = "60011e60005260206000f3"


def transition(campaign, name):
    chain = campaign.chain
    prior = registry.predecessor(chain._state[registry.FIELD]["active"], "evm")
    descriptor = registry.descriptor(name, campaign.plan["base"], forks.dependencies(),
                                     forks.specification(name), campaign.authorization)
    terms = {"component": "evm", "successor": descriptor, "previous": digest("evolution-capability-v1", prior),
             "constitution": evolution_constitution.pin(), "parent": chain.tip,
             "state_root": chain.state_commitment(), "height": chain.height + 1}
    body = chain.transaction(registry.KIND, "governance", terms, valid_for=1)
    approvals = {k: wallet.sign_message(chain.crypto, campaign.keys[k], ledger.tx_message(body))
                 for k in sorted(campaign.genesis["governors"])[:chain.quorum]}
    proof = wallet.sign_message(chain.crypto, campaign.reviewers["evm"], ledger.proof_message(body))
    return ledger.envelope(body, approvals=approvals, proof=proof)


def refuse(chain, packet):
    try:
        chain.prepare_block([packet])
    except ledger.LedgerError:
        return
    raise ValueError("invalid transition or transaction accepted")


def transact(campaign, code, address=None):
    if address is None:
        size = f"{len(code)//2:02x}"
        action = "evm_create"
        msg = {"data": "60"+size+"600c60003960"+size+"6000f3"+code}
    else:
        action = "evm_call"
        msg = {"to": address, "code": evm.code_commitment(code), "data": ""}
    packet = campaign.sign(OWNER, action, dict(msg, value=0, gas=200000))
    campaign.include(packet)
    return campaign.chain.state["compute"]["receipts"][transaction_id(packet)]["evm"]


def produce(root, library, source):
    plan = {"native_actor_roles": {"owner": OWNER}, "base": source}
    c = NativeCampaign(root, plan, digest("test-fork-evidence-v1", [source, WARM_PROBE, CLZ]),
                       StandardCrypto(memory_library=library))
    c.activate(evm.PROFILE, evm.specification())
    c.activate(prague.PROFILE, prague.specification())
    warm = transact(c, WARM_PROBE)["address"]
    clz = transact(c, CLZ)["address"]
    require(int(transact(c, WARM_PROBE, warm)["output"], 16) == 2600, "wrong predecessor")
    refuse(c.chain, transition(c, forks.OSAKA))
    for name in forks.PROFILES:
        stale = c.sign(OWNER, "evm_call", {"to":warm, "code":evm.code_commitment(WARM_PROBE),
                                          "value":0, "data":"", "gas":200000})
        packet = transition(c, name)
        refuse(c.chain, dict(packet, approvals={}))
        refuse(c.chain, dict(packet, proof={}))
        c.include(packet)
        refuse(c.chain, packet)
        refuse(c.chain, stale)
        require(c.chain.compute_config()["evm"] == name, "wrong successor")
        require(int(transact(c, WARM_PROBE, warm)["output"], 16) == 100, "cold beneficiary")
        result = transact(c, CLZ, clz)
        if name == forks.WARM:
            require(result["outcome"] == "reverted", "CLZ activated early")
        else:
            require(int(result["output"], 16) == 255, "CLZ unavailable")
    out(root/"pin.json", state_head(c.chain))


def verify(root, pin):
    genesis = json.loads((root/"genesis.json").read_bytes())
    require("financial_authority" not in genesis and pin["height"] == 11, "wrong TEST history")
    seals = seal_reader(root/"seals")
    history = NativeHistory(genesis, pin["chain_id"], seals)
    supply = sdk.native_supply(history.ledger)["total"]
    rows = []
    addresses = {}
    try:
        for n in range(1,12):
            block = seals(n)["native_block"]["body"]
            packet, = block["transactions"]
            chain, _ = history.advance(n, ledger.block_id(block))
            require(sdk.native_supply(chain)["total"] == supply, "supply changed")
            expected = evm.PROFILE if n == 1 else prague.PROFILE if n < 6 else forks.WARM if n < 9 else forks.OSAKA
            require(chain.compute_config()["evm"] == expected, "different activation")
            key = transaction_id(packet)
            row = dict(height=n, profile=expected, id=key, block=chain.tip)
            if n not in (1,2,6,9):
                body = packet["body"]
                require(body["actor"] == OWNER and body["payload"]["input"]["runtime"] == expected,
                        "wrong signer or profile")
                receipt = chain.state["compute"]["receipts"][key]
                result = receipt["evm"]
                row.update(receipt=receipt)
                require(result["outcome"] == ("reverted" if n == 8 else "success"), "wrong outcome")
                if n in (3,4):
                    addresses[n] = result["address"]
                else:
                    require(result["address"] == addresses[4 if n in (8,11) else 3], "address changed")
                    if n != 8:
                        require(int(result["output"],16) == {5:2600,7:100,10:100,11:255}[n], "wrong return")
            rows.append(row)
        require(state_head(chain) == pin, "unexpected head")
        for n,code in ((3,WARM_PROBE),(4,CLZ)):
            value = prague_client.query(chain, OWNER, addresses[n], evm.code_commitment(code), "")
            require(int(value["output"],16) == (100 if n==3 else 255), "wrong final query")
        return dict(scope="one operator, disposable TEST",head=pin,records=rows,supply=supply)
    finally:
        history.close()


if __name__ == "__main__":
    cli = ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--pin",type=Path)
    cli.add_argument("--library",default="/lib/x86_64-linux-gnu/libcrypto.so.3")
    args = cli.parse_args()
    if args.pin:
        print(json.dumps(verify(args.root, json.loads(args.pin.read_bytes())),indent=2))
    else:
        produce(args.root, args.library, check_output(["git","rev-parse","HEAD"],text=True).strip())
