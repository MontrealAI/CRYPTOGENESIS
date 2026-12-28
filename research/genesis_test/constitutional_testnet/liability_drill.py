"""Settle a prefunded native TEST payment across succession and three admissions.

Run with python3 -ISB. Inputs are installed TEST source and public evidence only.
No key, network address, financial activation or live identity can be supplied.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
MODULES = {
    "cryptogenesis/constitutional_test.py": "9163a1855015388fbc93fefefd8578fa74f3c892f506774a75fce4fd0d74ee15",
    "cryptogenesis/founder_authority.py": "f2fd2a4881f1531c1193be5b68c563e4b5e9927f6a3c576c99617e2e8c4dd242",
    "cryptogenesis/ledger.py": "11093af99b3102d2c76adba677e6bc472e4f9247a8d4f014172c0f84b8966bc2",
    "qualification/native_archive.py": "c3c2fbad9d1d9719f1091cac8b3272d7f917f51895783d6a36460c31c4ad2f3d",
}
HELPERS = {
    "authority_drill.py": "ae1750f44082207aef74c8a3eabf9f15351e19526ad8e7677ec378f2a9890a6f",
    "evolution_drill.py": "13b595cac67847d98865700d9bcfb90fbf8c587a40113e111f5581c603190087",
    "constitution-parity-register.json": "def740e24e9a6b931e27adee577171ef89b075af8cf63b48bf9889b5e370fe81",
}
IPFS = {
    "replay_fixture.py": "95461909397f810843e7dfe185c188528f6deb8322b849dbdf966efa9978506a",
    "native_ipfs.py": "6c7bfc3e85aa742d0bf19a9eef7571958ab08026997d800d5f375632b51018a8",
    "qualify_ipfs.py": "43f6f915326d03612c97f071af6f2c3a8dfac4672ed27ec9d8569834d9eaddfd",
}
SCHEMA = "disposable-test-funded-order.v1"


def check(condition, name):
    if not condition:
        raise ValueError(name)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def checked(root, pins):
    for name, value in pins.items():
        path = root/name
        check(path.is_file() and not path.is_symlink() and digest(path) == value, "wrong file " + name)


def configure(options):
    checked(options.runtime, MODULES)
    checked(options.helpers, HELPERS)
    checked(options.helpers, IPFS)
    sys.path[:0] = [str(options.runtime), str(HERE), str(options.helpers)]
    import liability_check  # Loads the tested packages only after file validation.
    for path in MODULES:
        module = sys.modules[path[:-3].replace("/", ".")]
        check(Path(module.__file__).resolve() == options.runtime/path, "incorrect import " + path)


def worker(options):
    """Fresh keyless reader. A proposal is returned only after the full cold readback."""
    from liability_check import audit
    request = json.load(sys.stdin)
    p, order = request["pins"], request["order"]
    store = options.worker
    if options.restore:
        report, _ = audit(store, p, order, restore=options.restore)
    else:
        report, head = audit(store, p, order, cold=True)
        if p["height"] == 20:
            report["proposal"] = head.prepare_block([order])
    print(json.dumps(report, sort_keys=True))


def call(options, store, pins, order, *, restore=None):
    args = [sys.executable, "-ISB", __file__, "--runtime", options.runtime, "--helpers", options.helpers,
            "--libcrypto", options.libcrypto, "--worker", store]
    if restore:
        args += ["--restore", restore]
    return json.loads(subprocess.check_output(args, input=json.dumps(dict(pins=pins, order=order)).encode(),
                                              cwd=store, env={"PATH": os.defpath, "LANG": "C.UTF-8"}))


def recover(options, root, temp, order, pins):
    """Delete the disposable transport copy before a new process reopens the store."""
    before, after = temp/"transport", temp/"recovery"
    from native_ipfs import snapshot
    from cryptogenesis import wallet
    copied, _ = snapshot(root, before, digest(root/"pins.json"), pins["bytes"], pins["height"])
    check(copied == pins, "mismatched native input")
    wallet.write_json(before/"pins.json", pins)
    ipfs = None
    if options.ipfs and pins["height"] == 20:
        args = [sys.executable, "-ISB", options.helpers/"native_ipfs.py", "--runtime", options.ipfs_runtime,
                "--source", before, "--pins-sha256", digest(before/"pins.json"),
                "--output", after, "--ipfs", options.ipfs, "--libcrypto", options.libcrypto,
                "--max-blocks", str(pins["height"]), "--max-bytes", str(pins["bytes"]),
                "--cpu-seconds", "360", "--memory-mib", "384", "--timeout", "720"]
        ipfs = json.loads(subprocess.check_output(args, cwd=temp, env={"PATH": os.defpath, "LANG": "C.UTF-8"}))
        original = None
    else:
        original = call(options, before, pins, order, restore=after)
    shutil.rmtree(before)
    store = after/"verified"
    cold = call(options, store, pins, order)
    proposal = cold.pop("proposal", None)
    if ipfs:
        check(ipfs["native"] == cold["native"] and ipfs["provider_repository_removed"] is True
              and ipfs["restarted_replica_pin"] is True and ipfs["rebuilt_cid"] is True, "IPFS disagreement")
    else:
        check(original == cold, "disagreement after transport removal")
    return store, cold, proposal, ipfs


def load(path, expected):
    raw = (path/"pins.json").read_bytes()
    check(sha256(raw).hexdigest() == expected, "outer pin mismatch")
    pins = json.loads(raw)
    check(pins["schema"] == SCHEMA, "wrong case")
    check(digest(path/"order.json") == pins["order_sha256"], "order bytes changed")
    for label in ("open", "settled"):
        check(digest(path/label/"pins.json") == pins[label+"_sha256"], "archive pin changed")
    return json.loads((path/"order.json").read_bytes()), pins


def exercise(options, public, work):
    from cryptogenesis import wallet
    from liability_check import audit
    import liability_history as case
    if options.output:
        opening, seals, order, signers = case.create()
        witnesses = case.Witnesses(order["body"]["chain_id"])
        opened = case.save(public/"open", opening, seals, witnesses)
        wallet.write_json(public/"order.json", order)
        (public/"release-manifest.json").write_bytes(case.order_manifest(opening, order))
        # No in-memory ledger or unsigned replacement is used for completion.
        del opening, seals
    else:
        order, external = load(public, options.pins_sha256)
        opened = external["open"]
    first = work/"opening"
    first.mkdir()
    store, pending, proposal, ipfs = recover(options, public/"open", first, order, opened)
    from replay_fixture import verified_reviews, check_report
    check_report(opened, pending["native"])
    reviews = verified_reviews(store, digest(public/"open/pins.json"))
    check(reviews["matches"] is True and reviews["enrolled_instrument"] == pending["reviewed_instrument"],
          "review evidence disagrees")
    check((public/"release-manifest.json").read_bytes() ==
          case.order_manifest(wallet.read_json(store/"header.json")["genesis"], order), "manifest bytes changed")
    check(proposal is not None and proposal["height"] == 21, "missing cold proposal")
    if options.output:
        from qualification import versioned_seals
        # The holder of the disposable validator keys separately replays and
        # checks the proposal before signing. The Observer backend cannot sign.
        independent, head = audit(store, opened, order, cold=True)
        check(independent == pending, "validator replay differs from observer")
        suffix = case.settle(head, order, proposal, signers)
        header = wallet.read_json(store/"header.json")
        prefix = [versioned_seals.read(store, h, expected_compressed=h > 16)[0]["seal"]
                  for h in range(1, 21)]
        settled = case.save(public/"settled", header["genesis"], [*prefix, *suffix], witnesses, prior=store)
        external = dict(schema=SCHEMA, order_sha256=digest(public/"order.json"),
                        open_sha256=digest(public/"open/pins.json"), settled_sha256=digest(public/"settled/pins.json"),
                        open=opened, settled=settled)
        wallet.write_json(public/"pins.json", external)
    settled = external["settled"]
    second = work/"completion"
    second.mkdir()
    terminal_store, terminal, _, _ = recover(options, public/"settled", second, order, settled)
    from qualification import versioned_seals
    for h in range(1, 21):
        check(versioned_seals.read(store, h) == versioned_seals.read(terminal_store, h), "prefix altered")
    block = versioned_seals.read(terminal_store, 21)[0]["seal"]["native_block"]
    check(proposal == block["body"], "settlement differed from cold proposal")
    check(pending["balances"] == terminal["balances"][:21] and opened["origin"] == settled["origin"]
          and pending["witness_links"] == terminal["witness_links"][:8]
          and all(terminal["receipts"][k] == v for k, v in pending["receipts"].items()),
          "a historical right or receipt changed")
    first_link = terminal["witness_links"][8]
    check(first_link == wallet.read_json(store/"retained/trust.json")["evidence_digest"],
          "witness extension is not anchored to the original cut")
    return dict(schema=SCHEMA, result="PASS", scope="single-host disposable TEST payment order",
                authorization="NONE", financial_activation=False, live_hours=0,
                mode="issued_and_settled" if options.output else "keyless_public_replay",
                pins_sha256=digest(public/"pins.json"), open=pending, settled=terminal, private_ipfs=ipfs, reviews=reviews)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--helpers", type=Path, default=HERE)
    parser.add_argument("--libcrypto", type=Path, default=Path("/usr/lib/x86_64-linux-gnu/libcrypto.so.3"))
    parser.add_argument("--ipfs", type=Path)
    parser.add_argument("--ipfs-runtime", type=Path, help="exact reviewed transport kit from build_replay.py")
    parser.add_argument("--pins-sha256")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify", type=Path)
    mode.add_argument("--output", type=Path)
    mode.add_argument("--worker", type=Path, help="internal keyless subprocess")
    parser.add_argument("--restore", type=Path, help="internal fresh destination")
    options = parser.parse_args()
    if bool(options.pins_sha256) != bool(options.verify):
        parser.error("supply --pins-sha256 only and always with --verify")
    if bool(options.ipfs_runtime) != bool(options.ipfs):
        parser.error("provide both --ipfs and --ipfs-runtime together")
    if options.restore and not options.worker:
        parser.error("internal mode required for --restore")
    for field in ("runtime", "helpers", "libcrypto", "ipfs", "ipfs_runtime", "verify"):
        path = getattr(options, field)
        if path:
            setattr(options, field, path.resolve(strict=True))
    os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"] = str(options.libcrypto)
    configure(options)
    if options.worker:
        return worker(options)
    with TemporaryDirectory() as tmp:
        if options.output:
            destination = options.output.absolute()
            check(not destination.exists() and not destination.is_symlink(), "use a new output directory")
            with TemporaryDirectory(dir=destination.parent) as stage:
                public = Path(stage)/"public"
                public.mkdir(mode=0o700)
                result = exercise(options, public, Path(tmp))
                public.rename(destination)
        else:
            result = exercise(options, options.verify, Path(tmp))
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
