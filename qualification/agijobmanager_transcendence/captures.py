"""Read application observations captured from the local Native and Geth adapters."""

from hashlib import file_digest, sha256
import json
import re

from . import audit, plan


GETH_SCHEMA = "sovereign.agijobmanager-transcendence-geth-checkpoint.v1"
CAPTURE_LIMIT = 16 * 1024 * 1024
ZERO = "0x" + "0" * 40
TRANSFER_TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
APPROVAL_TOPIC = "0x8c5be1e5ebec7d5bd14f71427d1e84f3dd0314c0f7b2291e5b200ac8c7c3b925"
SHA256 = re.compile(r"[0-9a-f]{64}")


def address(value):
    if not isinstance(value, str):
        raise ValueError("expected a captured EVM address")
    result = value.lower() if value.startswith("0x") else "0x" + value.lower()
    if not audit.ADDRESS.fullmatch(result):
        raise ValueError("expected a captured EVM address")
    return result


def read(path, hashes):
    with path.open("rb") as source:
        raw = source.read(CAPTURE_LIMIT + 1)
    if len(raw) > CAPTURE_LIMIT:
        raise ValueError("local adapter capture exceeds the bounded JSON format")
    hashes[path.name] = sha256(raw).hexdigest()
    return json.loads(raw, object_pairs_hook=audit.duplicate_free)


def geth_phase(capture, phase, plan_pin, genesis_ref, manager):
    if (capture["schema"] != GETH_SCHEMA or capture["phase"] != phase or capture["plan_sha256"] != plan_pin
            or address(capture["manager"]) != manager or (phase == "opening" and capture["jobs"])):
        raise ValueError(f"Geth {phase} capture differs from the requested Manager and plan")
    anchor = capture["anchor"]
    return {"chain_id": genesis_ref, "manager": manager, "height": anchor["height"], "block_id": anchor["hash"],
            "state_root": anchor["state_root"], "next_job_id": capture["nextJobId"],
            "next_token_id": capture["nextTokenId"],
            **{key: capture[key] for key in ("balances", "liabilities", "supply")}}


def funded(row, employer, *, geth):
    if geth:
        owner, assigned, payout, duration, assigned_at, complete, disputed, expired, _share = row["core"]
        status = row["state"]
    else:
        owner, assigned, payout, duration, assigned_at, complete, disputed, expired = (
            row[key] for key in ("employer", "assigned_agent", "payout", "duration_seconds", "assigned_at",
                                 "completed", "disputed", "expired"))
        status = row["status"]
    if status != "funded" or address(owner) != employer or audit.quantity(assigned_at, "assignment time") != 0:
        raise ValueError(f"Job {row['id']} lacks the enrolled funded state")
    return {"id": audit.quantity(row["id"], "Job ID"), "payout_micro_units": audit.quantity(payout, "payout"),
            "spec": row["spec"], "employer": plan.EMPLOYER, "assigned": address(assigned) != ZERO,
            "completed": complete, "disputed": disputed, "expired": expired,
            "duration": audit.quantity(duration, "duration")}


def terminal(row, employer, *, geth):
    status = row["state"] if geth else row["status"]
    result = {"id": audit.quantity(row["id"], "Job ID"), "status": status, "token_id": None,
              "owner": None, "token_uri": None}
    if status == "settled":
        owner = row["owner"]
        if geth:
            core = row["core"]
            if (address(core[0]) != employer or address(core[1]) == ZERO or core[5] is not True
                    or core[6] is not False or core[7] is not False):
                raise ValueError("terminal core state does not certify the accepted Job")
        elif (address(row["employer"]) != employer or address(row["assigned_agent"]) == ZERO
              or row["completed"] is not True or row["disputed"] is not False or row["expired"] is not False):
            raise ValueError("terminal core state does not certify the accepted Job")
        if address(owner) != employer:
            raise ValueError("completion NFT belongs to an unexpected employer")
        result.update({"token_id": audit.quantity(row["token_id"], "token ID"), "owner": plan.EMPLOYER,
                       "token_uri": row["uri"]})
    return result


def native_phase(capture, manager):
    return {**capture["checkpoint"], **capture["application"], "manager": manager}


def capitalization(directory, hashes, frozen, pin, opening, roles):
    bound = read(directory / "capitalization-binding.json", hashes)
    admitted = read(directory / "capitalization-receipt.json", hashes)
    if (bound["schema"] != "sovereign.agijobmanager-transcendence-capitalization-binding.v1"
            or admitted["schema"] != "sovereign.agijobmanager-transcendence-capitalization-receipt.v1"
            or admitted["status"] != "PASS_BOUNDED_MOCK_CAPITALIZATION_AND_ALLOWANCE"
            or bound["opening"] != opening["anchor"] or bound["genesis_sha256"] != hashes["genesis.json"]
            or any(doc["plan_sha256"] != pin or doc["manager"] != opening["manager"] or doc["token"] != opening["token"]
                   for doc in (bound, admitted))):
        raise ValueError("capitalization differs from the frozen plan and chain opening")
    capital = frozen["capitalization"]
    before = audit.amounts(opening["balances"], audit.ROLES, "capitalization opening balance")
    if (audit.quantity(opening["supply"], "opening supply") != capital["opening_supply_micro_units"]
            or before[plan.EMPLOYER] != capital["opening_employer_balance_micro_units"]):
        raise ValueError("original fixture capitalization differs")
    mint = capital["governor_mint_to_employer_micro_units"]
    increment = capital["employer_increase_manager_allowance_micro_units"]
    before[plan.EMPLOYER] += mint
    if (audit.amounts(admitted["balances"], audit.ROLES, "capitalized balance") != before
            or audit.quantity(admitted["supply"], "capitalized supply") != capital["expected_supply_micro_units"]
            or any(admitted[key] != opening[key] for key in ("liabilities", "nextJobId", "nextTokenId"))):
        raise ValueError("capitalization changed escrow, Job counters or unrelated balances")
    employer_word = address(roles[plan.EMPLOYER])[2:].rjust(64, "0")
    manager_word = address(opening["manager"])[2:].rjust(64, "0")
    effects = []
    if mint:
        effects.append(("governor", f"0x40c10f19{employer_word}{mint:064x}",
                        [TRANSFER_TOPIC, "0x" + "0" * 64, "0x" + employer_word], mint))
    if increment:
        effects.append((plan.EMPLOYER, f"0x39509351{manager_word}{increment:064x}",
                        [APPROVAL_TOPIC, "0x" + employer_word, "0x" + manager_word],
                        capital["opening_employer_allowance_micro_units"] + increment))
    receipts = admitted["signed_receipts"]
    if (len(receipts) != len(effects) or [entry["action"] for entry in receipts] != bound["operations"]
            or (receipts and receipts[-1]["anchor"] != admitted["anchor"])):
        raise ValueError("capitalization receipts differ from the bounded authority")
    for entry, (role, calldata, topics, units) in zip(receipts, effects, strict=True):
        action = entry["action"]
        if (action["role"] != role or address(action["from"]) != address(roles[role])
                or action["calldata"] != calldata or len(entry["logs"]) != 1):
            raise ValueError("capitalization call differs from the exact authorized effect")
        log, = entry["logs"]
        if (address(log["address"]) != address(opening["token"]) or log["topics"] != topics
                or log["data"] != f"0x{units:064x}" or log["transactionHash"] != entry["hash"]
                or log["blockHash"] != entry["anchor"]["hash"] or log["removed"] is not False):
            raise ValueError("capitalization receipt disagrees with its frozen asset effect")
    return {**admitted, "schema": GETH_SCHEMA, "phase": "opening", "jobs": []}


def geth_funded_rows(directory, captured, hashes, frozen):
    if frozen.get("checkpoint_layout") != "FUNDED_NDJSON_V1":
        if "jobs_stream" in captured:
            raise ValueError("the Geth checkpoint layout was not frozen")
        yield from captured["jobs"]
        return
    marker = captured.get("jobs_stream")
    audit.fields(marker, {"encoding", "file", "entries", "bytes", "sha256"}, "Geth funded stream")
    filename = "funded-jobs.ndjson"
    if ("jobs" in captured or marker["encoding"] != "NDJSON_UTF8" or marker["file"] != filename
            or type(marker["entries"]) is not int or marker["entries"] != frozen["population"]
            or type(marker["bytes"]) is not int or not 0 < marker["bytes"] <= 8192 * marker["entries"]
            or type(marker["sha256"]) is not str or SHA256.fullmatch(marker["sha256"]) is None):
        raise ValueError("Geth funded stream differs from the frozen layout")
    fingerprint = sha256()
    count, size = 0, 0
    with (directory / filename).open("rb") as source:
        while raw := source.readline(8193):
            count += 1
            size += len(raw)
            if count > marker["entries"] or size > marker["bytes"] or len(raw) > 8192 or not raw.endswith(b"\n"):
                raise ValueError("Geth funded stream exceeds its committed bound")
            fingerprint.update(raw)
            yield json.loads(raw, object_pairs_hook=audit.duplicate_free)
    digest = fingerprint.hexdigest()
    if (count, size, digest) != (marker["entries"], marker["bytes"], marker["sha256"]):
        raise ValueError("Geth funded stream does not match the committed digest and roster")
    hashes[filename] = digest


def native_job_rows(directory, roster, hashes):
    if type(roster) is list:
        yield from roster
        return
    audit.fields(roster, {"schema", "count", "pages"}, "native Job roster")
    count, pages = roster["count"], roster["pages"]
    if (roster["schema"] != "sovereign.transcendence-job-evidence-pages.v1"
            or type(count) is not int or not 100 < count <= 1000
            or type(pages) is not list or len(pages) != (count + 99) // 100):
        raise ValueError("invalid native Job evidence roster")
    for index, digest in enumerate(pages):
        if type(digest) is not str or SHA256.fullmatch(digest) is None:
            raise ValueError("invalid native Job page digest")
        page = directory / "job-evidence-pages" / (digest + ".json")
        jobs = read(page, hashes)
        if hashes[page.name] != digest or type(jobs) is not list or len(jobs) != min(100, count - index * 100):
            raise ValueError("native Job page differs from its committed bytes or count")
        yield from jobs


def from_geth(directory, frozen, plan_pin, with_terminal):
    hashes = {}
    roles = read(directory / "opening.json", hashes)["roles"]
    opening = read(directory / "opening-checkpoint.json", hashes)
    high = read(directory / "funded-checkpoint.json", hashes)
    closing = read(directory / "terminal-checkpoint.json", hashes) if with_terminal else None
    read(directory / "genesis.json", hashes)
    genesis_ref = "geth-genesis-config-sha256:" + hashes["genesis.json"]
    if "capitalization" in frozen:
        if with_terminal:
            raise ValueError("use funded-only captures for the capitalized plan")
        opening = capitalization(directory, hashes, frozen, plan_pin, opening, roles)
    manager, employer = address(opening["manager"]), address(roles[plan.EMPLOYER])
    if any(address(observation["token"]) != address(opening["token"])
           for observation in (high, closing) if observation is not None):
        raise ValueError("Geth phases disagree on the mock-token contract")
    state = {"schema": audit.SCHEMA, "plan_sha256": plan_pin, "lane": "ethereum",
             "opening": geth_phase(opening, "opening", plan_pin, genesis_ref, manager),
             "funded": geth_phase(high, "funded", plan_pin, genesis_ref, manager),
             "terminal": geth_phase(closing, "terminal", plan_pin, genesis_ref, manager) if closing is not None else None}
    return state, (funded(row, employer, geth=True) for row in geth_funded_rows(directory, high, hashes, frozen)), (
        (terminal(row, employer, geth=True) for row in closing["jobs"]) if closing is not None else None), hashes


def from_native(directory, plan_pin, employer_address, with_terminal):
    hashes = {}
    binding = read(directory / "public" / "binding.json", hashes)
    opening = read(directory / "opening-observation.json", hashes)
    prefix_path = directory / "native-funded-prefix-replay.json"
    if not with_terminal and prefix_path.is_file():
        prefix = read(prefix_path, hashes)
        with (directory / "certified-funding-trace.jsonl").open("rb") as trace:
            trace_hash = file_digest(trace, "sha256").hexdigest()
        if (prefix["schema"] != "sovereign.agijobmanager-transcendence-native-funding-readback.v1"
                or prefix["plan_sha256"] != plan_pin or prefix["keyless"] is not True
                or prefix["raw_operations_sha256"] != trace_hash or prefix["opening"] != opening):
            raise ValueError("native funded replay differs from the enrolled prefix")
        hashes["certified-funding-trace.jsonl"] = trace_hash
        high = prefix["funded"]
    else:
        high = read(directory / "funded-observation.json", hashes)
    closing = None
    if with_terminal:
        replay = read(directory / "native-stock-replay.json", hashes)
        if (replay["schema"] != "sovereign.agijobmanager-transcendence-native-stock.v1"
                or replay["verified"] is not True or replay["keyless"] is not True
                or replay["terminal_reconciled"] is not True or replay["worker"] != "stock"
                or replay["checkpoints"]["opening"] != opening or replay["checkpoints"]["funded"] != high):
            raise ValueError("stock replay differs from the enrolled Native checkpoints")
        with (directory / "certified-operations.jsonl").open("rb") as trace:
            hashes["certified-operations.jsonl"] = file_digest(trace, "sha256").hexdigest()
        if hashes["certified-operations.jsonl"] != replay["raw_operations_sha256"]:
            raise ValueError("Native replay does not bind the recorded operation trace")
        closing = replay["checkpoints"]["terminal"]
    manager, employer = address(binding["manager"]), address(employer_address)
    state = {"schema": audit.SCHEMA, "plan_sha256": plan_pin, "lane": "native",
             "opening": native_phase(opening, manager), "funded": native_phase(high, manager),
             "terminal": native_phase(closing, manager) if closing is not None else None}
    return state, (funded(row, employer, geth=False) for row in native_job_rows(directory, high["jobs"], hashes)), (
        (terminal(row, employer, geth=False)
         for row in native_job_rows(directory, closing["observed"]["jobs"], hashes)) if closing is not None else None), hashes


def write(directory, state, funded_rows, terminal_rows, source_hashes):
    directory.mkdir(mode=0o700)
    for filename, observations in (("funded.jsonl", funded_rows), ("terminal.jsonl", terminal_rows)):
        if observations is None:
            continue
        with (directory / filename).open("x", encoding="utf-8") as output:
            for observation in observations:
                output.write(json.dumps(observation, sort_keys=True, separators=(",", ":")) + "\n")
    for filename, data in (("source-captures.json", source_hashes), ("evidence.json", state)):
        with (directory / filename).open("x", encoding="utf-8") as output:
            json.dump(data, output, sort_keys=True, indent=2)
            output.write("\n")
