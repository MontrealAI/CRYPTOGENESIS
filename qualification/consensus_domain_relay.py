"""Settle a prefunded native TEST Job after verifying a remote certified Job."""

from argparse import ArgumentParser
from contextlib import ExitStack, closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical, digest
from sovereign_compute import batch_campaign as jobs

from .consensus_domain_lab import DOMAINS, bind, intent, state
from .consensus_scale_ramp import checkpoint, source_identity
from .live_admission import submit
from .live_admission_campaign import LiveNetwork
from .native_history import NativeHistory, seal_reader
from .validation_transcendence import elapsed_ms, require


JOB = "verification-0"
CANCELLED = "verification-1"
ORIGIN, DESTINATION = DOMAINS


def terms(chains):
    return {"schema": "sovereign.test-certified-job-relay.v1",
            "origin": chains[ORIGIN], "destination": chains[DESTINATION],
            "origin_job": JOB, "destination_job": JOB,
            "destination_spec": jobs.SPEC, "destination_amount": jobs.REWARD}


def open_history(directory, head):
    genesis = wallet.read_json(directory / "genesis.json")
    reader = seal_reader(directory / "seals")
    with closing(NativeHistory(genesis, head["chain_id"], reader)) as native:
        chain, blocks = native.advance(head["height"], head["tip"])
    require(checkpoint(chain) == head, "relay history differs from the pinned head")
    supply = sum(account["balance"] for account in genesis["accounts"].values())
    balance = relay_state(chain)
    require(balance["accounts"] + balance["escrow"] == supply, "native TEST supply changed")
    return chain, blocks


def remote_receipt(directory, head, agreed):
    require(head["chain_id"] == agreed["destination"] != agreed["origin"], "wrong destination chain")
    chain, blocks = open_history(directory, head)
    job = chain._state.get("compute", {}).get("jobs", {}).get(agreed["destination_job"])
    require(job is not None and job["status"] == "settled" and job["escrow"] == 0,
            "destination Job has no certified settlement")
    require(job["spec"] == agreed["destination_spec"] and job["amount"] == agreed["destination_amount"],
            "destination Job terms differ from the committed acceptance policy")
    settlement = blocks[-1]["body"]["transactions"]
    require(len(settlement) == 1 and settlement[0]["body"]["kind"] == "compute", "pinned block is not the Job settlement")
    payload = settlement[0]["body"]["payload"]
    # The native ledger also places its logically separate execution fee in the signed payload.
    require(payload["action"] == "job_settle" and payload["input"] == {"job": agreed["destination_job"]},
            "pinned block is not the Job settlement")
    return {"head": head, "evidence": digest("test-job-relay-outcome-v1", {"terms": agreed, "head": head}),
            "verdict": digest("test-job-relay-review-v1", {"terms": agreed, "head": head,
                                                         "destination_evidence": job["evidence"]})}


def origin_intent(chain, keys, phase, agreed, receipt=None):
    actor, inputs = jobs.commands(phase, 0, chain.genesis)
    if "spec" in inputs:
        inputs["spec"] = digest("test-job-relay-terms-v1", agreed)
    for key in ("evidence", "verdict"):
        if key in inputs:
            require(receipt is not None, "origin approval requires a verified destination receipt")
            inputs[key] = receipt[key]
    return signed_intent(chain, keys, actor, phase, inputs)


def signed_intent(chain, keys, actor, phase, inputs):
    body = chain.transaction("compute", actor, {"action": phase, "input": inputs})
    return ledger.envelope(body, wallet.sign_message(chain.crypto, keys[actor], ledger.tx_message(body)))


def relay_state(chain):
    balance = state(chain)
    jobs_state = chain._state.get("compute", {}).get("jobs", {})
    return {**balance, "escrow": sum(job["escrow"] for job in jobs_state.values()),
            "cancelled_status": jobs_state.get(CANCELLED, {}).get("status")}


def certified(network, seats, envelope, output, trace, scope, started):
    response = submit(network.root / seats[0], envelope, standard=True)
    require(response.get("accepted") is True, f"relay intake refused: {response}")
    index = network.ledger.height + 1
    seal = network.collect(index, seats)
    require(seal["native_block"]["body"]["transactions"] == [envelope], "unexpected certified relay transaction")
    wallet.write_json(output / "seals" / f"{index:08}.json", seal)
    balance = relay_state(network.ledger)
    supply = sum(account["balance"] for account in network.genesis["accounts"].values())
    require(balance["accounts"] + balance["escrow"] == supply, "native TEST supply changed")
    trace.append({"domain": scope, "height": index, "phase": envelope["body"]["payload"]["action"],
                  "at_ms": elapsed_ms(started), **balance})


def refused(command, reason):
    try:
        command()
    except ledger.LedgerError as exc:
        require(reason in str(exc), f"unexpected relay refusal: {exc}")
        return str(exc)
    raise ledger.LedgerError("invalid relay receipt passed the qualification control")


def run(output):
    source, tree = source_identity()
    output.mkdir(mode=0o700)
    material = {}
    for name in DOMAINS:
        crypto, seats, keys, base = jobs.material()
        chain = bind(name, crypto, base)
        material[name] = chain, seats, keys
        wallet.write_json(output / name / "genesis.json", chain.genesis)
    agreed = terms({name: chain.chain_id for name, (chain, _, _) in material.items()})
    wallet.write_json(output / "terms.json", agreed)
    with TemporaryDirectory(prefix="test-job-relay-", dir=output.parent) as folder, ExitStack() as session:
        peers = {}
        for name, (chain, seats, keys) in material.items():
            net = session.enter_context(LiveNetwork(Path(folder) / name, chain, {seat: keys[seat] for seat in seats},
                                                    tls=True, governed=True))
            net.start(seats)
            peers[name] = net
        process_ids = {proc.pid for net in peers.values() for proc in net.members.values()}
        require(len(process_ids) == 8, "expected separate native peers for both relay domains")
        start = monotonic()
        trace = []

        def execute(name, envelope):
            _, seats, _ = material[name]
            certified(peers[name], seats, envelope, output / name, trace, name, start)

        origin = peers[ORIGIN]
        _, origin_seats, origin_keys = material[ORIGIN]
        _, _, remote_keys = material[DESTINATION]
        remote = peers[DESTINATION]
        execute(ORIGIN, origin_intent(origin.ledger, origin_keys, "job_commission", agreed))
        premature = submit(origin.root / origin_seats[0],
                           origin_intent(origin.ledger, origin_keys, "job_settle", agreed), standard=True)
        require(premature.get("accepted") is False, "prefunded origin Job settled without accepted work")

        execute(DESTINATION, intent(remote.ledger, remote_keys, "job_commission"))
        pending_head = checkpoint(remote.ledger)
        pending = refused(lambda: remote_receipt(output / DESTINATION, pending_head, agreed), "no certified settlement")
        wrong_chain = refused(lambda: remote_receipt(output / DESTINATION, checkpoint(origin.ledger), agreed),
                              "wrong destination chain")
        for phase in jobs.PHASES[1:]:
            execute(DESTINATION, intent(remote.ledger, remote_keys, phase))

        result = remote_receipt(output / DESTINATION, checkpoint(remote.ledger), agreed)
        require(state(origin.ledger)["escrow"] == jobs.REWARD, "origin did not retain the agreed prefunding")
        wallet.write_json(output / "retained-destination-receipt.json", result)
        held = checkpoint(origin.ledger)
        stopped = origin.stop(origin_seats[0])
        origin.start((origin_seats[0],))
        restored = origin.members[origin_seats[0]].pid
        require(restored != stopped and origin.status(origin_seats[0], held["height"])["tip"] == held["tip"],
                "origin intake restart changed its prefunded checkpoint")
        require(wallet.read_json(output / "retained-destination-receipt.json") == result
                == remote_receipt(output / DESTINATION, checkpoint(remote.ledger), agreed),
                "retained receipt changed across delivery interruption")
        for phase in jobs.PHASES[1:]:
            payout = origin_intent(origin.ledger, origin_keys, phase, agreed, result)
            execute(ORIGIN, payout)
        duplicate = submit(origin.root / origin_seats[0], payout, standard=True)
        require(duplicate.get("accepted") is False, "duplicate payout was admitted")

        actor, inputs = jobs.commands("job_commission", 1, origin.genesis)
        execute(ORIGIN, signed_intent(origin.ledger, origin_keys, actor, "job_commission", inputs))
        early_refund = submit(origin.root / origin_seats[0], signed_intent(
            origin.ledger, origin_keys, actor, "job_refund", {"job": CANCELLED}), standard=True)
        require(early_refund.get("accepted") is False, "unexpired standalone refund was admitted")
        cancel = signed_intent(origin.ledger, origin_keys, inputs["worker"], "job_cancel", {"job": CANCELLED})
        execute(ORIGIN, cancel)
        duplicate_cancel = submit(origin.root / origin_seats[0], cancel, standard=True)
        require(duplicate_cancel.get("accepted") is False, "duplicate cancellation was admitted")
        heads = {name: checkpoint(net.ledger) for name, net in peers.items()}

    require(source_identity() == (source, tree), "relay campaign source changed")
    report = {"source": source, "tree": tree, "administrator_count": 1, "hosts": 1, "peer_processes": 8,
              "terms": agreed, "heads": heads, "receipt": result, "trace": trace,
              "delivery_restart": {"head_before": held, "head_after_tip": held["tip"], "process_changed": True},
              "controls": {"unsettled_remote_job": pending, "wrong_destination": wrong_chain,
                           "premature_local_settlement": premature, "duplicate_local_settlement": duplicate,
                           "unexpired_refund": early_refund, "duplicate_cancellation": duplicate_cancel}}
    wallet.write_json(output / "report.json", report)
    return report


def replay(output, heads):
    agreed = wallet.read_json(output / "terms.json")
    require(agreed == terms({name: head["chain_id"] for name, head in heads.items()}), "relay terms differ from trusted heads")
    receipt = remote_receipt(output / DESTINATION, heads[DESTINATION], agreed)
    origin, blocks = open_history(output / ORIGIN, heads[ORIGIN])
    require(len(blocks) == len(jobs.PHASES) + 2, "origin Job lifecycles are incomplete")
    for block, phase in zip(blocks[:len(jobs.PHASES)], jobs.PHASES, strict=True):
        txs = block["body"]["transactions"]
        require(len(txs) == 1, "unexpected origin transaction count")
        payload = txs[0]["body"]["payload"]
        require(payload["action"] == phase and payload["input"]["job"] == JOB, "unexpected origin Job transition")
        if phase in ("job_commission", "job_submit", "job_review", "job_accept"):
            require(payload["input"]["spec"] == digest("test-job-relay-terms-v1", agreed), "Job terms pin differs")
        if phase in ("job_submit", "job_review", "job_accept"):
            require(payload["input"]["evidence"] == receipt["evidence"], "origin attests evidence other than the verified receipt")
        if phase in ("job_review", "job_accept"):
            require(payload["input"]["verdict"] == receipt["verdict"], "origin verdict differs from the verified receipt")
    for block, phase in zip(blocks[-2:], ("job_commission", "job_cancel"), strict=True):
        txs = block["body"]["transactions"]
        require(len(txs) == 1 and txs[0]["body"]["payload"]["action"] == phase
                and txs[0]["body"]["payload"]["input"]["job"] == CANCELLED, "unexpected cancellation transition")
    balance = relay_state(origin)
    require(balance["job_status"] == "settled" and balance["escrow"] == 0
            and balance["cancelled_status"] == "refunded", "origin payouts did not reconcile")
    remote, _ = open_history(output / DESTINATION, heads[DESTINATION])
    return {"origin": balance, "destination": state(remote), "heads": heads, "receipt": receipt,
            "aggregate_accounts": balance["accounts"] + state(remote)["accounts"],
            "aggregate_escrow": balance["escrow"] + state(remote)["escrow"], "requires_operator_review": True}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "replay"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--trusted-heads", type=Path)
    args = parser.parse_args()
    if args.action == "replay" and args.trusted_heads is None:
        parser.error("replay requires both trusted heads")
    result = run(args.output) if args.action == "run" else replay(args.output, wallet.read_json(args.trusted_heads))
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
