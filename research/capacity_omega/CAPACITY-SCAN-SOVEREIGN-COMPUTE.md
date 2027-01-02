# Exact pinned source mechanical limit candidate audit — sovereign_compute
Main 773b254d5b6702645566a241e036ad6ef5d23d1b. 243 top-level Python files fetched exact (159 cryptogenesis +84 sovereign_compute), zero missing. Total 625 candidate lines, 209 this directory. Deliberately over-inclusive; possible false positives (e.g. minimum conditions/invariants, loops, display tools); NOT 209 verified production restrictions. Use curated reachability/disposition table separately. Exact original line text is public pinned source. No repository changes.
Path | line | text
sovereign_compute/agent.py | 18 | LIMIT = 32
sovereign_compute/agent.py | 53 | if type(values) is not list or not 1 <= len(values) <= LIMIT:
sovereign_compute/agent.py | 59 | _integer(value["payment_lot"], 1, 1024, "payment lot"))
sovereign_compute/agent.py | 92 | if type(steps) is not list or not 1 <= len(steps) <= LIMIT:
sovereign_compute/agent.py | 174 | if type(steps) is not list or not 1 <= len(steps) <= LIMIT:
sovereign_compute/agent.py | 284 | if count >= LIMIT:
sovereign_compute/agent.py | 524 | if not 1 <= height <= ledger.height:
sovereign_compute/agent_cli.py | 51 | if len(raw) > 4 * planning.LIMIT:
sovereign_compute/assets.py | 63 | _integer(asset, 1, 1024, "collection asset")
sovereign_compute/assets.py | 65 | target = _integer(other, 1, 3, "asset form")
sovereign_compute/assets.py | 82 | asset = _integer(asset, 1, 1024, "collection asset")
sovereign_compute/batch_campaign.py | 23 | COUNT = 4
sovereign_compute/benchmark.py | 93 | Path(argv[1]).write_text(report) if len(argv) > 1 else print(report, end='')
sovereign_compute/capability_index.py | 17 | PAGE_SIZE = 8
sovereign_compute/capability_index.py | 258 | if type(proofs) is not list or not 1 <= len(proofs) <= PAGE_SIZE:
sovereign_compute/continuity_schedule.py | 14 | if not 1 <= len(tasks) <= 14 or not 1 <= len(windows) <= 24 or not 1 <= len(groups) <= 16:
sovereign_compute/continuity_schedule.py | 21 | if (type(members) is not list or len(members) > 64 or not all(type(id) is str and 1 <= len(id) <= 64 for id in members)
sovereign_compute/demonstrate.py | 18 | GAS = 100_000
sovereign_compute/economic_delegation.py | 41 | if (type(values) is not list or not 1 <= len(values) <= 16 or any(type(v) is not str for v in values)
sovereign_compute/economic_delegation.py | 138 | if limit < 2 * fee:
sovereign_compute/economic_delegation.py | 326 | if type(offers) is not list or not 1 <= len(offers) <= 16:
sovereign_compute/evm.py | 18 | MAX_GAS = 2_000_000
sovereign_compute/evm.py | 19 | MAX_ACCOUNTS = 16
sovereign_compute/evm.py | 20 | MAX_CODE_BYTES = 24_576
sovereign_compute/evm.py | 21 | MAX_INPUT = 49_152
sovereign_compute/evm.py | 22 | MAX_SLOTS = 96
sovereign_compute/evm.py | 23 | MAX_LOG_BYTES = 8_192
sovereign_compute/evm.py | 24 | MAX_RETURN_BYTES = 16_384
sovereign_compute/evm.py | 30 | if (type(value) is not str or len(value) % 2 or len(value) > 2 * limit
sovereign_compute/evm.py | 86 | _integer(data["gas"], 1, MAX_GAS, "EVM message gas")
sovereign_compute/evm.py | 99 | if len(records) > MAX_ACCOUNTS:
sovereign_compute/evm.py | 112 | if len(slots) > MAX_SLOTS:
sovereign_compute/evm.py | 127 | if (meta["outcome"] == "reverted" and meta["logs"]) or len(canonical(meta["logs"])) > MAX_LOG_BYTES:
sovereign_compute/evm.py | 133 | if type(topics) is not list or len(topics) > 4:
sovereign_compute/evm_worker.py | 77 | if (len(output) > evm.MAX_RETURN_BYTES or len(logs) > 64
sovereign_compute/fork_worker.py | 132 | or int(account.balance) > MAX_INT):
sovereign_compute/fork_worker.py | 143 | or len(account.code) > evm.MAX_CODE_BYTES or max(balance, nonce) > MAX_INT):
sovereign_compute/fork_worker.py | 181 | if (len(output) > evm.MAX_RETURN_BYTES or len(logs) > 64
sovereign_compute/forks.py | 23 | MAX_RECORDS = prague.MAX_RECORDS
sovereign_compute/forks.py | 24 | MAX_ADDRESSES = prague.MAX_ADDRESSES
sovereign_compute/forks.py | 108 | if len(accessed) >= MAX_ADDRESSES or address in accessed:
sovereign_compute/forks.py | 158 | if (len(changed) > MAX_RECORDS or not changed.keys() <= accessed or not balances.keys() <= principals.keys()
sovereign_compute/frontier.py | 24 | if claimed['format'] != 'application/json' or claimed['size'] > MAX_BYTES:
sovereign_compute/frontier.py | 35 | if type(brief['objective']) is not str or not 1 <= len(brief['objective']) <= 800:
sovereign_compute/frontier.py | 37 | if (type(brief['acceptance']) is not list or not 1 <= len(brief['acceptance']) <= 16
sovereign_compute/frontier.py | 38 | or any(type(item) is not str or not 1 <= len(item) <= 240 for item in brief['acceptance'])):
sovereign_compute/frontier.py | 65 | if not 0 < len(data) <= 64 * 1024:
sovereign_compute/frontier_capture.py | 18 | BOUND_ROUTE = "native-jobs-sponsor-bound-v1"
sovereign_compute/frontier_capture.py | 42 | MAX_DEPENDENCIES = 16
sovereign_compute/frontier_capture.py | 82 | if (type(classes) is not list or not 1 <= len(classes) <= 6
sovereign_compute/frontier_capture.py | 88 | _integer(limits["evidence_bytes"], 1, MAX_BYTES, "evidence bytes")
sovereign_compute/frontier_capture.py | 115 | if type(dependencies) is not list or len(dependencies) > MAX_DEPENDENCIES:
sovereign_compute/graph_catalogue.py | 12 | PAGE_SIZE = 16
sovereign_compute/handoff.py | 16 | LIMIT = native_sdk.MAX_HANDOFF
sovereign_compute/handoff.py | 23 | if type(document) is not str or len(document) > LIMIT:
sovereign_compute/handoff.py | 38 | if len(canonical(request)) > LIMIT:
sovereign_compute/handoff.py | 81 | if self.db.execute("SELECT count(*) FROM proposals").fetchone()[0] >= MAX_TRANSACTIONS:
sovereign_compute/handoff.py | 122 | if len(raw) > LIMIT:
sovereign_compute/isolated_vm.py | 77 | if len(response) > MAX_BYTES:
sovereign_compute/isolated_vm.py | 129 | if len(record) > MAX_WORDS:
sovereign_compute/isolated_vm.py | 132 | if len(cell) > 19 or not cell.isdecimal() or str(int(cell)) != cell:
sovereign_compute/isolated_vm.py | 139 | if type(payments) is not list or len(payments) > MAX_EVENTS or type(events) is not list or len(events) > MAX_EVENTS:
sovereign_compute/job_workspace.py | 15 | PAGE_SIZE = 12
sovereign_compute/mission_tree.py | 31 | if type(children) is not list or not 1 <= len(children) <= agent.LIMIT:
sovereign_compute/monetary_review.py | 96 | if not 1 <= len(fragments) <= maximum:
sovereign_compute/native.py | 29 | MAX_RECEIPTS = 32
sovereign_compute/native.py | 30 | MAX_GRANTS = 256
sovereign_compute/native.py | 31 | MAX_FUEL = 250_000
sovereign_compute/native.py | 32 | MAX_CODE = 24 * 1024
sovereign_compute/native.py | 33 | MAX_CONTRACTS = 48
sovereign_compute/native.py | 34 | MAX_DEPENDENCIES = 8
sovereign_compute/native.py | 92 | _integer(config["base_fee"], 1, MAX_INT // 2, "Compute base fee")
sovereign_compute/native.py | 93 | _integer(config["fuel_price"], 1, MAX_INT // (2 * MAX_FUEL), "Compute fuel price")
sovereign_compute/native.py | 95 | _integer(config["compile_byte_fee"], 1, MAX_INT // (4 * MAX_CODE), "Wasm compilation byte fee")
sovereign_compute/native.py | 100 | _integer(limits["actions"], 2, MAX_TRANSACTIONS, "Compute batch actions")
sovereign_compute/native.py | 101 | _integer(limits["bytes"], 1, MAX_NATIVE_BATCH_BYTES, "Compute batch bytes")
sovereign_compute/native.py | 102 | _integer(limits["fuel"], 1, MAX_FUEL, "aggregate Compute batch fuel")
sovereign_compute/native.py | 137 | _integer(arguments["fuel"], 1, MAX_FUEL, "Compute fuel"))
sovereign_compute/native.py | 292 | if len(dependencies) > MAX_DEPENDENCIES:
sovereign_compute/native.py | 479 | if (identity in grants or ("storage" not in compute and len(grants) >= MAX_GRANTS)
sovereign_compute/native.py | 762 | if len(words) > MAX_WORDS:
sovereign_compute/native.py | 891 | if not value.isascii() or not value.isdecimal() or len(value) > 19 or str(int(value)) != value:
sovereign_compute/native_jobs.py | 14 | MAX_JOBS = 256
sovereign_compute/native_jobs.py | 24 | BOUND_FIELD = "sponsor_bound_jobs"
sovereign_compute/native_jobs.py | 25 | BOUND_PROFILE = "sponsor-bound-jobs-v1"
sovereign_compute/native_jobs.py | 26 | BOUND_PREFIX = "@fc."
sovereign_compute/native_jobs.py | 27 | BOUND_ID = re.compile(r"@fc\.[a-z2-7]{51}[aq]")
sovereign_compute/native_jobs.py | 84 | if (ordinary_job_archive.lookup(state["compute"], identity) is not None or ("storage" not in state["compute"] and len(jobs) >= MAX_JOBS) or len({actor, worker, reviewer, arbiter}) != 4
sovereign_compute/native_jobs.py | 101 | if type(steps) is not list or not 2 <= len(steps) <= JOB_PAGE_SIZE:
sovereign_compute/native_jobs.py | 283 | if not 2 <= len(ordered) <= JOB_PAGE_SIZE:
sovereign_compute/native_sdk.py | 18 | MAX_HANDOFF = 64 * 1024
sovereign_compute/native_sdk.py | 19 | MAX_PRAGUE_DOCUMENT = 128 * 1024
sovereign_compute/native_sdk.py | 23 | if type(document) is not str or len(document) > MAX_PRAGUE_DOCUMENT:
sovereign_compute/native_sdk.py | 26 | if len(document) > MAX_HANDOFF and _object(value, label="wallet handoff").get("schema") != ETHEREUM_CALL_HANDOFF:
sovereign_compute/native_sdk.py | 127 | if type(data) is not str or not data.startswith("0x") or len(data) > 2 + 2 * evm.MAX_INPUT:
sovereign_compute/omega_arrangements.py | 56 | MAX_UNITS = 32
sovereign_compute/omega_arrangements.py | 83 | units = _integer(period["units"], 1, 1 if document["kind"] == "subscription" else MAX_UNITS, "reviewed work units")
sovereign_compute/omega_assets.py | 19 | METADATA_BYTES = 16 * 1024
sovereign_compute/omega_assets.py | 63 | if type(items) is not list or len(items) > 32:
sovereign_compute/omega_assets.py | 74 | if not S_ISREG(start.st_mode) or not 0 < start.st_size <= 16 * 1024 * 1024:
sovereign_compute/omega_assets.py | 125 | expiry = _integer(until, 1, MAX_INT // 64, "exclusive expiry block")
sovereign_compute/omega_capital.py | 77 | if (type(costs) is not list or len(costs) > 4 or any(type(k) is not str or not HASH.fullmatch(k) for k in costs) or sorted(set(costs)) != costs):
sovereign_compute/omega_commerce.py | 19 | MAX_WINDOW = 100_000
sovereign_compute/omega_commerce.py | 23 | MIN_ADDRESS = MAX_INT // 2
sovereign_compute/omega_commerce.py | 125 | if len(words) > MAX_WORDS:
sovereign_compute/omega_commerce.py | 145 | lot = _integer(data["payment_lot"], 1, 1024, "payment lot")
sovereign_compute/omega_commerce.py | 223 | lot = _integer(record["payment_lot"], 1, 1024, "snapshot payment lot")
sovereign_compute/omega_graph.py | 13 | MAX_INDEX = 128
sovereign_compute/omega_graph.py | 14 | ASSET_PAGE_BYTES = 40 * 1024
sovereign_compute/omega_graph.py | 15 | SERVICE_PAGE_SIZE = 12
sovereign_compute/omega_graph.py | 19 | if type(catalogue) is not list or len(catalogue) > MAX_INDEX:
sovereign_compute/omega_graph.py | 21 | if contracts is not None and (type(contracts) is not list or len(contracts) > MAX_INDEX):
sovereign_compute/omega_graph.py | 214 | if len(rows) > MAX_INDEX:
sovereign_compute/omega_market.py | 27 | if not isinstance(implementations, list) or not 1 <= len(implementations) <= omega_graph.MAX_INDEX:
sovereign_compute/omega_meter.py | 16 | WINDOW_FIELDS = {"start", "end", "units", "acceptance"}
sovereign_compute/omega_meter.py | 74 | units = _integer(window["units"], 1, MAX_INT // rate, "metered units")
sovereign_compute/omega_meter.py | 134 | units = _integer(meter["units"], 1, MAX_INT // rate, "authenticated usage maximum")
sovereign_compute/omega_protocol.py | 14 | TEMPLATE_BYTES = 1132
sovereign_compute/omega_protocol.py | 18 | MODULE_BYTES = TEMPLATE_BYTES + len(PREFIX) + 96
sovereign_compute/omega_protocol.py | 19 | MODULE_BASE64_BYTES = 4 * ((MODULE_BYTES + 2) // 3)
sovereign_compute/open_collections.py | 32 | if not 1 <= len(items) <= 1024:
sovereign_compute/open_collections.py | 35 | if (not isinstance(key, str) or not key.isascii() or not key.isdigit() or len(key) > 4
sovereign_compute/open_collections.py | 97 | _integer(asset, 1, 1024, "collection asset")
sovereign_compute/open_collections.py | 106 | target = _integer(other, 1, 3, "asset form") if action == "define" else assets._account(state, other)
sovereign_compute/open_collections.py | 117 | asset = _integer(asset, 1, 1024, "collection asset")
sovereign_compute/open_collections.py | 130 | _integer(asset, 1, 1024, "collection asset")
sovereign_compute/open_collections.py | 161 | amount = word(2**40 + (asset << 32) + (owner << 16) + spender)
sovereign_compute/ordinary_job_archive.py | 10 | BYTES = "retired_job_bytes"
sovereign_compute/planning.py | 16 | LIMIT = 32 * 1024
sovereign_compute/planning.py | 37 | if response.returncode or not 1 <= len(data) <= LIMIT:
sovereign_compute/planning.py | 50 | or len(json.dumps(catalogue, ensure_ascii=False).encode("utf-8")) > 4 * LIMIT):
sovereign_compute/planning.py | 52 | lifetime = _integer(catalogue["lifetime"], 1, 100_000, "planning lifetime in certified blocks")
sovereign_compute/planning.py | 55 | if type(options) is not list or not 1 <= len(options) <= agent.LIMIT:
sovereign_compute/planning.py | 78 | if (type(selected) is not list or not 1 <= len(selected) <= agent.LIMIT
sovereign_compute/portable_runtime.py | 11 | MAX_MODULE_BYTES = 2048
sovereign_compute/portable_runtime.py | 12 | MAX_PROGRAM_WORDS = 128
sovereign_compute/portable_runtime.py | 54 | if type(program) is not list or not 1 <= len(program) <= MAX_PROGRAM_WORDS:
sovereign_compute/prague.py | 20 | MAX_ADDRESSES = 128
sovereign_compute/prague.py | 21 | MAX_RECORDS = 24
sovereign_compute/prague.py | 86 | if len(accessed) >= MAX_ADDRESSES or address in accessed:
sovereign_compute/prague.py | 135 | if (len(changed) > MAX_RECORDS or not changed.keys() <= accessed or not balances.keys() <= principals.keys()
sovereign_compute/prague_resource_worker.py | 57 | if (len(logs) > 64 or any(len(entry["data"]) > evm.MAX_LOG_BYTES for entry in logs)
sovereign_compute/prague_resources.py | 10 | MAX_CREATE_GAS = 8_000_000
sovereign_compute/prague_resources.py | 11 | MAX_CALL_GAS = evm.MAX_GAS
sovereign_compute/prague_resources.py | 40 | _integer(message["gas"], 1, MAX_CREATE_GAS, "Prague creation gas")
sovereign_compute/prague_rpc.py | 17 | MAX_REQUEST = 128 * 1024
sovereign_compute/prague_rpc.py | 18 | MAX_BATCH_REQUESTS = 16
sovereign_compute/prague_rpc.py | 19 | MAX_BATCH_EXECUTIONS = 2
sovereign_compute/prague_rpc.py | 22 | MAX_EVENTS_RESPONSE = 512 * 1024
sovereign_compute/prague_rpc.py | 23 | MAX_RESPONSE_LOGS = 512
sovereign_compute/prague_rpc.py | 28 | MAX_UINT256 = (1 << 256) - 1
sovereign_compute/prague_rpc.py | 76 | if len(value) > 64:
sovereign_compute/prague_rpc.py | 154 | if type(topics) is not list or len(topics) > 4:
sovereign_compute/prague_rpc.py | 165 | if size > MAX_EVENTS_RESPONSE or len(result) >= MAX_RESPONSE_LOGS:
sovereign_compute/prague_rpc.py | 255 | if type(data) is not str or not data.startswith("0x") or not 1 <= limit <= evm.MAX_GAS:
sovereign_compute/prague_rpc.py | 340 | data = loads(raw) if len(raw) <= MAX_REQUEST else None
sovereign_compute/prague_rpc.py | 347 | if len(data) > MAX_BATCH_REQUESTS:
sovereign_compute/prague_state_execution.py | 20 | MAX_STATE_REPLY_BYTES = MAX_BYTES
sovereign_compute/prague_state_intent.py | 8 | MAX_SLOT_READS = 512
sovereign_compute/prague_state_intent.py | 9 | MAX_SLOT_WRITES = 256
sovereign_compute/prague_state_worker.py | 166 | or int(account.balance) > MAX_INT):
sovereign_compute/prague_state_worker.py | 175 | or max(balance, nonce) > MAX_INT):
sovereign_compute/prague_state_worker.py | 225 | if (len(logs) > 64 or any(len(entry["data"]) > evm.MAX_LOG_BYTES for entry in logs)
sovereign_compute/prague_temporal_intent.py | 9 | MAX_CREATE_GAS = prague_resources.MAX_CREATE_GAS
sovereign_compute/prague_temporal_intent.py | 10 | MAX_CALL_GAS = prague_resources.MAX_CALL_GAS
sovereign_compute/prague_temporal_worker.py | 62 | if (len(logs) > 64 or any(len(entry["data"]) > evm.MAX_LOG_BYTES for entry in logs)
sovereign_compute/prague_worker.py | 98 | or int(account.balance) > MAX_INT):
sovereign_compute/prague_worker.py | 109 | or len(account.code) > evm.MAX_CODE_BYTES or max(balance, nonce) > MAX_INT):
sovereign_compute/prague_worker.py | 147 | if (len(output) > evm.MAX_RETURN_BYTES or len(logs) > 64
sovereign_compute/proof_bundle.py | 34 | if type(values) is not list or not 1 <= len(values) <= MAX_TRANSACTIONS:
sovereign_compute/proof_bundle.py | 101 | or not 1 <= len(witnesses) <= len(references)):
sovereign_compute/query_continuation.py | 62 | if type(links) is not list or not 1 <= len(links) <= PAGE_STEPS:
sovereign_compute/research_intake.py | 21 | if type(fields) is not list or not 1 <= len(fields) <= 32 or any(type(name) is not str for name in fields):
sovereign_compute/research_intake.py | 28 | if type(proposal[name]) is not str or not 1 <= len(proposal[name].strip()) <= 1200:
sovereign_compute/research_intake.py | 39 | if type(refs) is not list or not 1 <= len(refs) <= 32 or refs != sorted(set(refs)):
sovereign_compute/research_intake.py | 49 | or not 1 <= len(item['basis']) <= 1200 or type(item['refs']) is not list
sovereign_compute/runtime.py | 22 | MAX_FUEL = 250_000
sovereign_compute/runtime.py | 23 | MAX_CONTRACTS = 48
sovereign_compute/runtime.py | 24 | MAX_WORDS = 2048
sovereign_compute/runtime.py | 25 | MAX_EVENTS = 48
sovereign_compute/runtime.py | 26 | MAX_DEPTH = 8
sovereign_compute/runtime.py | 133 | _integer(payload['fuel'], 1, MAX_FUEL, 'application fuel'))
sovereign_compute/runtime.py | 137 | if depth > MAX_DEPTH or str(identity) not in state['contracts']:
sovereign_compute/runtime.py | 162 | if value and index not in words and len(words) >= MAX_WORDS:
sovereign_compute/runtime.py | 242 | 'contract': _integer(contract, 1, MAX_CONTRACTS, 'contract id'), 'payload': deepcopy(payload)}
sovereign_compute/runtime.py | 288 | _integer(contract, 1, MAX_CONTRACTS, 'contract id')
sovereign_compute/service_batch.py | 16 | if type(values) is not list or not 1 <= len(values) <= 256 or any(
sovereign_compute/service_batch.py | 43 | total = _integer(_integer(terms["unit_price"], 1) * len(terms["requests"]), 1, MAX_INT, "gross settlement")
sovereign_compute/service_order.py | 17 | LIMIT = 64 * 1024
sovereign_compute/service_order.py | 55 | if len(canonical(package["input"])) > LIMIT // 4:
sovereign_compute/service_order.py | 98 | or len(canonical(value)) > LIMIT):
sovereign_compute/service_order.py | 116 | if statement != expected or len(canonical(value)) > LIMIT:
sovereign_compute/service_order.py | 178 | if len(body) > LIMIT:
sovereign_compute/service_order.py | 187 | if len(contents) > LIMIT:
sovereign_compute/supplier_cli.py | 63 | if response.returncode or not 1 <= len(raw) <= LIMIT:
sovereign_compute/supplier_cli.py | 83 | or not 1 <= int(size[0]) <= LIMIT or self.headers.get("Transfer-Encoding")
sovereign_compute/supplier_cli.py | 116 | if ip_address(args.listen).version != 4 or not ip_address(args.listen).is_loopback or not 1024 <= args.port <= 65535:
sovereign_compute/wasm_memory.py | 10 | PAGE_LIMIT = 4
sovereign_compute/wasm_memory.py | 11 | TABLE_LIMIT = 256
sovereign_compute/wide_economy.py | 13 | MAX_DEPTH = 8
sovereign_compute/wide_economy.py | 14 | MAX_WINDOW = 100_000
sovereign_compute/wide_economy.py | 34 | _integer(policy["records"], 3, MAX_RECORDS, "economic record reservation")
sovereign_compute/wide_economy.py | 36 | if not 1 <= len(domains) <= 16 or any(type(owner) is not str for owner in domains.values()):
sovereign_compute/wide_economy.py | 44 | if type(issuers) is not list or not 1 <= len(issuers) <= 16:
sovereign_compute/wide_economy.py | 74 | if type(key) is not str or len(key) > 266:
sovereign_compute/wide_economy.py | 207 | depth = _integer(parent["depth"] + 1, 2, MAX_DEPTH, "settlement depth")
sovereign_compute/wide_economy.py | 380 | _integer(entry["deadline"], 1, min(MAX_INT, height + MAX_WINDOW), "economic deadline")
sovereign_compute/wide_economy.py | 383 | _integer(entry["depth"], 1, MAX_DEPTH, "prefunded depth")
sovereign_compute/workflow.py | 314 | if signed_content["format"] != "application/json" or signed_content["size"] > 4096:

