"""Disposable dual-network NODE/WALLET qualification on the exact stock core.

No public listener, real identity, financial authority, deployed Genesis, or
cloud operation. All private TEST material and stores are temporary; output
contains only aggregate results. Only --authority exercises the separate disposable authority profile.
"""
from argparse import ArgumentParser
from contextlib import closing
import json
import hashlib
from pathlib import Path
import subprocess
import secrets
import sys
import tarfile
from tempfile import TemporaryDirectory

STOCK = "f7cd5edd2b927041df41a9d539f809f12424e3ea"


def require(condition, label):
    if not condition:
        raise RuntimeError(label)


def refused(call, label):
    try:
        call()
    except ValueError:
        return
    raise RuntimeError("Required refusal did not occur: " + label)


def exercise(stock, root, browser=False, ipfs=None, repo=None, revision=None):
    sys.path.insert(0, str(stock))
    from cryptogenesis import backup, codec, ledger, wallet, wallet_sdk
    from cryptogenesis.node import Store
    from qualification.native_history import NativeHistory, restore
    from qualification.unified_network import StandardCrypto
    from qualification.unified_rules import StandardNativeLedger
    from qualification.wallet_journey import SealingFixture
    for module in (ledger, wallet, wallet_sdk):
        require(Path(module.__file__).resolve().is_relative_to(stock), "wrong stock module")

    class Keyless(StandardCrypto):
        def generate(self, *args, **kwargs):
            raise RuntimeError("observer generated a key")

        def sign(self, *args, **kwargs):
            raise RuntimeError("observer signed")

    crypto = StandardCrypto()
    roles = tuple("seat-" + str(n) for n in range(4))
    payees = tuple("payee-" + str(n) for n in range(4))
    governors = tuple("governor-" + str(n) for n in range(4))
    candidate = {"frontier-reserve": 500_000_000_000_000_000,
                 "network-security": 200_000_000_000_000_000,
                 "ecosystem": 150_000_000_000_000_000,
                 "treasury": 97_800_000_000_000_000,
                 "founder": 52_200_000_000_000_000}
    community = {"founder": 10_000, "ecosystem": 0}

    decision = {}
    if revision:
        sys.path.insert(1, str(Path(__file__).resolve().parent))
        import authority_drill as drill
        import peer_trial

    def lane(label, allocation, decimals):
        path = root / label
        path.mkdir(mode=0o700)
        names = (*allocation, *payees, "fees", *roles, *governors)
        governed = revision and decimals == 9
        if governed:
            names += (drill.HOLDER, drill.NEXT)
        keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for name in names
                if not (governed and name == "founder")}
        policy = {name: ledger.make_policy(key.values()) for name, key in keys.items()}
        if governed:
            lock = path / "disposable-owner.lock"
            lock.touch(mode=0o600, exist_ok=False)
            def owner(mode, data):
                return codec.loads(subprocess.check_output([
                    sys.executable, "-I", "-B", str(Path(__file__).with_name("disposable_owner.py")),
                    str(stock), str(lock), mode], input=codec.canonical(data), timeout=90))
            phrase = secrets.token_hex(32)
            original = owner("create", {"phrase": phrase})
            policy["founder"] = original["policy"]
        genesis = ledger.make_genesis(
            {name: {"balance": allocation.get(name, 0), "policy": policy[name]}
             for name in (*allocation, *payees, "fees")},
            {name: policy[name] for name in roles}, **(drill.enrollment(policy) if governed else {"name": "Disposable " + label}),
            pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
            governors={name: policy[name] for name in governors},
            native_asset={"symbol": "TEST", "decimals": decimals},
            native_fees={"collector": "fees", "transfer": 9, "registration": 14},
            validator_economics={"share_bps": 3333, "payees": dict(zip(roles, payees, strict=True))})
        chain = StandardNativeLedger(genesis, crypto)
        if not governed:
            phrase = "disposable fixture only - no real credential"
            encrypted = backup._seal(codec.canonical(wallet.wallet_document(keys["founder"])), phrase)
            vault = wallet_sdk.Vault(path / "wallet", crypto)
            vault.restore("owner", encrypted, phrase)
            require(vault.policy("owner") == policy["founder"], "wallet restore identity")
        # Exact decimal parsing and review, including the network-bound receive address.
        amount = wallet_sdk.parse_display_amount("0.000000001" if decimals else "1", decimals)
        proposed = {"schema": wallet_sdk.TRANSFER_HANDOFF, "chain_id": chain.chain_id,
                    "actor": "founder", "recipient": wallet_sdk.address(chain.chain_id, "ecosystem"),
                    "amount": str(amount), "fee": "9"}
        planned = wallet_sdk.prepare_transfer_handoff(chain, proposed, "founder")
        approved = planned["review"]["request_id"]
        if governed:
            fragments = owner("restore", {"phrase": phrase, "genesis": genesis, "chain": chain.chain_id,
                                          "backup": original["backup"], "approved": approved})
            del original, phrase
            decision.update(disposable_wallet_process_replacement=True,
                            local_lock_contention_refused=True, independent_custody="UNPROVEN")
        else:
            fragments = vault.prove("owner", phrase, chain, planned["request"], approved, "authorize")
        signed = wallet_sdk.assemble(chain, planned["request"], approved, fragments)
        if governed:
            fixture, decisions = peer_trial.handover(path / "peers", chain, keys, roles, governors,
                                                     signed, revision, Keyless)
            decision.update(decisions)
        else:
            fixture = SealingFixture(chain, roles, keys)
            fixture.include(signed["envelope"])
        final = fixture.ledger
        require(final.quorum == 3 and final.height == (7 if governed else 1), "native settlement")
        observer_path = path / "observer"
        # Restore using the real NODE storage class, then close and reopen without keys.
        fetch = lambda height: fixture.seals[height - 1]
        with closing(NativeHistory(genesis, chain.chain_id, fetch, backend=Keyless())) as reader:
            restore(reader, final.height, final.tip, observer_path)
            receipt = wallet_sdk.certify(reader.blocks, signed["id"])
            require(receipt and receipt["chain_id"] == chain.chain_id
                    and receipt["state"] == "verified" and receipt["block_id"] == reader.tip_at(1),
                    "wallet receipt from verified native history")
        with closing(Store(observer_path, genesis, crypto=Keyless())) as reopened:
            require(reopened.ledger.state_commitment() == final.state_commitment(), "cold NODE recovery")
            require(reopened.ledger.height == final.height and reopened.validator is None, "keyless observer identity")
            require(reopened.db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "NODE integrity")
            require(sum(a["balance"] for a in reopened.ledger.state["accounts"].values()) == sum(allocation.values()),
                    "supply conservation")
            require(reopened.ledger.state["accounts"]["founder"]["balance"] == allocation["founder"] - 10,
                    "exact payment and fee")
        refused(lambda: final.prepare_block([signed["envelope"]]), "duplicate payment")
        if browser:
            # Bridge actual native proof packets to the repository browser verifier.
            # Only disposable public proofs cross this interface, never private keys.
            from cryptogenesis import archive, history, history_renewal, submission, wallet_network
            now = 1000  # synthetic witness time only
            if governed:
                witness_policy, bundle = drill.witnesses(path, final, fixture.seals, crypto, now)
                pin = history.policy_digest(witness_policy)
                decision.update(audited_witness_transitions=2, witness_clock="synthetic")
            else:
                witness_policy, witnesses = history_renewal._fixture_policy(
                    chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, crypto)
                pin = history.policy_digest(witness_policy)
                archive_path = path / "public-history.jsonl"
                archive.write_archive(archive_path, genesis,
                                      [seal["native_block"] for seal in fixture.seals])


                statement = history.create_statement(archive_path, witness_policy, pin,
                    expected_tip=final.tip, issued_at=now, valid_until=now + 60, backend=Keyless())
                bundle = history.assemble([
                    history._sign(name, witnesses[name], statement, witness_policy, crypto)
                    for name in sorted(witnesses)[:2]])
            profile = {"schema": wallet_network.PROFILE, "chain_id": chain.chain_id,
                       "genesis": genesis, "witness_policy": witness_policy,
                       "witness_pin": pin, "minimum_height": 1}
            profile_pin = wallet_network.profile_pin(profile)
            require(wallet_network.inspect_profile(profile, profile_pin) == "research",
                    "native TEST profile")
            checkpoint = submission.browser_checkpoint(final, bundle,
                ["founder", "ecosystem"], at_unix=now)
            settlement = submission.browser_settlement(final, bundle,
                lambda h: fixture.seals[h-1]["native_block"]["body"], signed["id"], at_unix=now)
            packet = {"profile": profile, "profile_pin": profile_pin, "now": now,
                      "checkpoint": checkpoint, "settlement": settlement,
                      "expected_id": signed["id"], "expected_tip": final.tip}
            (path / "browser-fixture.json").write_bytes(codec.canonical(packet))
        # Return only locally scoped public fixture objects, never serialized to the receipt.
        return chain, final, fixture.seals, signed, proposed, observer_path, policy

    c, cfinal, cseals, csigned, cproposal, cstore, cpol = lane("constitutional", candidate, 9)
    m, mfinal, mseals, msigned, mproposal, mstore, mpol = lane("community-comparison", community, 0)
    require(c.chain_id != m.chain_id and cpol["founder"] != mpol["founder"], "distinct trust roots and custody")
    for target, source, other_signed, other_proposal, target_store, source_seals in (
            (c, m, msigned, mproposal, cstore, mseals),
            (m, c, csigned, cproposal, mstore, cseals)):
        refused(lambda: wallet_sdk.prepare_transfer_handoff(target, other_proposal, "founder"),
                "cross-network wallet handoff")
        refused(lambda: target.prepare_block([other_signed["envelope"]]), "cross-network payment")
        refused(lambda: Store(target_store, source.genesis, crypto=Keyless()), "wrong genesis in NODE store")
        refused(lambda: NativeHistory(target.genesis, source.chain_id, lambda h: source_seals[h - 1],
                                     backend=Keyless()), "wrong independent origin pin")
        with closing(NativeHistory(target.genesis, target.chain_id, lambda h: source_seals[h - 1],
                                   backend=Keyless())) as wrong:
            refused(lambda: wrong.advance(1, ledger.block_id(source_seals[0]["native_block"]["body"])),
                    "wrong-network native proof")
            require(wrong.ledger.height == 0, "failed proof advanced verified history")
    with closing(NativeHistory(c.genesis, c.chain_id, lambda h: cseals[h - 1],
                               backend=Keyless())) as reader:
        reader.advance(cfinal.height, cfinal.tip)
        require(wallet_sdk.certify(reader.blocks, msigned["id"]) is None, "foreign receipt appeared")
    with closing(NativeHistory(m.genesis, m.chain_id, lambda h: mseals[h - 1],
                               backend=Keyless())) as reader:
        reader.advance(1, mfinal.tip)
        require(wallet_sdk.certify(reader.blocks, csigned["id"]) is None, "foreign receipt appeared")
    ipfs_result = None
    if ipfs:
        from importlib.util import module_from_spec, spec_from_file_location
        transport_spec = spec_from_file_location("constitutional_ipfs",
            repo / "research/genesis_test/constitutional_testnet/qualify_ipfs.py")
        transport = module_from_spec(transport_spec)
        transport_spec.loader.exec_module(transport)
        # Both lane objects are freshly generated disposable TEST data.
        public, pins, wallet_pins, recovered = {}, {}, {}, set()
        if browser:
            spec = spec_from_file_location("recovered_wallet", Path(__file__).with_name("recovered_wallet.py"))
            recovery = module_from_spec(spec)
            spec.loader.exec_module(recovery)
        for name, initial, final, seals, signed in (
            ("constitutional", c, cfinal, cseals, csigned),
            ("community-comparison", m, mfinal, mseals, msigned),
        ):
            # Separate bounded canonical records, including multi-height histories.
            history_bytes = b"\n".join(codec.canonical(row) for row in [initial.genesis, *seals])
            if browser:
                local = root / name / "browser-fixture.json"
                proof = local.read_bytes()
                wallet_pins[name] = hashlib.sha256(proof).digest()
                local.unlink()
                # Length framing preserves exact canonical bytes and independent size limits.
                public[name] = len(history_bytes).to_bytes(8, "big") + history_bytes + proof
            else:
                public[name] = history_bytes
            pins[name] = (initial.chain_id, final.tip, final.state_commitment(), signed["id"],
                          final.height, ledger.block_id(seals[0]["native_block"]["body"]),
                          sum(a["balance"] for a in final.state["accounts"].values()))

        def replay(name, data):
            chain_pin, tip, state_pin, txid, height, first, supply = pins[name]
            require(name not in recovered, "duplicate recovery")
            if browser:
                end = 8 + int.from_bytes(data[:8], "big")
                require(8 < end < len(data), "invalid recovery frame")
                data, proof = data[8:end], data[end:]
            records = data.split(b"\n")
            require(len(records) == height + 1, "wrong archive length")
            packet = {"genesis": codec.loads(records[0]), "seals": [codec.loads(r) for r in records[1:]]}
            with closing(NativeHistory(packet["genesis"], chain_pin,
                    lambda h: packet["seals"][h-1], backend=Keyless())) as reader:
                destination = root / name / "ipfs-observer"
                restore(reader, height, tip, destination)
                require(reader.ledger.state_commitment() == state_pin, "IPFS replay state")
                require(sum(a["balance"] for a in reader.ledger.state["accounts"].values()) == supply,
                        "IPFS replay conserved supply")
                require(wallet_sdk.certify(reader.blocks, txid)["block_id"] == first, "IPFS native receipt")
            request = {"genesis": packet["genesis"], "pins": {
                "chain": chain_pin, "tip": tip, "height": height, "state": state_pin,
                "supply": supply, "receipt_height": 1, "receipt_block": first, "transaction": txid}}
            readback = codec.loads(subprocess.check_output([
                sys.executable, "-I", "-B", str(Path(__file__).with_name("cold_observer.py")),
                str(stock), str(destination)], input=codec.canonical(request), timeout=90))
            require(readback == {"chain_id": chain_pin, "block_id": first, "id": txid,
                                 "height": 1, "state": "verified"}, "cold observer receipt mismatch")
            if browser:
                recovery.recover(root / name / "browser-fixture.json", proof, wallet_pins[name],
                                 readback["chain_id"], tip, readback["id"])
            recovered.add(name)

        ipfs_result = transport.exercise_ipfs(repo, root, ipfs, public, replay)
        require(recovered == set(pins), "incomplete independent reader recovery")

    result = {"schema": "sovereign.constitutional-testnet.stack-fixture.v1", "source_revision": STOCK,
            "scope": "two disposable native TEST fixtures, not the live Community chain or constitutional authority",
            "native_test_payments": 2, "wallet_encrypted_restore": "2/2 PASS", "native_finality": "3-of-4",
            "receipt_verification": "2/2 PASS", "keyless_cold_node_restore": "2/2 PASS",
            "supply_atoms": {"constitutional_fixture": "1000000000000000000", "community_comparison": "10000"},
            "cross_network_handoff_payment_store_pin_proof_receipt": "12/12 REFUSED",
            "duplicate_payment": "2/2 REFUSED", "public_launch": False, "financial_activation": False,
            "constitutional_authority": "HOLD", "public_network_or_browser": "NOT TESTED",
            "ipfs_and_discovery": "NOT TESTED", "operational_keys_exported": False}
    if revision:
        require(decision.get("height") == cfinal.height, "missing constitutional rehearsal")
        result.update(native_authority_drill=decision, source_revision=revision, native_test_payments=3,
                      schema="sovereign.constitutional-testnet.native-rehearsal.v888.1")
    if ipfs_result is not None:
        result["ipfs_and_discovery"] = "private peer retrieval PASS; public discovery NOT TESTED"
        result["ipfs_peer_qualification"] = ipfs_result
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--browser", action="store_true", help="verify disposable native packets using the browser JS modules")
    parser.add_argument("--browser-ui", action="store_true", help="also exercise the packaged offline Chromium wallet")
    parser.add_argument("--chromium", help="optional explicit Chromium executable")
    parser.add_argument("--ipfs", type=Path, help="exact authenticated Kubo v0.43.2 linux-amd64 binary for private loopback proof retrieval")
    parser.add_argument("--authority", action="store_true",
                        help="rehearse TEST-only succession from the candidate commit instead of stock")
    parser.add_argument("--soak-seconds", type=int, default=0,
                        help="additional independent disposable four-peer history, elapsed seconds")
    parser.add_argument("--recovery-regression", action="store_true",
                        help="exercise all four seats through the height-120 cold restart")
    args = parser.parse_args()
    if args.recovery_regression and not args.soak_seconds:
        parser.error("--recovery-regression needs an elapsed trial")
    if args.soak_seconds < 0 or (args.soak_seconds and not args.authority):
        parser.error("elapsed peer trial requires --authority and positive seconds")
    revision = subprocess.check_output(["git", "-C", str(args.repo.resolve()), "rev-parse", "HEAD"],
                                       text=True).strip() if args.authority else None
    if args.browser_ui and not args.browser:
        parser.error("--browser-ui requires --browser")
    with TemporaryDirectory(prefix="constitutional-stack-") as tmp:
        root = Path(tmp)
        stock = root / "stock"
        stock.mkdir()
        archive = root / "stock.tar"
        with archive.open("wb") as stream:
            subprocess.run(["git", "-C", str(args.repo.resolve()), "archive", revision or STOCK,
                            "cryptogenesis", "qualification", "sovereign_compute"], stdout=stream, check=True)
        with tarfile.open(archive) as bundle:
            bundle.extractall(stock, filter="data")
        if revision:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import build_authority
            tested = build_authority.build(stock, installed=True)
        result = exercise(stock, root, browser=args.browser, ipfs=args.ipfs, repo=args.repo.resolve(), revision=revision)
        if revision:
            result["native_variant_sha256"] = tested
            if args.soak_seconds:
                import peer_trial
                options = {"minimum_height": 122, "pause": 0} if args.recovery_regression else {}
                result["elapsed_trial"] = peer_trial.run(root / "elapsed", args.soak_seconds, revision, **options)
        if args.browser:
            script = args.repo.resolve() / "research/genesis_test/constitutional_testnet/verify_browser.mjs"
            output = subprocess.check_output(["node", str(script),
                str(root / "constitutional/browser-fixture.json"),
                str(root / "community-comparison/browser-fixture.json")], text=True)
            result["browser_module_qualification"] = json.loads(output)
            if args.browser_ui:
                from importlib.util import module_from_spec, spec_from_file_location
                ui_spec = spec_from_file_location("constitutional_browser_ui",
                    args.repo.resolve() / "research/genesis_test/constitutional_testnet/qualify_browser_ui.py")
                ui = module_from_spec(ui_spec)
                ui_spec.loader.exec_module(ui)
                result["browser_ui_qualification"] = ui.exercise_ui(args.repo.resolve(), root, args.chromium)
        if args.ipfs and args.browser:
            require(result["browser_module_qualification"]["verified_receipts"] == 2,
                    "missing JS receipt")
            if args.browser_ui:
                ui = result["browser_ui_qualification"]
                require(ui["verified_receipts"] == 4 and ui["languages"] == ["en-CA", "fr-CA"]
                        and ui["cross_network_receipt_or_profile_refusals"] == 6,
                        "missing offline bilingual proof")
            result["integrated_recovery"] = {
                "fresh_observer_processes": 2,
                "origin_offline": True, "cold_ipfs_observers": 2, "restored_wallet_packets": 2,
                "scope": "disposable TEST only; offline proofs; synthetic witness clock",
                "live_qualification": "HOLD", "authorization": "NONE"}
        with archive.open("rb") as stream:
            result["base_archive_sha256" if revision else "stock_archive_sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
        print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
