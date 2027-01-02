# Exact pinned source mechanical limit candidate audit — cryptogenesis
Main 773b254d5b6702645566a241e036ad6ef5d23d1b. 243 top-level Python files fetched exact (159 cryptogenesis +84 sovereign_compute), zero missing. Total 625 candidate lines, 416 this directory. Deliberately over-inclusive; possible false positives (e.g. minimum conditions/invariants, loops, display tools); NOT 416 verified production restrictions. Use curated reachability/disposition table separately. Exact original line text is public pinned source. No repository changes.
Path | line | text
cryptogenesis/_evp.py | 13 | SIZE_PTR = C.POINTER(C.c_size_t)
cryptogenesis/_evp.py | 108 | if not 0 < size <= 32768:
cryptogenesis/_wallet_qrcode.py | 84 | if not (QrCode.MIN_VERSION <= minversion <= maxversion <= QrCode.MAX_VERSION) or not (-1 <= mask <= 7):
cryptogenesis/_wallet_qrcode.py | 290 | based on this object's version field, iff 7 <= version <= 40."""
cryptogenesis/_wallet_qrcode.py | 291 | if self._version < 7:
cryptogenesis/_wallet_qrcode.py | 298 | bits: int = self._version << 12 \| rem  # uint18
cryptogenesis/_wallet_qrcode.py | 599 | MIN_VERSION: int =  1  # The minimum version number supported in the QR Code Model 2 standard
cryptogenesis/_wallet_qrcode.py | 600 | MAX_VERSION: int = 40  # The maximum version number supported in the QR Code Model 2 standard
cryptogenesis/active_commissions.py | 9 | SIZE = 16
cryptogenesis/active_commissions.py | 10 | MAX_PAGES = 256
cryptogenesis/active_commissions.py | 11 | MAX_ROW_BYTES = 4096
cryptogenesis/active_commissions.py | 21 | state["omega_reserve"]["active_pages"] = _integer(cfg["pages"], 1, MAX_PAGES, "opening commission pages")
cryptogenesis/application_storage.py | 4 | MAX_PAGES = 160
cryptogenesis/archive.py | 29 | or not 0 <= self.height <= self.size - 2 or self.size >= 2**63):
cryptogenesis/archive_research.py | 20 | MAX_ARCHIVE_BYTES = 64 * 1024 * 1024
cryptogenesis/archive_research.py | 53 | if not data or len(data) > MAX_ARCHIVE_BYTES:
cryptogenesis/assurance_requalification.py | 74 | if type(rows) is not list or len(rows) > 20:
cryptogenesis/atomic_continuity.py | 91 | if len(roles) < (2 if mode == "succession" else 1):
cryptogenesis/atomic_continuity.py | 161 | if (len(reviewers) not in (4, 7) or not votes.keys() <= reviewers.keys()
cryptogenesis/atomic_continuity.py | 162 | or len(votes) < 2 * len(reviewers) // 3 + 1):
cryptogenesis/backup.py | 22 | _KEY_BYTES = 32
cryptogenesis/backup.py | 23 | _SALT_BYTES = 16
cryptogenesis/backup.py | 24 | _NONCE_BYTES = 24
cryptogenesis/backup.py | 25 | _TAG_BYTES = 16
cryptogenesis/backup.py | 26 | _MAX_CIPHERTEXT = (MAX_STRING // 4) * 3
cryptogenesis/backup.py | 50 | if type(value) is not str or not 16 <= len(value) <= 1024:
cryptogenesis/backup.py | 74 | if not 1 <= len(plaintext) <= _MAX_CIPHERTEXT - _TAG_BYTES:
cryptogenesis/benchmark.py | 58 | if count >= 2:
cryptogenesis/blockchain_integration.py | 20 | MAX_EXPORT_BYTES = 8192
cryptogenesis/blockchain_integration.py | 74 | or not 32 <= len(value) <= 44
cryptogenesis/blockchain_integration.py | 88 | if type(raw) is not bytes or len(raw) > MAX_EXPORT_BYTES:
cryptogenesis/browser_access.py | 62 | if (len(authorities) not in (4, 7) or enrollment["identity"] in authorities
cryptogenesis/certified_time.py | 9 | MAX_UTC = 253_402_300_799
cryptogenesis/certified_time.py | 19 | _integer(value["anchor"], 1, MAX_UTC, "certified-time Unix anchor")
cryptogenesis/certified_time.py | 20 | error = _integer(value["max_clock_error"], 1, 15, "certified-time clock error seconds")
cryptogenesis/certified_time.py | 38 | _integer(local_seconds, 1, MAX_UTC, "local Unix clock observation")
cryptogenesis/certified_time.py | 59 | unix = _integer(wall // NS_PER_SECOND, 1, MAX_UTC, "local Unix clock observation")
cryptogenesis/chartered_procedure.py | 44 | if (type(participants) is not list or not 1 <= len(participants) <= 8
cryptogenesis/chartered_procedure.py | 81 | if type(program) is not list or not 1 <= len(program) <= 64:
cryptogenesis/chartered_procedure.py | 89 | shift = _integer(right, 1, 7, "rotation")
cryptogenesis/chartered_test.py | 86 | _integer(cfg["minimum_heights"], 1, 1_000_000)
cryptogenesis/chartered_test.py | 87 | _integer(cfg["minimum_seconds"], 1, 365 * DAY)
cryptogenesis/chartered_test.py | 88 | _integer(cfg["legal_expiry"], 1, 253_402_300_799)
cryptogenesis/chartered_test.py | 142 | if type(nodes) is not list or not 1 <= len(nodes) <= 48:
cryptogenesis/chartered_test.py | 199 | if rule["schema"] != SPAN or type(rows) is not list or not 1 <= len(rows) <= 48:
cryptogenesis/chartered_test.py | 201 | target = _integer(rule["target"], 1, 2**32 - 1)
cryptogenesis/chartered_test.py | 216 | mask = _integer(row["mask"], 1, 2**32 - 1)
cryptogenesis/chartered_test.py | 313 | if len(c["pending"]) >= 4:
cryptogenesis/cli.py | 214 | if not 1 <= args.base_port <= 65532:
cryptogenesis/codec.py | 13 | MAX_BYTES = 2 * 1024 * 1024
cryptogenesis/codec.py | 14 | MAX_DEPTH = 24
cryptogenesis/codec.py | 15 | MAX_ITEMS = 20_000
cryptogenesis/codec.py | 16 | MAX_STRING = 262_144
cryptogenesis/codec.py | 17 | MAX_INT = 2**63 - 1
cryptogenesis/codec.py | 28 | if budget[0] < 0 or depth > MAX_DEPTH:
cryptogenesis/codec.py | 38 | if len(value) > MAX_STRING or not value.isascii():
cryptogenesis/codec.py | 107 | if type(domain) is not str or not 1 <= len(domain) <= 128:
cryptogenesis/comet_orderer.py | 37 | MAX_PROOF_BYTES = 8 * 1024 * 1024
cryptogenesis/comet_orderer.py | 38 | MAX_ENVELOPE_BYTES = 512 * 1024
cryptogenesis/comet_orderer.py | 39 | MAX_ORDERER_HEIGHT = 100_000
cryptogenesis/comet_orderer.py | 51 | if len(data) > MAX_ENVELOPE_BYTES:
cryptogenesis/comet_orderer.py | 85 | if len(raw) > MAX_PROOF_BYTES:
cryptogenesis/comet_orderer.py | 103 | if type(height) is not int or not 1 <= height <= MAX_ORDERER_HEIGHT:
cryptogenesis/comet_orderer.py | 107 | if len(data) > MAX_PROOF_BYTES:
cryptogenesis/comet_orderer.py | 123 | if result.returncode != 0 or len(result.stdout) > MAX_PROOF_BYTES:
cryptogenesis/comet_orderer.py | 131 | or type(record["height"]) is not int or not 1 <= record["height"] <= MAX_ORDERER_HEIGHT
cryptogenesis/comet_orderer.py | 169 | if (type(entries) is not list or not 1 <= len(entries) <= 2048
cryptogenesis/comet_orderer.py | 187 | or type(cursor["height"]) is not int or not 1 <= cursor["height"] <= MAX_ORDERER_HEIGHT
cryptogenesis/comet_orderer.py | 190 | or type(cursor["native_height"]) is not int or not 0 <= cursor["native_height"] <= 10_000
cryptogenesis/commission_archive.py | 45 | if type(proof) is not list or len(proof) > 256:
cryptogenesis/commission_index.py | 13 | MAX_BLOCKS = 32
cryptogenesis/commission_index.py | 133 | if not 0 < height - start <= MAX_BLOCKS and not (last is None and height == 0):
cryptogenesis/composed_review.py | 45 | if (type(requested) is not list or not 1 <= len(requested) <= 2
cryptogenesis/composed_review.py | 100 | ambiguous = [counts for answers, counts in groups.values() if len(answers) > 1]
cryptogenesis/continuation.py | 90 | if len(finalized) > 1:
cryptogenesis/continuation.py | 96 | elif len(candidates) > 1:
cryptogenesis/continuity_machine.py | 17 | MAX_WORDS = 128
cryptogenesis/continuity_machine.py | 39 | if type(weights) is not list or not 1 <= len(weights) <= MAX_WORDS:
cryptogenesis/continuity_machine.py | 44 | if type(reports) is not list or not 1 <= len(reports) <= MAX_WORDS:
cryptogenesis/continuity_machine.py | 53 | if type(reports) is not list or not 1 <= len(reports) <= MAX_WORDS:
cryptogenesis/continuity_program.py | 106 | if (type(nodes) is not list or not 1 <= len(nodes) <= 2047 or type(root) is not int or root != len(nodes) - 1):
cryptogenesis/continuity_research.py | 50 | if type(value["checks"]) is not list or not 1 <= len(value["checks"]) <= 10:
cryptogenesis/continuity_research.py | 59 | if type(value["requirements"]) is not list or not 1 <= len(value["requirements"]) <= 8:
cryptogenesis/continuity_research.py | 64 | or not 1 <= len(requirement["routes"]) <= 32):
cryptogenesis/continuity_research.py | 69 | if type(route) is not list or not 1 <= len(route) <= len(names):
cryptogenesis/continuum.py | 23 | SEGMENT_LIMIT = 32
cryptogenesis/continuum.py | 97 | while pending != boundary and len(page) < SEGMENT_LIMIT:
cryptogenesis/continuum.py | 115 | or not offset < len(segment["newest_first"]) <= SEGMENT_LIMIT
cryptogenesis/cost_coverage.py | 16 | LIMIT = 32 * 1024
cryptogenesis/cost_coverage.py | 48 | if (type(components) is not dict or not 1 <= len(components) <= 8 or not all(map(_name, components))
cryptogenesis/cost_coverage.py | 49 | or type(meters) is not list or not 0 <= len(meters) <= 8):
cryptogenesis/crypto.py | 63 | MAX_PUBLIC_KEY_BYTES = 4096
cryptogenesis/crypto.py | 64 | MAX_PRIVATE_KEY_BYTES = 32768
cryptogenesis/crypto.py | 65 | MAX_MESSAGE_BYTES = 4 * 1024 * 1024
cryptogenesis/crypto.py | 70 | _ED25519_ORDER_MINUS_ONE = bytes.fromhex(
cryptogenesis/crypto.py | 100 | if type(value) is not str or not value or len(value) > 4 * ((maximum + 2) // 3):
cryptogenesis/crypto.py | 134 | if count == 0 or count > 4 or offset + count > len(data):
cryptogenesis/crypto.py | 223 | if type(message) is not bytes or not (1 <= len(message) <= MAX_MESSAGE_BYTES):
cryptogenesis/crypto.py | 360 | if len(public_key) > 4 * ((MAX_PUBLIC_KEY_BYTES + 2) // 3):
cryptogenesis/crypto.py | 378 | if not 1 <= len(pem) <= MAX_PRIVATE_KEY_BYTES:
cryptogenesis/crypto.py | 399 | if type(key.private_pem) is not bytes or not (1 <= len(key.private_pem) <= MAX_PRIVATE_KEY_BYTES):
cryptogenesis/custody.py | 24 | _ACCOUNT_KINDS = ("compute", "transfer", "register", "clear_recovery", *_PROOF_KINDS)
cryptogenesis/custody.py | 197 | if not 1 <= len(fragments) <= 2 * len(SUPPORTED_ALGORITHMS):
cryptogenesis/custody.py | 295 | if len(args.fragment) > 2 * len(SUPPORTED_ALGORITHMS):
cryptogenesis/delayed_settlement.py | 14 | MAX_BUNDLE_BYTES = 192 * 1024
cryptogenesis/delayed_settlement.py | 44 | if len(canonical(bundle)) > MAX_BUNDLE_BYTES:
cryptogenesis/diagnostic_review.py | 18 | BYTE_LIMIT = 65536
cryptogenesis/diagnostic_review.py | 59 | if (type(domains) is not list or not 1 <= len(domains) <= 9
cryptogenesis/diagnostic_review.py | 79 | if type(entries) is not list or not 1 <= len(entries) <= 8:
cryptogenesis/diagnostic_review.py | 104 | or type(data["cases"]) is not list or not 1 <= len(data["cases"]) <= 8):
cryptogenesis/dynamic_sov_roster.py | 102 | if len(reviewers) not in (4, 7):
cryptogenesis/dynamic_sov_roster.py | 245 | if not VALIDATORS <= len(validators) <= SOV_DYNAMIC_ROSTER_LIMIT:
cryptogenesis/economic_amount.py | 9 | MAX_ATOMS = MODULUS - 1
cryptogenesis/economics.py | 84 | if (type(costs) is not dict or not costs or len(costs) > 64
cryptogenesis/economics.py | 85 | or any(type(name) is not str or not name or len(name) > 64 or
cryptogenesis/evidence_binding.py | 14 | MAX_INPUT = 2 * 1024 * 1024
cryptogenesis/evidence_binding.py | 31 | if type(row) is not dict or len(row) > 32:
cryptogenesis/evidence_binding.py | 55 | if type(rows) is not list or len(rows) > 128 or (key == "positive" and not rows):
cryptogenesis/evidence_binding.py | 60 | if not 1 <= len(keys) <= 32:
cryptogenesis/evidence_renewal.py | 45 | if type(roster) is not dict or not 3 <= len(roster) <= 16 or len(set(roster.values())) != len(roster):
cryptogenesis/evm_storage_tree.py | 229 | if remaining <= 0 or maximum_count < 1:
cryptogenesis/evolution_archive.py | 8 | WINDOW = 16
cryptogenesis/evolution_archive.py | 9 | MAX_ACTIVE_SLOTS = 24
cryptogenesis/evolution_archive.py | 78 | if set(baseline) - set(installed) or len(installed) > MAX_ACTIVE_SLOTS:
cryptogenesis/evolution_console.py | 195 | if not 0 < size <= 2 * 1024 * 1024:
cryptogenesis/evolution_registry.py | 14 | MAX_TRANSITIONS = 48
cryptogenesis/evolution_registry.py | 224 | or payload["state_root"] != ledger.state_commitment(state) or ("archive" not in record and len(record["transitions"]) >= MAX_TRANSITIONS)):
cryptogenesis/evolution_registry.py | 324 | if len(members) < 2 * len(authorities) // 3 + 1 or len(members) > len(authorities) or members - known:
cryptogenesis/extensions.py | 20 | ARTIFACT_LIMIT = 64 * 1024 * 1024
cryptogenesis/extensions.py | 21 | CAPABILITIES = frozenset({"research-evidence", "contribution-review", "job-docket",
cryptogenesis/extensions.py | 48 | if registry["version"] >= 2:
cryptogenesis/extensions.py | 52 | if not 1 <= len(roles) <= 64:
cryptogenesis/extensions.py | 188 | _integer(limit, 1, 64, "extension result limit")
cryptogenesis/financial_gate.py | 270 | if len(authorities) not in (4, 7):
cryptogenesis/financial_gate.py | 381 | if not set(checked) <= set(authorities) or len(checked) < 2 * len(authorities) // 3 + 1:
cryptogenesis/founder_authority.py | 265 | if type(entries) is not list or not 1 <= len(entries) <= MAX_TRANSACTIONS:
cryptogenesis/founder_continuity.py | 21 | POST_WINDOW_POLICY = "post_window_witness_policy"
cryptogenesis/founder_continuity.py | 274 | if len(records) > 1:
cryptogenesis/founder_continuity.py | 286 | if len(group) > 1:
cryptogenesis/founder_continuity.py | 315 | if not active or len(active) < 2 or item["proof"] or body["valid_until"] != height:
cryptogenesis/founder_continuity.py | 357 | if (not conflicts or len(conflicts) < 2 or not record or c["dispute"]
cryptogenesis/founder_continuity.py | 442 | elif POST_WINDOW_POLICY in plan and len(plan["events"]) > 1:
cryptogenesis/founder_continuity.py | 446 | and len(continuity["dispute"] or {}) > 1):
cryptogenesis/frontier_institution.py | 44 | if type(steps) is not list or not 1 <= len(steps) <= JOB_PAGE_SIZE:
cryptogenesis/frontier_institution.py | 166 | if len(steps) > 1:
cryptogenesis/frontier_research.py | 25 | MAX_ARCHIVE = 8 * 1024 * 1024
cryptogenesis/frontier_research.py | 26 | MAX_CALLS = 4096
cryptogenesis/frontier_research.py | 117 | or type(fingerprints) is not list or not 1 <= len(fingerprints) <= MAX_CALLS
cryptogenesis/frontier_research.py | 157 | if len(parts) < 3:
cryptogenesis/git_approval.py | 15 | MAX_COMMIT_BYTES = 64 * 1024
cryptogenesis/git_approval.py | 45 | if not 0 < size <= MAX_COMMIT_BYTES:
cryptogenesis/governance.py | 117 | if type(fragments) is not list or not 1 <= len(fragments) <= maximum:
cryptogenesis/guardian_test.py | 117 | if type(csr) is not str or not csr.startswith("-----BEGIN CERTIFICATE REQUEST-----\n") or len(csr) > 8192:
cryptogenesis/guardian_test.py | 221 | if len(candidates) > 1:
cryptogenesis/historical_compat.py | 33 | MAX_GZIP = 3 * 1024 * 1024
cryptogenesis/historical_compat.py | 34 | MAX_ARCHIVE = 4 * 1024 * 1024
cryptogenesis/historical_compat.py | 35 | MAX_REPORT = 128 * 1024
cryptogenesis/historical_compat.py | 62 | _require(type(expected_size) is int and 0 < expected_size <= MAX_ARCHIVE,
cryptogenesis/history.py | 65 | if type(witnesses) is not dict or not 2 <= len(witnesses) <= 8:
cryptogenesis/history.py | 76 | if type(keys) is not dict or len(keys) < 2:
cryptogenesis/history.py | 431 | if not 2 <= len(args.public_witness) <= 8:
cryptogenesis/history.py | 449 | if len(args.fragments) > 8:
cryptogenesis/history_renewal.py | 22 | MAX_AUDIT_RECORDS = 512
cryptogenesis/history_renewal.py | 23 | MAX_AUDIT_BYTES = 32 * 1024 * 1024
cryptogenesis/history_renewal.py | 411 | if type(approvals) is not list or not 2 <= len(approvals) <= 16:
cryptogenesis/history_renewal.py | 579 | if len(args.approval) > 16:
cryptogenesis/ledger.py | 34 | EXPANDABLE_VALIDATOR_LIMIT = 13
cryptogenesis/ledger.py | 36 | EXPANDED_TEST_LIMIT = 25
cryptogenesis/ledger.py | 37 | EXPANDED_TEST_ROUND_BYTES = 3 * 1024 * 1024
cryptogenesis/ledger.py | 39 | COMPONENT_TEST_LIMIT = 49
cryptogenesis/ledger.py | 42 | SOV_DYNAMIC_ROSTER_LIMIT = 13
cryptogenesis/ledger.py | 47 | SOV_DYNAMIC_ROSTER_BODY_BYTES = MAX_BYTES // 3
cryptogenesis/ledger.py | 51 | MAX_ACCOUNTS = 1024
cryptogenesis/ledger.py | 52 | MAX_TRANSACTIONS = 64
cryptogenesis/ledger.py | 55 | MAX_NATIVE_BATCH_BYTES = MAX_BYTES // 8
cryptogenesis/ledger.py | 59 | MAX_BLOCK_BODY_BYTES = MAX_BYTES - 192 * 1024
cryptogenesis/ledger.py | 72 | _CAPACITY_BATCH = "sponsor_accounts"
cryptogenesis/ledger.py | 74 | FEDERATION_BODY_BYTES = 320 * 1024
cryptogenesis/ledger.py | 348 | _integer(economics["share_bps"], 1, 10_000, "validator allocation basis points")
cryptogenesis/ledger.py | 354 | _integer(batch["max_transfers"], 2, MAX_TRANSACTIONS, "maximum batch transfers")
cryptogenesis/ledger.py | 437 | if type(genesis["name"]) is not str or not 1 <= len(genesis["name"]) <= 128:
cryptogenesis/ledger.py | 443 | if not 1 <= len(accounts) <= MAX_ACCOUNTS:
cryptogenesis/ledger.py | 446 | if not VALIDATORS <= len(validators) <= COMPONENT_TEST_LIMIT:
cryptogenesis/ledger.py | 449 | if not VALIDATORS <= len(validators) <= EXPANDED_TEST_LIMIT:
cryptogenesis/ledger.py | 484 | if len(governors) not in (4, 7) or set(governors) & (set(accounts) \| set(validators) \| {"governance"}):
cryptogenesis/ledger.py | 657 | if not 1 <= len(transactions) <= MAX_TRANSACTIONS:
cryptogenesis/ledger.py | 793 | if not 2 <= len(keys) <= len(admitted):
cryptogenesis/ledger.py | 880 | if "retirement_rule" in self._genesis and len(families.difference(next_retired)) < 2:
cryptogenesis/ledger.py | 998 | _integer(valid_for, 1, 100_000, "validity window")
cryptogenesis/ledger.py | 1308 | version = _integer(sponsorship["policy_version"], 1, MAX_INT - 1, "fee sponsor policy version")
cryptogenesis/ledger.py | 1664 | if type(transactions) is not list or len(transactions) > MAX_TRANSACTIONS:
cryptogenesis/ledger.py | 1666 | if len(transactions) > 1 and any(isinstance(item, dict) and isinstance(item.get("body"), dict)
cryptogenesis/ledger.py | 1669 | if len(transactions) > 1 and "test_federation" in self._genesis and any(
cryptogenesis/ledger.py | 1674 | if len(transactions) > 1 and any(isinstance(item, dict) and isinstance(item.get("body"), dict)
cryptogenesis/ledger.py | 1679 | if len(transactions) > 1:
cryptogenesis/ledger.py | 1684 | if len(transactions) > 1 and any(type(item) is dict and type(item.get("body")) is dict
cryptogenesis/ledger.py | 1687 | if (len(transactions) > 1 and "continuity" in self._state.get("founder_authority", {})
cryptogenesis/ledger.py | 1691 | if len(transactions) > 1 and any(type(item) is dict and type(item.get("body")) is dict
cryptogenesis/ledger.py | 1697 | if len(transactions) > 1 and "founder_authority" in self._genesis:
cryptogenesis/ledger_adapter.py | 19 | MAX_REQUEST = 128 * 1024
cryptogenesis/ledger_adapter.py | 21 | REPORT_SIZE = 64
cryptogenesis/ledger_adapter.py | 58 | if type(apdu) is not bytes or not 5 <= len(apdu) <= CHUNK + 5:
cryptogenesis/ledger_adapter.py | 118 | if type(raw) is not bytes or not 2 <= len(raw) <= CHUNK + 2 or raw[-2:] != b"\x90\x00":
cryptogenesis/ledger_adapter.py | 133 | if len(raw) > MAX_REQUEST:
cryptogenesis/membership.py | 87 | if type(token) is not str or not 32 <= len(token) <= 256 or not token.isascii() or any(
cryptogenesis/membership.py | 174 | if len(controls["tokens"]) + len(controls.get("decommissioned", {})) >= 64 and role not in controls["tokens"]:
cryptogenesis/modelcheck.py | 33 | or not 2 <= len(self.families) <= len(FAMILIES)
cryptogenesis/modelcheck.py | 93 | policies = tuple(Policy(group, threshold) for group in family_sets if len(group) >= 2
cryptogenesis/modelcheck.py | 169 | _observe(checks["single_active_family_rejected"], not forged, state, applicable=len(active & compromised) <= 1)
cryptogenesis/modelcheck.py | 223 | if len(byzantine) > 2:
cryptogenesis/modelcheck.py | 232 | if len(byzantine) <= 1:
cryptogenesis/monetary_constitution.py | 15 | UTC_MAX = 253_402_300_799
cryptogenesis/monetary_constitution.py | 87 | if (type(committee) is not list or not 3 <= len(committee) <= 8
cryptogenesis/multihost.py | 41 | MAX_WIRE_RESPONSE = MAX_BYTES + 64 * 1024
cryptogenesis/multihost.py | 69 | if type(port) is not int or not 1 <= port <= 65535:
cryptogenesis/multihost.py | 89 | if type(keys) is not dict or not 1 <= len(keys) <= 4:
cryptogenesis/multihost.py | 125 | if type(name) is not str or not 1 <= len(name) <= 128:
cryptogenesis/multihost.py | 352 | if len(response) > MAX_WIRE_RESPONSE:
cryptogenesis/multihost.py | 386 | or len(lengths[0]) > 10 or not 0 < int(lengths[0]) <= MAX_BYTES
cryptogenesis/native_accounts.py | 34 | _integer(terms["accounts"], 1, MAX_INT, "native account reservation")
cryptogenesis/native_accounts.py | 359 | if type(rows) is not list or not 1 <= len(rows) <= BUCKET:
cryptogenesis/native_accounts.py | 373 | if type(children) is not list or not 1 <= len(children) <= BUCKET:
cryptogenesis/native_accounts.py | 440 | if type(nodes) is not list or not 1 <= len(nodes) <= DEPTH + 1:
cryptogenesis/native_committee_handoff.py | 18 | BOUNDED_SCHEMA = "sovereign.native-committee-handoff.v2"
cryptogenesis/native_committee_handoff.py | 19 | SIZED_SCHEMAS = (BOUNDED_SCHEMA, managed_registry.SCHEMA)
cryptogenesis/native_committee_handoff.py | 54 | if len(reviewers) not in (4, 7):
cryptogenesis/native_enrollment.py | 8 | MAX_ENROLLMENTS = 7
cryptogenesis/native_enrollment.py | 27 | if (type(rows) is not list or not 1 <= len(rows) <= MAX_ENROLLMENTS
cryptogenesis/native_enrollment.py | 28 | or len(canonical(item)) > MAX_NATIVE_BATCH_BYTES):
cryptogenesis/native_federation.py | 81 | while len(nodes) > 1:
cryptogenesis/native_federation.py | 181 | if type(values) is not list or not 1 <= len(values) <= MAX_TRANSACTIONS:
cryptogenesis/network.py | 20 | MAX_ARCHIVE_BYTES = 64 * 1024 * 1024
cryptogenesis/network.py | 27 | if type(validator_count) is not int or validator_count not in (4, 7):
cryptogenesis/network.py | 88 | if base_port and not 1 <= base_port <= 65536 - len(self.validators):
cryptogenesis/network.py | 176 | or type(anchor["height"]) is not int or not 1 <= anchor["height"] <= 10000
cryptogenesis/network.py | 203 | or not self.quorum <= len(tokens) or len(tokens) + len(decommissioned) > 64
cryptogenesis/network.py | 204 | or any(type(value) is not str or not value.isascii() or len(value) < 32
cryptogenesis/network.py | 218 | if type(data) is not dict or len(data) > 64:
cryptogenesis/network.py | 249 | or type(status["height"]) is not int or not 0 <= status["height"] <= 10000
cryptogenesis/network.py | 289 | if size > MAX_ARCHIVE_BYTES:
cryptogenesis/network.py | 431 | if type(body) is not dict or type(body.get("height")) is not int or not 1 <= body["height"] <= 10000:
cryptogenesis/node.py | 25 | MAX_REQUEST = 4 * 1024 * 1024
cryptogenesis/node.py | 35 | if type(data["blocks"]) is not list or len(data["blocks"]) > 10000:
cryptogenesis/node.py | 134 | or type(bootstrap["height"]) is not int or bootstrap["height"] < 1
cryptogenesis/node.py | 139 | if type(height) is not int or height < 1 or self._pinned_validator is None:
cryptogenesis/node.py | 398 | if type(token) is not str or not 32 <= len(token) <= 256 or not token.isascii() or any(not (char.isalnum() or char in "-_") for char in token):
cryptogenesis/node.py | 466 | and route.path[8:].isdigit() and len(route.path[8:]) < 10):
cryptogenesis/node.py | 496 | if (len(lengths) != 1 or not 1 <= len(lengths[0]) <= 10
cryptogenesis/node.py | 502 | if not 0 < size <= MAX_REQUEST:
cryptogenesis/oci_approval.py | 33 | MAX_METADATA = 2 * 1024 * 1024
cryptogenesis/oci_approval.py | 34 | MAX_LAYER = 512 * 1024 * 1024
cryptogenesis/oci_approval.py | 35 | MAX_IMAGE = 2 * 1024 * 1024 * 1024
cryptogenesis/oci_approval.py | 36 | MAX_LAYERS = 128
cryptogenesis/oci_approval.py | 101 | if len(raw) > MAX_METADATA:
cryptogenesis/oci_approval.py | 176 | if len(platform) > 128:
cryptogenesis/oci_approval.py | 200 | if type(layers) is not list or len(layers) > MAX_LAYERS:
cryptogenesis/oci_approval.py | 276 | if not 1 <= len(fragments) <= len(SUPPORTED_ALGORITHMS):
cryptogenesis/omega_reserve.py | 17 | MAX_ORDERS = 128
cryptogenesis/omega_reserve.py | 54 | if (type(reviewers) is not list or not 2 <= len(reviewers) <= 4
cryptogenesis/omega_reserve.py | 305 | or len(governors) < (2 * len(genesis["governors"])) // 3 + 1):
cryptogenesis/operator.py | 32 | MAX_REQUEST = 4096
cryptogenesis/operator.py | 136 | if type(amount) is str and amount.isascii() and amount.isdecimal() and len(amount) <= 19:
cryptogenesis/operator.py | 138 | if type(to) is not str or type(amount) is not int or not 1 <= amount <= MAX_INT:
cryptogenesis/operator.py | 350 | if not 1 <= size <= MAX_REQUEST:
cryptogenesis/operator_studies.py | 118 | fixed_threshold = all(item["ready"] == (len(set(item["available"]) - {item["retired"]}) >= 2)
cryptogenesis/panel_recovery_test.py | 34 | if not votes.keys() <= members.keys() or len(votes) <= 2 * len(members) // 3:
cryptogenesis/partitioned_import.py | 19 | _integer(max_records, 1, MAX_ROWS, "record budget")
cryptogenesis/partitioned_state.py | 14 | MAX_ROWS = 128
cryptogenesis/partitioned_state.py | 15 | MAX_RECORD_BYTES = 512 * 1024
cryptogenesis/partitioned_state.py | 35 | if section not in SECTIONS or type(identity) is not str or not 1 <= len(identity) <= 128:
cryptogenesis/partitioned_state.py | 54 | if type(path) is not list or len(path) > 256:
cryptogenesis/partitioned_state.py | 147 | while len(roots) > 1:
cryptogenesis/partitioned_state.py | 203 | if type(rows) is not list or len(rows) > MAX_ROWS:
cryptogenesis/partitioned_state.py | 211 | if len(encoded) > MAX_RECORD_BYTES:
cryptogenesis/partitioned_state.py | 260 | or type(after) is not str or len(after) > 128 or not after.isascii()
cryptogenesis/partitioned_state.py | 261 | or type(limit) is not int or not 1 <= limit <= 32):
cryptogenesis/peer_tls.py | 31 | MAX_ACTIVE = 12
cryptogenesis/peer_tls.py | 35 | return (type(name) is str and 0 < len(name) <= 253
cryptogenesis/peer_tls.py | 62 | if (_address(self.address) is None or type(self.port) is not int or not 1 <= self.port <= 65535
cryptogenesis/peer_tls.py | 64 | or len(self.alternate_pins) > 1
cryptogenesis/peer_tls.py | 162 | if self.framed_context is None or type(path) is not str or len(path) > 100 or not READ_PATH.fullmatch(path):
cryptogenesis/peer_tls.py | 174 | if type(path) is not str or len(path) > 100 or not READ_PATH.fullmatch(path):
cryptogenesis/peer_tls.py | 190 | if not 1 <= size <= maximum:
cryptogenesis/peer_tls.py | 226 | if type(peers) is not dict or not 1 <= len(peers) <= 32:
cryptogenesis/peer_tls.py | 240 | if (type(observers) is not list or len(observers) > 32 or not all(_pinned(pin) for pin in observers)
cryptogenesis/peer_wire.py | 10 | PIN_BYTES = 193  # Two 384-bit hex digests and the separator.
cryptogenesis/peer_wire.py | 46 | if size > MAX_BYTES:
cryptogenesis/peer_wire.py | 56 | if not 1 <= size <= 100:
cryptogenesis/peer_wire.py | 65 | if type(data) is not bytes or not 1 <= len(data) <= MAX_BYTES:
cryptogenesis/pin_floor.py | 18 | MAX_CHALLENGE_SECONDS = 300
cryptogenesis/pin_floor.py | 248 | if len(args.response) > 8:
cryptogenesis/pkcs11.py | 24 | RSA_BYTES = 384
cryptogenesis/pkcs11.py | 25 | MAX_PIN = 64
cryptogenesis/pkcs11.py | 87 | if type(uri) is not str or len(uri) > 160 or not uri.startswith("pkcs11:") or "?" in uri:
cryptogenesis/pkcs11.py | 140 | if size < 128:
cryptogenesis/pkcs11.py | 147 | if len(modulus) != RSA_BYTES or modulus[0] < 128 or exponent != b"\x01\x00\x01":
cryptogenesis/pkcs11.py | 178 | if type(message) is not bytes or not 1 <= len(message) <= crypto.MAX_MESSAGE_BYTES:
cryptogenesis/pkcs11.py | 220 | if type(pin) is not bytearray or not 1 <= len(pin) <= MAX_PIN:
cryptogenesis/pkcs11.py | 280 | if not 1 <= len(data) <= MAX_PIN:
cryptogenesis/policy_foundry.py | 15 | FLOOR = 2
cryptogenesis/portfolio_dependencies.py | 96 | guaranteed_overlap = len(captured) < 2 * quorum - len(validators)
cryptogenesis/portfolio_dependencies.py | 143 | if len(requested) > 32 or any(type(value) is not int or not 0 <= value <= 10000 for value in requested):
cryptogenesis/public_explorer.py | 213 | if quantity and 1 <= number <= 1024 and holder in owners:
cryptogenesis/public_observations.py | 29 | MAX_SOURCE_BYTES = 768 * 1024
cryptogenesis/public_observations.py | 45 | if type(loopback_proxy_port) is not int or not 1 <= loopback_proxy_port <= 65535:
cryptogenesis/public_observations.py | 59 | if not data or len(data) > MAX_SOURCE_BYTES:
cryptogenesis/public_observations.py | 79 | if (type(payload) is not bytes or not 1 <= len(payload) <= MAX_SOURCE_BYTES
cryptogenesis/readiness_review.py | 16 | INPUT_LIMIT = 32 * 1024
cryptogenesis/readiness_review.py | 48 | if (type(items) is not list or not 1 <= len(items) <= limit
cryptogenesis/readiness_review.py | 75 | if type(fault_limit) is not int or not 0 <= fault_limit <= 3 or type(budget) is not int or budget < 0:
cryptogenesis/readiness_review.py | 80 | if type(alternatives) is not list or not 1 <= len(alternatives) <= 4:
cryptogenesis/regeneration.py | 64 | if len(receipt["committed_nodes"]) < 3:
cryptogenesis/regeneration.py | 140 | len(certificate) >= 3 and all(RESERVE in bundle for bundle in certificate.values()))
cryptogenesis/regeneration.py | 144 | check("reserve signs post-retirement consensus", len(confirm_certificate) >= 3
cryptogenesis/regenesis_model.py | 43 | {"lost": family, "still_available": len(eligible - {family}) >= 2}
cryptogenesis/regenesis_model.py | 47 | len(fault & eligible) >= 2 for fault in subsets(eligible, 1)
cryptogenesis/research.py | 29 | MAX_DOCUMENT_BYTES = 256 * 1024
cryptogenesis/research.py | 30 | MAX_JOURNAL_BYTES = 16 * 1024 * 1024
cryptogenesis/research.py | 31 | MAX_RECORDS = 10_000
cryptogenesis/research.py | 32 | MAX_INTEGER = (1 << 63) - 1
cryptogenesis/research.py | 51 | if len(text) > 20:
cryptogenesis/research.py | 64 | if depth > 16:
cryptogenesis/research.py | 73 | if len(value) > 16_384:
cryptogenesis/research.py | 81 | if len(value) > 512:
cryptogenesis/research.py | 87 | if len(value) > 512 or any(type(key) is not str for key in value):
cryptogenesis/research.py | 90 | if len(key) > 128:
cryptogenesis/research.py | 102 | if len(encoded) > MAX_DOCUMENT_BYTES:
cryptogenesis/research.py | 118 | if len(raw) > MAX_DOCUMENT_BYTES:
cryptogenesis/research.py | 196 | _integer(objective["min_improvement_bps"], "minimum improvement", 1, 1_000_000)
cryptogenesis/research.py | 200 | if type(guardrails) is not list or len(guardrails) > 32:
cryptogenesis/research.py | 211 | if type(cases) is not list or not 1 <= len(cases) <= 128:
cryptogenesis/research.py | 239 | if type(metrics) is not dict or len(metrics) > 64:
cryptogenesis/research.py | 245 | if type(cases) is not dict or len(cases) > 256:
cryptogenesis/research.py | 411 | if len(data) > MAX_JOURNAL_BYTES:
cryptogenesis/research.py | 416 | if len(lines) > MAX_RECORDS:
cryptogenesis/research.py | 460 | if len(records) >= MAX_RECORDS:
cryptogenesis/research.py | 478 | if information.st_size + len(encoded) > MAX_JOURNAL_BYTES:
cryptogenesis/research_quarantine.py | 27 | FILE_LIMIT = 512 * 1024
cryptogenesis/research_quarantine.py | 94 | if len(data) > FILE_LIMIT:
cryptogenesis/research_quarantine.py | 169 | if type(generators) is not list or not 1 <= len(generators) <= 16:
cryptogenesis/research_quarantine.py | 201 | or type(observations) is not dict or len(observations) > 10
cryptogenesis/research_quarantine.py | 212 | if (payload["schema"] != program.PROGRAM_SCHEMA or type(nodes) is not list or not 1 <= len(nodes) <= 2047
cryptogenesis/round_handover.py | 77 | len(state.finalizable) > 1 for state in states
cryptogenesis/sdk.py | 11 | ACCOUNT_RECORD = "cryptogenesis.native-account-page.v1"
cryptogenesis/snapshot_account_queries.py | 10 | MAX_SNAPSHOT_ACCOUNT_REQUESTS = 128
cryptogenesis/snapshot_account_queries.py | 11 | MAX_SNAPSHOT_ACCOUNT_WITNESSES = 1024
cryptogenesis/snapshot_account_queries.py | 12 | MAX_SNAPSHOT_ACCOUNT_WITNESS_BYTES = 16 * 1024 * 1024
cryptogenesis/snapshot_account_queries.py | 38 | if type(keys) not in (tuple, list) or not 1 <= len(keys) <= MAX_SNAPSHOT_ACCOUNT_REQUESTS:
cryptogenesis/snapshot_account_queries.py | 59 | if type(raw) is not bytes or not 1 <= len(raw) <= limit:
cryptogenesis/sovereign_pq.py | 27 | MAX_ARCHIVE_BYTES = 100 * 1024 * 1024
cryptogenesis/sovereign_pq.py | 28 | MAX_EXTRACTED_BYTES = 100 * 1024 * 1024
cryptogenesis/sovereign_pq.py | 30 | DOCKER_MEMORY_BYTES = 2 * 1024**3
cryptogenesis/sovereign_pq.py | 31 | DOCKER_TMP_BYTES = 128 * 1024**2
cryptogenesis/sovereign_pq.py | 51 | if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_ARCHIVE_BYTES:
cryptogenesis/sovereign_pq.py | 288 | if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_CHILD_FILE:
cryptogenesis/sovereign_pq_process.py | 17 | MAX_VIRTUAL_MEMORY = 2 * 1024**3
cryptogenesis/sovereign_pq_process.py | 18 | MAX_CHILD_FILE = 128 * 1024**2
cryptogenesis/sovereign_research.py | 68 | if (len(lines) < 3 or len(lines) > 10002
cryptogenesis/sovereign_research.py | 69 | or any(not line.endswith(b"\n") or len(line) > MAX_BYTES + 1 for line in lines)):
cryptogenesis/sovereign_research.py | 158 | if (type(signatures) is not list or not 1 <= len(signatures) <= MAX_CALLS
cryptogenesis/sovereign_research.py | 597 | if not 1 <= args.poll_count <= 20 or not 30 <= args.poll_interval <= 3600:
cryptogenesis/sparse_store.py | 57 | if not 0 <= node.height <= height <= 256:
cryptogenesis/sparse_store.py | 69 | if type(height) is not int or not 0 <= height <= 256:
cryptogenesis/state_pages.py | 16 | JOB_PAGE_SIZE = 16
cryptogenesis/state_pages.py | 22 | PAGE_SIZE = 16
cryptogenesis/state_pages.py | 24 | VALIDATOR_RESERVATION_COUNT = "validator_reservation_count"
cryptogenesis/state_pages.py | 26 | TERMINAL_SCHEMAS = {POOLED_COMPUTE_SCHEMA: "cryptogenesis.paged-state.terminal.v1",
cryptogenesis/state_pages.py | 30 | TERMINAL_BASE = {value: key for key, value in TERMINAL_SCHEMAS.items()}
cryptogenesis/state_pages.py | 31 | TERMINAL_SECTION = ("retired_jobs", PAGE_SIZE, 0)
cryptogenesis/state_pages.py | 32 | MAX_ACCOUNTS = 32_768
cryptogenesis/state_pages.py | 33 | MAX_PAGES = MAX_ACCOUNTS // PAGE_SIZE
cryptogenesis/state_pages.py | 302 | if (type(pages) is not int or not 1 <= pages <= MAX_PAGES or type(count) is not int
cryptogenesis/state_pages.py | 333 | if type(count) is not int or count < 1:
cryptogenesis/submission.py | 26 | MAX_ENVELOPE = 128 * 1024
cryptogenesis/submission.py | 27 | MAX_PENDING = 1024
cryptogenesis/submission.py | 28 | MAX_ACTIVE = 8
cryptogenesis/submission.py | 30 | ACCOUNT_OPERATIONS = {
cryptogenesis/submission.py | 36 | ACCOUNT = re.compile(r"/v1/accounts/([A-Za-z0-9][A-Za-z0-9_.:-]{0,63})")
cryptogenesis/submission.py | 39 | MAX_SETTLEMENT_BLOCKS = 12
cryptogenesis/submission.py | 159 | if (len(raw) > MAX_ENVELOPE or type(body) is not dict or type(body.get("kind")) is not str
cryptogenesis/submission.py | 418 | if not 1 <= len(accounts) <= 12 or len(set(accounts)) != len(accounts):
cryptogenesis/submission.py | 565 | if len(self.path) > 1600:
cryptogenesis/transport_renewal.py | 24 | MAX_STEPS = 8
cryptogenesis/transport_renewal.py | 25 | MAX_APPROVAL_SECONDS = 7 * 24 * 3600
cryptogenesis/transport_renewal.py | 61 | _integer(statement["revision"], 1, MAX_STEPS, "transport rotation revision")
cryptogenesis/transport_renewal.py | 86 | if len(approvers) not in (4, 7) or type(config["quorum"]) is not int or config["quorum"] != (2 * len(approvers)) // 3 + 1:
cryptogenesis/transport_renewal.py | 126 | if type(entries) is not list or len(entries) > MAX_STEPS:
cryptogenesis/upgrade_review.py | 12 | BOUND = "approval-set-review-v2"
cryptogenesis/upgrade_review.py | 41 | if type(names) is not list or not 3 <= len(names) <= 7:
cryptogenesis/upgrade_review.py | 47 | if members is not None and (len(names) < 2 * len(members) // 3 + 1 or set(names) - members.keys()):
cryptogenesis/validator_compensation.py | 13 | MAX_ADMISSION_BYTES = 512 * 1024
cryptogenesis/validator_registry.py | 20 | MAX_COMMITTEE_SIZE = 128
cryptogenesis/validator_registry.py | 122 | if self._root is not None and self._root.count >= MAX_INT:
cryptogenesis/validator_registry.py | 184 | or type(proof["path"]) is not list or len(proof["path"]) > 256):
cryptogenesis/validator_registry.py | 257 | maximum = 1 << 256
cryptogenesis/validator_registry.py | 270 | if (not _integer(size, 4, min(population, MAX_COMMITTEE_SIZE)) or not _integer(epoch, 1, MAX_INT)
cryptogenesis/validator_registry_governance.py | 113 | if type(registry["count"]) is not int or registry["count"] < 1 or not _pin(registry["root"]):
cryptogenesis/wallet.py | 100 | if type(raw) is not dict or not 1 <= len(raw) <= len(SUPPORTED_ALGORITHMS):
cryptogenesis/wallet.py | 108 | if type(item["private_pem"]) is not str or not item["private_pem"].isascii() or len(item["private_pem"]) > 32768:
cryptogenesis/wallet_app.py | 41 | _DECIMAL_LENGTH = re.compile(r"[0-9]{1,7}")
cryptogenesis/wallet_app.py | 46 | if type(value) is not str or not 1 <= len(value) <= 5464:
cryptogenesis/wallet_app.py | 439 | if type(data["proposal"]) is not str or len(data["proposal"]) > 2048:
cryptogenesis/wallet_app.py | 606 | if data["job"] or type(raw) is not str or not 1 <= len(raw.encode("utf-8")) <= 32 * 1024:
cryptogenesis/wallet_app.py | 816 | if type(items) is not list or not 1 <= len(items) <= 2:
cryptogenesis/wallet_app.py | 847 | if type(batches) is not list or not 1 <= len(batches) <= 4:
cryptogenesis/wallet_evm_address.py | 97 | MAX_PAYMENT_ADDRESS = 384
cryptogenesis/wallet_evm_address.py | 112 | if type(value) is not str or len(value) > MAX_PAYMENT_ADDRESS:
cryptogenesis/wallet_local.py | 28 | if name not in entries and len(entries) >= 128:
cryptogenesis/wallet_sdk.py | 35 | if type(value) is not str or len(value) > 38 or not re.fullmatch(r"(?:0\|[1-9][0-9]*)(?:\.[0-9]+)?", value):
cryptogenesis/wallet_sdk.py | 304 | _integer(limit, 1, 48, "activity page length")
cryptogenesis/wallet_sdk.py | 346 | if (type(url) is not str or not url.isascii() or not 1 <= len(url) <= 512
cryptogenesis/wallet_sdk.py | 353 | or (parsed.port is not None and parsed.port < 1)):
cryptogenesis/wallet_sdk.py | 366 | while monotonic() < deadline and len(raw) <= MAX_BYTES:
cryptogenesis/wallet_update.py | 70 | if not 3 <= len(signers) <= 7:
cryptogenesis/wallet_update.py | 110 | _integer(target["size"], 1, 512 * 1024 * 1024, "wallet package bytes")
cryptogenesis/wallet_update.py | 154 | if type(value) is not str or not 1 <= len(value) <= 512 or not value.isascii() or any(

