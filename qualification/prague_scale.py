"""Certify Prague state expansion through a live governed runtime transition."""

from argparse import ArgumentParser
from pathlib import Path
from subprocess import check_output

from cryptogenesis import application_storage as storage
from cryptogenesis import evolution_archive, evolution_constitution, evolution_registry as registry, evolution_transitions
from cryptogenesis import ledger, native_accounts, sdk, state_pages, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.universal_compute import AUTHOR, BENEFICIARY, GAS, alias, encode
from qualification.wallet_journey import SealingFixture
from sovereign_compute import batch_campaign, evm, native, native_sdk, omega_campaign, prague, prague_rpc


HERE = Path(__file__).resolve().parent
JOB = "verification-0"
FUNDS = 29
SIZE = 28


def reservation(records):
    return {"pages": records + 1, "reserved_bytes": records * state_pages.EVM_RECORD_RESERVE
            + state_pages.RECORD_RESERVES["jobs"]}


def escrow_abi():
    return wallet.read_json(HERE / "prague/contracts.json")["artifacts"]["NativeEscrow"]


def check(condition, message):
    if not condition:
        raise ValueError(message)


def certify(destination, backend=None):
    revision = check_output(["git", "-C", str(HERE), "rev-parse", "HEAD"], text=True).strip()
    abi = escrow_abi()
    crypto, seats, keys, genesis = batch_campaign.material(backend)
    omega_campaign.policies(genesis)
    genesis["accounts"][AUTHOR]["balance"] = 80_000_000
    genesis["native_compute"]["storage"] = reservation(evm.MAX_ACCOUNTS)
    implementations = registry.BASE | {storage.COMPONENT: storage.GENESIS}
    reviewers = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for name in implementations}
    evidence = digest("prague-sparse-qualification-v1", prague.specification())
    genesis[registry.FIELD] = {"constitution": evolution_constitution.pin(), "history": evolution_archive.PROFILE,
        "active": {name: registry.descriptor(implementation, revision, evidence, evidence, evidence)
                   for name, implementation in implementations.items()},
        "reviewers": {name: ledger.make_policy(pair.values()) for name, pair in reviewers.items()}}
    fixture = SealingFixture(StandardNativeLedger(genesis, crypto), seats, keys)
    supply = sdk.native_supply(fixture.ledger)["total"]
    (destination / "seals").mkdir(parents=True, exist_ok=False)
    wallet.write_json(destination / "genesis.json", genesis)
    controls = {}

    def refusal(label, operation):
        try:
            operation()
        except ledger.LedgerError as error:
            controls[label] = str(error)
        else:
            raise ValueError("expected refusal for " + label)

    def include(packet):
        fixture.include(packet)
        chain = fixture.ledger
        wallet.write_json(destination / f"seals/{chain.height:08d}.json", fixture.seals.pop())
        check(sdk.native_supply(chain)["total"] == supply, "Prague campaign changed native supply")
        return chain

    def govern(component, implementation, spec, dependencies=evidence, limits=None):
        chain = fixture.ledger
        prior = registry.predecessor(chain._state[registry.FIELD]["active"], component)
        successor = registry.descriptor(implementation, revision, dependencies, spec, evidence, reservation=limits)
        motion = chain.transaction(registry.KIND, "governance", {
            "component": component, "previous": digest("evolution-capability-v1", prior), "successor": successor,
            "constitution": evolution_constitution.pin(), "parent": chain.tip,
            "state_root": chain.state_commitment(), "height": chain.height + 1}, valid_for=1)
        approvals = {name: wallet.sign_message(crypto, keys[name], ledger.tx_message(motion))
                     for name in sorted(genesis["governors"])[:chain.quorum]}
        domain = registry.authority(component)
        signature = wallet.sign_message(crypto, reviewers[domain], ledger.proof_message(motion))
        if implementation == prague.PROFILE:
            wrong = wallet.sign_message(crypto, reviewers["wasm"], ledger.proof_message(motion))
            refusal("foreign runtime reviewer", lambda: chain.prepare_block([
                ledger.envelope(motion, approvals=approvals, proof=wrong)]))
            minority = dict(list(approvals.items())[:-1])
            refusal("insufficient governor quorum", lambda: chain.prepare_block([
                ledger.envelope(motion, approvals=minority, proof=signature)]))
        return include(ledger.envelope(motion, approvals=approvals, proof=signature))

    def signed(action, inputs, actor=AUTHOR, valid_for=1):
        chain = fixture.ledger
        proposal = native_sdk.proposal(chain, actor, action, inputs)
        body = chain.transaction("compute", actor, proposal["payload"], valid_for=valid_for)
        return ledger.envelope(body, wallet.sign_message(crypto, keys[actor], ledger.tx_message(body)))

    def execute(action, inputs, *, actor=AUTHOR, status="committed"):
        before = fixture.ledger
        packet = signed(action, inputs, actor)
        after = include(packet)
        row = after._state["compute"]["receipts"][transaction_id(packet)]
        check(row["status"] == status, f"unexpected Prague campaign outcome for {action}: {row}")
        if status == "reverted":
            check(after._state["compute"]["evm"] == before._state["compute"]["evm"], "failed call changed Prague state")
            old, new = before._state["accounts"][actor], after._state["accounts"][actor]
            check(new["nonce"] == old["nonce"] + 1 and new["balance"] == old["balance"] - row["fee"],
                  "failed call violated the native fee or nonce rule")
        return row

    creation = {"data": abi["create"], "gas": GAS, "value": 0}

    def call(address, function, *args, value=0, gas=GAS, **options):
        return execute("evm_call", {"to": address, "code": evm.code_commitment(abi["runtime"]),
                                   "data": encode(abi, function, *args), "gas": gas, "value": value}, **options)

    def job(phase):
        actor, inputs = batch_campaign.commands(phase, 0, genesis)
        execute(phase, inputs, actor=actor)

    govern("consensus", evolution_transitions.CONSENSUS_V2, evolution_transitions.specification("consensus"))
    limits = {"accounts": 65_536}
    govern(native_accounts.COMPONENT, native_accounts.IMPLEMENTATION, native_accounts.specification(limits), limits=limits)
    govern("evm", evm.PROFILE, evm.specification(), prague.dependencies())
    job("job_commission")
    vault = execute("evm_create", creation)["evm"]["address"]
    call(vault, "fund()", value=FUNDS)
    for _ in range(evm.MAX_ACCOUNTS - 1):
        execute("evm_create", creation)
    execute("evm_create", creation, status="reverted")
    before = state_head(fixture.ledger)
    stale = signed("evm_create", creation, valid_for=3)
    activated = govern("evm", prague.PROFILE, prague.specification(), prague.dependencies())
    refusal("predecessor intent crossing activation", lambda: activated.prepare_block([stale]))
    execute("evm_create", creation, status="reverted")
    expanded_limits = {"profile": storage.PROFILE, **reservation(SIZE)}
    expanded = govern(storage.COMPONENT, storage.GOVERNED, storage.specification(expanded_limits), limits=expanded_limits)
    for _ in range(SIZE - evm.MAX_ACCOUNTS):
        last = execute("evm_create", creation)["evm"]["address"]
    execute("evm_create", creation, status="reverted")
    call(vault, "withdraw(address,uint256)", int(alias(fixture.ledger, BENEFICIARY), 16), FUNDS, gas=2, status="reverted")
    call(vault, "withdraw(address,uint256)", int(alias(fixture.ledger, BENEFICIARY), 16), FUNDS)
    paid = state_head(fixture.ledger)
    for phase in batch_campaign.PHASES[1:]:
        job(phase)
    head = state_head(fixture.ledger)
    wallet.write_json(destination / "head.json", head)
    wallet.write_json(destination / "checkpoints.json", {
        "before": before, "activated": state_head(activated), "expanded": state_head(expanded), "paid": paid,
        "vault": vault, "last": last})
    wallet.write_json(destination / "controls.json", controls)
    for label, section, name in (("vault", "evm", vault), ("last", "evm", last), ("job", "jobs", JOB)):
        wallet.write_json(destination / f"{label}-proof.json", native_sdk.record_proof(fixture.ledger, section, name))
    (destination / "source.txt").write_text(revision + "\n", encoding="ascii")
    return head


def verify(directory, head, backend=None):
    check(1 <= head["height"] <= 80, "Prague history exceeds this campaign's bounded verifier")
    evidence = wallet.read_json(directory / "checkpoints.json")
    history = NativeHistory(wallet.read_json(directory / "genesis.json"), head["chain_id"],
                            seal_reader(directory / "seals"), retain_blocks=False, backend=backend)
    initial_supply = sdk.native_supply(history.ledger)["total"]
    adverse = []

    def advance(pin):
        # Each replayed intermediate tip must also be an ancestor of the separately retained head.
        for height in range(history.ledger.height + 1, pin["height"] + 1):
            seal = history.read_seal(height)["native_block"]
            chain, _ = history.advance(height, ledger.block_id(seal["body"]))
            check(sdk.native_supply(chain)["total"] == initial_supply, f"native supply diverged at height {height}")
            item, = seal["body"]["transactions"]
            if item["body"]["kind"] == "compute":
                receipt = chain._state["compute"]["receipts"][transaction_id(item)]
                if receipt["status"] == "reverted":
                    adverse.append({"height": height, "action": receipt["action"], "fee": receipt["fee"]})
        check(state_head(history.ledger) == pin, "history differs from the declared checkpoint")
        return history.ledger

    before = advance(evidence["before"])
    active = advance(evidence["activated"])
    expanded = advance(evidence["expanded"])
    vault = evidence["vault"]
    check(before.compute_config()["evm"] == evm.PROFILE and active.compute_config()["evm"] == prague.PROFILE,
          "missing admitted Prague version transition")
    check(before._state["compute"] == active._state["compute"]
          and before.state["accounts"] == active.state["accounts"], "admission altered existing application state or ownership")
    check(len(active._state["compute"]["evm"]) == evm.MAX_ACCOUNTS
          and active._state["compute"]["evm"][vault]["balance"] == FUNDS
          and active._state["compute"]["jobs"][JOB]["escrow"] == batch_campaign.REWARD,
          "predecessor custody or funded obligation did not survive admission")
    check(expanded.compute_config()["storage"] == {"profile": storage.PROFILE, **reservation(SIZE)}
          and expanded._state["compute"]["evm"] == active._state["compute"]["evm"], "application reservation did not preserve code and custody")
    paid = advance(evidence["paid"])
    check(paid._state["accounts"][BENEFICIARY]["balance"] == expanded._state["accounts"][BENEFICIARY]["balance"] + FUNDS,
          "earlier Prague escrow did not credit the exact native alias")
    final = advance(head)
    native.validate_snapshot(final, final._state, final.height)
    check(len(final._state["compute"]["evm"]) == SIZE and final._state["compute"]["jobs"][JOB]["status"] == "settled",
          "terminal state did not preserve the expanded world and settle the funded job")
    root = final.state_commitment()
    for label, section, name in (("vault", "evm", vault), ("last", "evm", evidence["last"]), ("job", "jobs", JOB)):
        proof = wallet.read_json(directory / f"{label}-proof.json")
        check(native_sdk.verify_record_proof(proof, root, section, name) == final._state["compute"][section][name],
              "portable application proof differed from cold replay")
    actor = "0x" + alias(final, AUTHOR)
    data = "0x" + encode(escrow_abi(), "deposits(address)", int(actor, 16))
    rpc = prague_rpc.CheckpointView(final)
    method = {"jsonrpc": "2.0", "id": 1, "method": "eth_call", "params": [
        {"from": actor, "to": "0x" + vault, "data": data}, "latest"]}
    check(rpc.dispatch(canonical(method)).get("result") == "0x" + "00" * 32, "static RPC did not verify settled escrow")
    check(len(adverse) == 4 and [row["action"] for row in adverse] == ["evm_create"] * 3 + ["evm_call"],
          "certified capacity and gas failure controls differed")
    return {"schema": "sovereign.prague-governed-expansion.v1", "head": head,
            "predecessor": evm.PROFILE, "successor": prague.PROFILE,
            "predecessor_records": evm.MAX_ACCOUNTS, "successor_records": SIZE,
            "signed_application_reservation": final.compute_config()["storage"], "maximum_message_records": prague.MAX_RECORDS,
            "native_units_paid": FUNDS, "compute_job_units_settled": batch_campaign.REWARD,
            "native_supply": initial_supply, "verified_application_proofs": 3, "adverse_receipts": adverse}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("certify", "verify"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--head", type=Path)
    parser.add_argument("--libcrypto", type=Path)
    args = parser.parse_args()
    backend = StandardCrypto(memory_library=str(args.libcrypto)) if args.libcrypto else None
    if args.mode == "certify":
        result = certify(args.directory, backend)
    else:
        if args.head is None:
            parser.error("verification requires a separately retained --head")
        result = verify(args.directory, wallet.read_json(args.head), backend)
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
