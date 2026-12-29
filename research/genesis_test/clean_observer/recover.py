"""Keyless recovery drill for the disposable native authority or browser fixture."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from hashlib import sha256
from importlib.metadata import version
import json
from multiprocessing import get_context
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from cryptogenesis import history, sdk, submission, wallet, wallet_sdk
from cryptogenesis.codec import canonical, loads
from qualification.checkpoint_sync import Follower, page_name, publish, state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_network import StandardCrypto
from qualification.verify_browser_interruption import verify


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def reviewed(path, digest):
    raw = path.read_bytes()
    need(sha256(raw).hexdigest() == digest, "retained record digest differs")
    return loads(raw)


def prepare(kind, folder, pins, target):
    """Recreate the baseline from full seals. Send only the snapshot and suffix."""
    read = wallet.read_json
    if kind == "browser":
        txid = pins["certified_payment"]["id"]
        need(pins["interrupted_payment"] is True and pins["submitted_ids"] == [txid],
             "expected the one-dispatch interruption fixture")
        need(canonical(read(folder / "receipt.json")) == canonical(pins["certified_payment"]),
             "retained payment differs")
        replay = verify(folder, pins["profile_pin"], txid, pins["recent_verified_at"],
                        archive_sha256=pins["aged_out_archive_verification"]["archive_sha256"],
                        archive_at=pins["archive_verified_at"])
        profile = read(folder / "profile.json")
        genesis, policy, pin = (profile[key] for key in ("genesis", "witness_policy", "witness_pin"))
        bundle = read(folder / "settlement.json")["checkpoint"]
        base, end = 4, 15
        chain, start, stop = pins["test_chain"], replay["tip"], replay["final_tip"]
        need(stop == pins["tip"] and pins["height"] == end and pins["balance"] == replay["payer_remaining"]
             and pins["supply_before"] == replay["supply_before"] and pins["supply_after"] == replay["supply_after"],
             "retained browser head, balance or supply differs")
        seals = seal_reader(folder / "rounds")
        observed = pins["recent_verified_at"]
    else:
        genesis, policy = (read(folder / name) for name in ("genesis.json", "witness-policy.json"))
        pin, bundle = pins["witness_policy"], read(folder / "witness-bundle.json")
        base, end = 2, 6
        chain = pins["cutover"]["chain_id"]
        start, stop = pins["cutover"]["block_id"], pins["terminal"]["block_id"]
        seals = seal_reader(folder / "seals")
        observed = bundle["statement"]["issued_at"]

    need("financial_authority" not in genesis, "disposable TEST only")
    history.require_dual_family_witnesses(policy)
    anchor, witnesses = history.authenticate(policy, pin, bundle, at_unix=observed,
                                             minimum_height=base, backend=StandardCrypto())
    need((anchor["chain_id"], anchor["height"], anchor["block_id"]) == (chain, base, start),
         "witnessed cutover differs")
    with closing(NativeHistory(genesis, chain, seals, witness_keys=witnesses)) as full:
        prior, _ = full.advance(base, start)
        manifest = publish(prior, target / "snapshot")
        need(manifest["head"]["state_root"] == anchor["state_root"], "witnessed root differs")
        if kind == "authority":
            need(state_head(prior) == pins["cutover"], "cutover pin differs")
            txid = submission.transaction_id(full.blocks[0]["body"]["transactions"][0])
        before = wallet_sdk.certify(full.blocks, txid)
        need(before and before["height"] == base - 1, "expected a pre-checkpoint receipt")
        final, _ = full.advance(end, stop)
        if kind == "authority":
            need(state_head(final) == pins["terminal"], "terminal pin differs")
            need(final.state["retired_validators"] == ["validator-0"]
                 and "validator-0-successor" in final.state["validators"], "membership changed")
            need(prior.state["compute"]["jobs"]["verification-0"]["escrow"] == 15
                 and final.state["compute"]["jobs"]["verification-0"]["status"] == "settled",
                 "open job did not settle")
        for number in range(base + 1, end + 1):
            wallet.write_json(target / "suffix" / f"{number:08d}.json", seals(number))
        supply = sdk.native_supply(final)["total"]
        need(sdk.native_supply(prior)["total"] == supply, "supply changed")
        config = dict(chain=chain, pin=pin, base=base, observed=observed, receipt=before,
                      end=state_head(final), supply=supply)
        for name, value in (("genesis", genesis), ("policy", policy), ("bundle", bundle)):
            wallet.write_json(target / f"{name}.json", value)
        return config, [block["body"] for block in full.blocks[:base]]


def child(stage, root, cfg):
    read = wallet.read_json
    base, end = cfg["base"], cfg["end"]["height"]
    state = root / "observer"
    txid = cfg["receipt"]["id"]
    if stage == "restore":
        need(not state.exists() and not (root / "prefix").exists(), "expected clean storage")
    else:
        need((state / "history.sqlite3").is_file(), "missing recovered store")
    with Follower(state, read(root / "genesis.json"), cfg["chain"], read(root / "policy.json"),
                  cfg["pin"], minimum_height=base) as follower:
        if stage == "restore":
            snapshot = root / "snapshot"
            follower.bootstrap(read(root / "bundle.json"), read(snapshot / "manifest.json"),
                               lambda key: read(snapshot / "pages" / page_name(key)),
                               at_unix=cfg["observed"])
            need(follower.base_height == base and follower.archive_status()[0] == base, "unexpected prefix")
            suffix = seal_reader(root / "suffix")
            for height in range(base + 1, end + 1):
                follower.apply(suffix(height))
        need(state_head(follower.ledger) == cfg["end"]
             and sdk.native_supply(follower.ledger)["total"] == cfg["supply"],
             "recovered head or supply differs from full replay")
        if stage == "backfill":
            need(follower.archive_status()[0] == base, "backfill already present")

            def fetch(height):
                return read(root / "prefix" / f"{height}.json")

            def partial(height):
                if height == 1:
                    raise ConnectionError("isolated TEST interruption")
                return fetch(height)

            try:
                follower.backfill(partial, limit=base)
            except ConnectionError:
                need(follower.archive_status()[0] == base, "partial backfill escaped transaction")
            else:
                raise ValueError("missing interruption")
            follower.backfill(fetch, limit=base)
        with follower.certified_blocks(newest=True, include_archive=True) as blocks:
            records = list(blocks)
        need(state_head(follower.ledger) == cfg["end"], "backfill changed certified state")
        absent = stage == "restore"
        need([block["body"]["height"] for block in records] == list(range(end, base if absent else 0, -1)),
             "unexpected certified history range")
        count = sum(submission.transaction_id(tx) == txid
                    for block in records for tx in block["body"]["transactions"])
        need(count == (0 if absent else 1), "unexpected occurrence count")
        receipt = wallet_sdk.certify(records, txid)
        need(receipt == (None if absent else cfg["receipt"]), "original receipt differs")
        return dict(stage=stage, height=end, base=base, blocks=len(records), copies=count,
                    status="HOLD_MISSING_PREFIX" if absent else "VERIFIED_ORIGINAL_RECEIPT")


def run(kind, folder, pins):
    with TemporaryDirectory() as temp:
        root = Path(temp)
        cfg, bodies = prepare(kind, folder, pins, root)

        def launch(stage):
            # A new interpreter per phase, with no inherited connection or history object.
            with ProcessPoolExecutor(max_workers=1, mp_context=get_context("spawn")) as pool:
                return pool.submit(child, stage, root, cfg).result()

        results = [launch("restore")]
        for height, body in enumerate(bodies, 1):
            wallet.write_json(root / "prefix" / f"{height}.json", body)
        results.append(launch("backfill"))
        # Reopen using just the local database and original trust settings.
        for name in ("prefix", "bundle.json", "suffix", "snapshot"):
            (root / name).rename(root / ("offline-" + name))
        results.append(launch("reopen"))
        return dict(fixture=kind, installed=version("cryptogenesis-omega-constitutional-test"),
                    scope="historical TEST, three reader processes on one host", stages=results,
                    field_acceptance=False, dispatches_by_checker=0, partial_backfill_rolled_back=True, **cfg)


if __name__ == "__main__":
    need(sys.flags.isolated and not sys.flags.optimize and sys.prefix != sys.base_prefix
         and Path(wallet.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()),
         "use an isolated installed TEST environment with python -IB")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("browser", "authority"))
    parser.add_argument("public", type=Path)
    parser.add_argument("retained", type=Path)
    parser.add_argument("sha256", help="independently retained SHA-256 of the original report or pins")
    args = parser.parse_args()
    result = run(args.kind, args.public, reviewed(args.retained, args.sha256))
    print(json.dumps(dict(result, retained_sha256=args.sha256), indent=2))
