"""Detached UTC observations for an enrolled valueless monetary calendar."""
from argparse import ArgumentParser
from pathlib import Path

from . import monetary_constitution as civil
from . import wallet
from .certified_time import preview_at_head
from .codec import canonical, digest
from .ledger import LedgerError, _object, envelope
from sovereign_compute.proof_bundle import load_history


def inspect(chain, body):
    if civil.FIELD not in chain.genesis:
        raise LedgerError("chain has no enrolled monetary calendar")
    primary = body["actor"]
    config = chain.genesis[civil.FIELD]
    if (primary not in config["time_attestors"] or body["payload"].get("parent") != chain.tip
            or body != chain.transaction(civil.CLOCK, primary, body["payload"], valid_for=body["valid_until"] - chain.height)):
        raise LedgerError("clock request differs from the current certified head or designated primary")
    _object(body["payload"], {"utc", "parent"}, "clock observation")
    proposed = civil._utc(body["payload"]["utc"])
    if proposed <= civil._utc(chain.state[civil.FIELD]["utc"]):
        raise LedgerError("clock observation must advance the calendar")
    return {"request": digest("sov-clock-request-v1", body), "parent": chain.tip, "primary": primary,
            "proposed_utc": proposed.isoformat(), "currently_certified_utc": civil._utc(chain.state[civil.FIELD]["utc"]).isoformat(),
            "eligible": config["time_attestors"]}


def attest(chain, body, approved_request, identity, keys):
    view = inspect(chain, body)
    if view["request"] != approved_request:
        raise LedgerError("clock request differs from the inspected commitment")
    return {"request": approved_request, "identity": identity,
            "signatures": civil.sign_observed_time(chain, identity, keys, body)}


def assemble(chain, body, fragments):
    view = inspect(chain, body)
    signatures = {}
    for fragment in fragments:
        _object(fragment, {"request", "identity", "signatures"}, "clock signature fragment")
        name = fragment["identity"]
        if fragment["request"] != view["request"] or name in signatures or name not in view["eligible"]:
            raise LedgerError("clock fragment is repeated or outside this enrolled request")
        signatures[name] = fragment["signatures"]
    packet = envelope(body, signatures.pop(body["actor"], {}), proof=signatures)
    preview_at_head(chain, [packet])
    return packet


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--pins", type=Path, required=True)
    tasks = parser.add_subparsers(dest="action", required=True)
    prepare = tasks.add_parser("prepare")
    prepare.add_argument("--primary", required=True)
    prepare.add_argument("--utc", type=int, required=True, help="observed whole UTC Unix second")
    prepare.add_argument("--output", type=Path, required=True)
    for name in ("inspect", "sign", "assemble"):
        task = tasks.add_parser(name)
        task.add_argument("--body", type=Path, required=True)
        if name != "inspect":
            task.add_argument("--output", type=Path, required=True)
        if name == "sign":
            task.add_argument("--approve", required=True, help="digest displayed by inspect")
            task.add_argument("--identity", required=True)
            task.add_argument("--wallet", type=Path, required=True)
        if name == "assemble":
            task.add_argument("--fragment", action="append", type=Path, required=True)
    args = parser.parse_args(argv)
    chain = load_history(args.history, wallet.read_json(args.pins))
    if args.action == "prepare":
        body = chain.transaction(civil.CLOCK, args.primary, {"utc": args.utc}, valid_for=1)
        inspect(chain, body)
        wallet.write_json(args.output, body)
        return
    body = wallet.read_json(args.body)
    if args.action == "inspect":
        print(canonical(inspect(chain, body)).decode("ascii"))
        return
    packet = (attest(chain, body, args.approve, args.identity, wallet.load_wallet(args.wallet, chain.crypto))
              if args.action == "sign" else assemble(chain, body, [wallet.read_json(f) for f in args.fragment]))
    wallet.write_json(args.output, packet)


if __name__ == "__main__":
    main()
