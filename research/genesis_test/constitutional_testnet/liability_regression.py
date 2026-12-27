"""Targeted refusal checks on retained, disposable TEST records. Never signs."""
from argparse import ArgumentParser
from copy import deepcopy
from pathlib import Path
import json
import os
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import liability_drill as drill


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--helpers", type=Path, default=HERE)
    parser.add_argument("--verify", type=Path, required=True)
    parser.add_argument("--pins-sha256", required=True)
    parser.add_argument("--libcrypto", type=Path, default=Path("/usr/lib/x86_64-linux-gnu/libcrypto.so.3"))
    options = parser.parse_args()
    for name in ("runtime", "helpers", "verify", "libcrypto"):
        setattr(options, name, getattr(options, name).resolve(strict=True))
    os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"] = str(options.libcrypto)
    drill.configure(options)
    from liability_check import audit
    from native_ipfs import snapshot
    from cryptogenesis import wallet
    order, pins = drill.load(options.verify, options.pins_sha256)
    failures = {}

    def refuse(label, name, act):
        try:
            act()
        except (RuntimeError, ValueError) as exc:
            if name not in str(exc):
                raise
            failures[label] = str(exc)
        else:
            raise RuntimeError("case accepted " + label)

    refuse("wrong_external_pin", "outer pin mismatch", lambda: drill.load(options.verify, "0"*64))
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        source = options.verify/"open"
        cut = root/"open"
        p = pins["open"]
        snapshot(source, cut, pins["open_sha256"], p["bytes"], 20)
        # The caller may have replaced the detached payment file. Check its
        # commitment against the certified prefix even without the outer hash.
        altered = deepcopy(order)
        altered["body"]["payload"]["to"] = "founder"
        restore = root/"changed"
        refuse("substitute_order", "signed order differs from the certified commitment",
               lambda: audit(cut, p, altered, restore=restore))
        drill.check(not (restore/"verified").exists(), "bad order published")
        # The native H20 archive is valid, but the requested terminal state
        # belongs to H22. A failed outer check must leave no verified store.
        wrong_cut = {**p, "state": pins["settled"]["state"]}
        mismatch = root/"different-height"
        refuse("wrong_terminal_state", "state or history mismatch",
               lambda: audit(cut, wrong_cut, order, restore=mismatch))
        drill.check(not (mismatch/"verified").exists(), "failed terminal check published")
        # An independently chosen transfer on the same chain is not the funding receipt.
        other = {**p, "receipt": "0"*64}
        refuse("absent_funding_receipt", "missing receipt", lambda: audit(cut, other, order))
        middle, = [path for path in (cut/"retained/evidence").glob("*.json")
                   if wallet.read_json(path)["checkpoint"]["statement"]["height"] == 4]
        middle.unlink()
        refuse("omitted_succession_checkpoint", "protected history checkpoint evidence is missing",
               lambda: audit(cut, p, order))
    print(json.dumps(dict(result="PASS", pins_sha256=options.pins_sha256, refused=failures,
                          authorization="NONE", scope="TEST proof readback"), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
