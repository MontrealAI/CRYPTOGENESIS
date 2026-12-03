"""Export selective native account and Job witnesses and verify them from externally selected wave heads."""

from argparse import ArgumentParser
from pathlib import Path
from time import perf_counter_ns, process_time_ns

from cryptogenesis import evolution_transitions, ledger, sdk, state_pages, wallet
from cryptogenesis.codec import canonical
from qualification import direct_round, native_account_expansion, stellar_state_waves
from qualification.checkpoint_sync import page_name, state_head
from qualification.unified_rules import StandardNativeLedger
from qualification.unified_network import StandardCrypto
from sovereign_compute import batch_campaign as jobs, native_sdk


SCHEMA = "stellar.native-state-wave-selective.v1"


class Witnesses:
    def __init__(self, output, targets):
        self.output, self.targets = output, targets
        self.heads = {}

    def observe(self, chain, seal):
        count = len(chain._state["accounts"])
        (tx,) = seal["native_block"]["body"]["transactions"]
        body = tx["body"]
        label = None
        if count in self.targets and str(count) not in self.heads:
            label = str(count)
        elif body["kind"] == "compute" and body["payload"]["action"] in ("job_accept", "job_settle"):
            label = {"job_accept": "accepted", "job_settle": "paid"}[body["payload"]["action"]]
        if label is None:
            return
        latest = f"member-{count - len(chain.genesis['accounts']):07d}"
        proof = {
            "schema": SCHEMA,
            "label": label,
            "head": state_head(chain),
            "count": count,
            "accounts": {
                k: sdk.balance_proof(chain, k) for k in ("member-0000001", latest, "worker-0", "collector")
            },
            "job": native_sdk.record_proof(chain, "jobs", "verification-0"),
            "seal": seal,
        }
        wallet.write_json(self.output / (label + ".json"), proof)
        self.heads[label] = proof["head"]

    def finish(self, terminal):
        require(
            self.heads.get("paid") == terminal and len(self.heads) == 5,
            "selective capture misses the pinned settlement",
        )
        return self.heads


def require(result, error):
    if not result:
        raise ValueError(error)


def export(directory, terminal, output, targets, backend):
    output.mkdir()
    witnesses = Witnesses(output, targets)
    native_account_expansion.verify(directory, terminal, backend=backend, observe=witnesses.observe)
    return witnesses.finish(terminal)


def inspect(directory, pinned, targets, backend):
    labels = [*(str(t) for t in targets), "accepted", "paid"]
    require(set(pinned) == set(labels), "select five independent wave and settlement checkpoints")
    results = {}
    initial = None
    for label in labels:
        data = wallet.read_json(directory / (label + ".json"))
        head = pinned[label]
        require(
            data["schema"] == SCHEMA and data["label"] == label and data["head"] == head,
            "witness differs from its selected head",
        )
        count = data["count"]
        require(count == (int(label) if label.isdigit() else targets[-1]), "different cohort count")
        newest = f"member-{count - 14:07d}"
        require(
            set(data["accounts"]) == {"worker-0", "member-0000001", newest, "collector"},
            "wrong owner proof set",
        )
        values = {}
        for who, proof in data["accounts"].items():
            values[who] = int(
                sdk.verify_balance_proof(
                    proof,
                    chain_id=head["chain_id"],
                    height=head["height"],
                    tip=head["block_id"],
                    state_root=head["state_root"],
                    account=who,
                )
            )
            require(
                proof["record"]["manifest"]["count"] == count, "authenticated snapshot account count differs"
            )
        job = native_sdk.verify_record_proof(data["job"], head["state_root"], "jobs", "verification-0")
        manifest = data["job"]["manifest"]
        require(manifest["count"] == count, "Job proof refers to a different account count")
        metadata = manifest["metadata"]
        seal = data["seal"]
        block = seal["native_block"]
        body = block["body"]
        require(
            seal["format"] == direct_round.FORMAT
            and ledger.block_id(body) == head["block_id"]
            and body["chain_id"] == head["chain_id"]
            and body["state_root"] == head["state_root"]
            and body["height"] == head["height"],
            "selected native certificate does not commit this state",
        )
        (tx,) = body["transactions"]
        intent = tx["body"]
        if label.isdigit():
            batch = intent["payload"]["accounts"]
            require(
                intent["kind"] == "sponsor_accounts"
                and intent["actor"] == "sponsor-0"
                and 1 <= len(batch) <= 7
                and batch[-1]["account"] == newest
                and batch[-1]["amount"] == 5,
                "cohort boundary does not contain its newest funded native admission",
            )
        else:
            action, actor = ("job_accept", "sponsor-0") if label == "accepted" else ("job_settle", "worker-0")
            require(
                intent["kind"] == "compute"
                and intent["actor"] == actor
                and intent["payload"]["action"] == action
                and intent["payload"]["input"]["job"] == "verification-0",
                "selected native transaction does not authorize the expected Job action",
            )
            if label == "paid":
                require(
                    body["parent_hash"] == pinned["accepted"]["block_id"],
                    "native settlement does not directly extend the selected accepted Job",
                )
        roster = metadata["validators"]
        votes = block["certificate"]
        require(
            len(roster) == 4
            and len(votes) >= 3
            and set(votes).issubset(roster)
            and evolution_transitions.proposer(metadata, head["height"]) in votes
            and evolution_transitions.uses(metadata, "consensus", evolution_transitions.CONSENSUS_V2),
            "selected certificate lacks the enrolled proposer and governor-approved native quorum",
        )
        statement = evolution_transitions.direct_message(metadata, body)
        for who, sigs in votes.items():
            policy = roster[who]
            require(
                set(sigs) == set(policy["keys"]) == set(ledger.PQ_ONLY_ALGORITHMS)
                and policy["threshold"] == 2
                and all(backend.verify(k, policy["keys"][k], sigs[k], statement) for k in sigs),
                "invalid native validator vote",
            )
        disposition = "open" if label.isdigit() else ("accepted" if label == "accepted" else "settled")
        require(
            job["status"] == disposition
            and job["sponsor"] == "sponsor-0"
            and job["worker"] == "worker-0"
            and job["amount"] == jobs.REWARD
            and job["escrow"] == (0 if label == "paid" else jobs.REWARD)
            and values["member-0000001"] == 5
            and values[newest] == (5 if label.isdigit() else 1),
            "funded holder or obligation differs from the selected stage",
        )
        if initial is None:
            initial = head["chain_id"]
        require(head["chain_id"] == initial, "witnesses cross native lineages")
        results[label] = {
            "count": count,
            "height": head["height"],
            "balances": values,
            "job_status": job["status"],
            "job_escrow": job["escrow"],
            "validators": sorted(votes),
        }
    before, after = results["accepted"]["balances"], results["paid"]["balances"]
    last = wallet.read_json(directory / "paid.json")["seal"]["native_block"]["body"]["transactions"][0][
        "body"
    ]
    net = after["worker-0"] - before["worker-0"]
    fee = after["collector"] - before["collector"]
    require(
        last["kind"] == "compute"
        and last["actor"] == "worker-0"
        and last["payload"]["action"] == "job_settle"
        and last["payload"]["fee"] == fee == 3
        and net + fee == jobs.REWARD
        and pinned["paid"]["height"] == pinned["accepted"]["height"] + 1,
        "last native settlement did not preserve the worker payout and collector fee",
    )
    return {
        "schema": SCHEMA,
        "heads": pinned,
        "selected": results,
        "native_payout": net + fee,
        "worker_settlement_net": net,
        "settlement_fee": fee,
        "scope": "Selective native state, membership and quorum verification from externally selected heads. Full history replay verifies prefix execution and supply.",
    }


def restore(directory, head, backend):
    started, cpu = perf_counter_ns(), process_time_ns()
    genesis = wallet.read_json(directory / "genesis.json")
    chain = StandardNativeLedger(genesis, backend)
    root = directory / "snapshot"
    checkpoint = wallet.read_json(root / "manifest.json")
    require(
        chain.chain_id == head["chain_id"]
        and checkpoint["head"] == head
        and state_pages.root(checkpoint["index"]) == head["state_root"],
        "snapshot differs from selected native checkpoint",
    )
    requests, read_bytes = {}, 0

    def fetch(commitment):
        nonlocal read_bytes
        page = root / "pages" / page_name(commitment)
        value = wallet.read_json(page)
        length = page.stat().st_size
        requests[commitment] = length
        read_bytes += length
        return value

    state = state_pages.restore(checkpoint["index"], fetch)
    require(
        chain.state_commitment(state) == head["state_root"], "restored native state differs from pinned root"
    )
    accounts = state["accounts"]
    enrolled = len(accounts) - len(genesis["accounts"])
    last = f"member-{enrolled:07d}"
    signing_keys = set()
    balances = {}
    nonces = {}
    for number in range(1, enrolled + 1):
        name = f"member-{number:07d}"
        row = accounts[name]
        keys = row["policy"]["keys"]
        require(
            row["policy"]["threshold"] == 2
            and set(keys) == set(ledger.PQ_ONLY_ALGORITHMS)
            and row["balance"] == (1 if name == last else 5)
            and row["nonce"] == (1 if name == last else 0),
            "restored individually admitted holder differs from its funded state",
        )
        signing_keys.update(keys.values())
        balances[str(row["balance"])] = balances.get(str(row["balance"]), 0) + 1
        nonces[str(row["nonce"])] = nonces.get(str(row["nonce"]), 0) + 1
    require(len(signing_keys) == 2 * enrolled, "restored enrollment credentials are reused across owners")
    compute = state["compute"]
    custody = {
        "accounts": accounts.supply,
        "jobs": sum(job["escrow"] for job in compute["jobs"].values()),
        "contracts": sum(item["balance"] for item in compute["contracts"].values()),
        "evm": sum(item["balance"] for item in compute.get("evm", {}).values()),
    }
    require(
        sum(custody.values()) == sum(v["balance"] for v in genesis["accounts"].values()),
        "snapshot supply differs from genesis",
    )
    return {
        "schema": "stellar.native-state-wave-snapshot.v1",
        "head": head,
        "accounts": len(accounts),
        "funded_owners": {
            "count": enrolled,
            "distinct_signing_public_keys": len(signing_keys),
            "balance_histogram": balances,
            "nonce_histogram": nonces,
        },
        "custody": custody,
        "read_object_bytes": read_bytes,
        "distinct_pages": len(requests),
        "distinct_page_bytes": sum(requests.values()),
        "manifest_bytes": (root / "manifest.json").stat().st_size,
        "terminal_job": compute["jobs"]["verification-0"]["status"],
        "wall_ns": perf_counter_ns() - started,
        "cpu_ns": process_time_ns() - cpu,
        "scope": "Fresh keyless process, externally selected final root, local filesystem potentially cached; no signer restored.",
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("export", "verify", "restore"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--pins", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--libcrypto", required=True, type=Path)
    parser.add_argument("--small", action="store_true")
    args = parser.parse_args()
    plan = wallet.read_json(stellar_state_waves.PLAN)
    targets = tuple(plan["small_rehearsal" if args.small else "cohorts"])
    backend = StandardCrypto(memory_library=str(args.libcrypto))
    heads = wallet.read_json(args.pins)
    if args.action == "restore":
        result = restore(args.directory, heads, backend)
    elif args.action == "verify":
        result = inspect(args.directory, heads, targets, backend)
    else:
        if args.output is None:
            parser.error("select a new --output directory")
        result = export(args.directory, heads, args.output, targets, backend)
    print(canonical(result).decode())


if __name__ == "__main__":
    main()
