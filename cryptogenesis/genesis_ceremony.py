"""Prepare and attest an explicit native-asset genesis before starting any node."""

import argparse
import os
from pathlib import Path
import tempfile

from . import codec, multihost, wallet
from .ledger import Ledger, make_genesis

DOMAIN = b"CRYPTOGENESIS/genesis-consent/v1\x00"


MONETARY_OPTIONS = ("omega_treasury", "omega_reserve", "monetary_constitution", "commission_archive",
                    "contribution_pool", "active_commission_pages", "frontier_institution", "economic_delegation", "capital_reinvestment")


def prepare(spec, registrations):
    required = {"network", "native_asset", "accounts", "profile"}
    optional = {"validator_replacement", "native_fees", "governors", "native_rounds", "sustained_rounds",
                "validator_economics", "financial_authority", "native_batch", "native_compute",
                "compute_admission", "commerce_admission", "valueless_profile_progression", "evolution_registry", "founder_authority", *MONETARY_OPTIONS}
    if type(spec) is dict and "opening_continuity" in spec:
        optional.update({"opening_continuity", "certified_time"})
    if type(spec) is not dict or not required <= set(spec) <= required | optional:
        raise ValueError("provide network, native_asset, explicit accounts and profile")
    replacement = spec.get("validator_replacement", False)
    if type(replacement) is not bool:
        raise ValueError("validator_replacement must be a boolean")
    if any(name in spec and type(spec[name]) is not dict for name in ("native_fees", "governors")):
        raise ValueError("native fees and governors must use explicit objects")
    if spec["profile"] not in {"pq-only", "hybrid-survivors"}:
        raise ValueError("unknown ceremony profile")
    validators = {}
    ports = {}
    for location in registrations:
        record = multihost._registration(location)
        role = record["validator"]
        if role in validators or record["port"] in ports.values():
            raise ValueError("duplicate validator identity or RPC port")
        validators[role] = record["policy"]
        ports[role] = record["port"]
    genesis = make_genesis(spec["accounts"], validators, name=spec["network"], native_asset=spec["native_asset"],
                           pq_only=spec["profile"] == "pq-only", survivor_only_retirement=True,
                           validator_replacement=replacement, native_fees=spec.get("native_fees"),
                           governors=spec.get("governors"), native_rounds=spec.get("native_rounds", False),
                           sustained_rounds=spec.get("sustained_rounds", False),
                           validator_economics=spec.get("validator_economics"),
                           financial_authority=spec.get("financial_authority"), native_batch=spec.get("native_batch"),
                           native_compute=spec.get("native_compute"), compute_admission=spec.get("compute_admission"),
                           commerce_admission=spec.get("commerce_admission"),
                           valueless_profile_progression=spec.get("valueless_profile_progression"),
                           evolution_registry=spec.get("evolution_registry"),
                           founder_authority=spec.get("founder_authority"),
                           **{key: spec[key] for key in MONETARY_OPTIONS if key in spec})
    if "opening_continuity" in spec:
        if "certified_time" not in spec:
            raise ValueError("opening continuity needs an enrolled time policy")
        genesis.update(opening_continuity=spec["opening_continuity"], certified_time=spec["certified_time"])
    ledger = Ledger(genesis)
    return {"schema": "cryptogenesis.genesis-candidate.v1", "genesis": genesis, "chain_id": ledger.chain_id,
            "ports": ports}


def inspect(candidate, expected_chain_id):
    if set(candidate) != {"schema", "genesis", "chain_id", "ports"} or candidate["schema"] != "cryptogenesis.genesis-candidate.v1":
        raise ValueError("invalid ceremony candidate")
    ledger = Ledger(candidate["genesis"])
    if ledger.chain_id != expected_chain_id or candidate["chain_id"] != expected_chain_id:
        raise ValueError("genesis differs from the independently agreed commitment")
    ports = candidate["ports"]
    if set(ports) != set(ledger.state["validators"]) or len(set(ports.values())) != len(ports):
        raise ValueError("invalid genesis participant ports")
    for port in ports.values():
        multihost._validate_port(port)
    return ledger


def policy(ledger, role, name):
    if role == "owner" and name in ledger.state["accounts"]:
        return ledger.state["accounts"][name]["policy"]
    if role == "validator" and name in ledger.state["validators"]:
        return ledger.state["validators"][name]
    if role == "governor" and name in ledger.state.get("governors", {}):
        return ledger.state["governors"][name]
    if role == "founder" and ledger.genesis.get("founder_authority", {}).get("identity") == name:
        return ledger.genesis["founder_authority"]["policy"]
    raise ValueError("unknown genesis consent role or identity")


def statement(ledger, candidate, role, name):
    return {"schema": "cryptogenesis.genesis-consent.v1", "chain_id": ledger.chain_id,
            "ports_digest": codec.digest("genesis-ceremony-ports", candidate["ports"]), "role": role, "id": name}


def approve(candidate, expected, role, name, keys):
    ledger = inspect(candidate, expected)
    request = statement(ledger, candidate, role, name)
    signatures = wallet.sign_message(ledger.crypto, keys, DOMAIN + codec.canonical(request),
                                     retired=ledger.state["retired_families"], policy=policy(ledger, role, name))
    if not signatures:
        raise ValueError("wallet has no applicable genesis credentials for this role")
    return {"statement": request, "signatures": signatures}


def consent_roles(ledger):
    """Return the exact roles required to seal this Genesis."""
    required = {("validator", v) for v in ledger.state["validators"]}
    required.update(("governor", name) for name in ledger.state.get("governors", {}))
    required.update(("owner", account) for account, record in ledger.state["accounts"].items()
                    if record["balance"] > 0 or "round_protocol" in ledger.genesis)
    if "native_fees" in ledger.genesis:
        required.add(("owner", ledger.genesis["native_fees"]["collector"]))
    founder = ledger.genesis.get("founder_authority")
    if founder is not None:
        required.add(("founder", founder["identity"]))
    return required


def verify_consent(ledger, candidate, fragment):
    """Authenticate one complete role consent against the agreed candidate."""
    if type(fragment) is not dict or set(fragment) != {"statement", "signatures"}:
        raise ValueError("invalid Genesis consent")
    record = fragment["statement"]
    role, name = record["role"], record["id"]
    expected = statement(ledger, candidate, role, name)
    if record != expected:
        raise ValueError("approval does not match the candidate and role")
    ledger._authorize(policy(ledger, role, name), fragment["signatures"], DOMAIN + codec.canonical(expected),
                      ledger.state["retired_families"])
    return role, name


def _verify_consents(candidate, expected, fragments):
    ledger = inspect(candidate, expected)
    collected = {}
    for fragment in fragments:
        if set(fragment) != {"statement", "signatures"}:
            raise ValueError("invalid approval")
        s = fragment["statement"]
        name, role = s["id"], s["role"]
        policy(ledger, role, name)
        if s != statement(ledger, candidate, role, name):
            raise ValueError("approval does not match the candidate and role")
        signatures = fragment["signatures"]
        current = collected.setdefault((role, name), {})
        if not isinstance(signatures, dict) or not signatures or current.keys() & signatures.keys():
            raise ValueError("empty or duplicate genesis approval")
        current.update(signatures)
    founder = ledger.genesis.get("founder_authority")
    if founder is not None and ("founder", founder["identity"]) not in collected:
        raise ValueError("the constitutional founder must attest this exact genesis")
    if not consent_roles(ledger) <= collected.keys():
        raise ValueError("every validator and initially funded owner must attest this ceremony, along with any governors and fee collector")
    consents = []
    for (role, name), signatures in sorted(collected.items()):
        s = statement(ledger, candidate, role, name)
        fragment = {"statement": s, "signatures": signatures}
        verify_consent(ledger, candidate, fragment)
        consents.append(fragment)
    return ledger, consents


def verify_native_consents(ledger, bundle):
    if type(bundle) is not dict or set(bundle) != {"chain_id", "ports", "approvals"}:
        raise ValueError("native operator requires the sealed genesis consents and ports")
    if bundle["chain_id"] != ledger.chain_id:
        raise ValueError("native consents belong to a different genesis")
    candidate = {"schema": "cryptogenesis.genesis-candidate.v1", "genesis": ledger.genesis,
                 "chain_id": ledger.chain_id, "ports": bundle["ports"]}
    _verify_consents(candidate, ledger.chain_id, bundle["approvals"])


def seal(candidate, expected, fragments, destination):
    ledger, consents = _verify_consents(candidate, expected, fragments)
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise ValueError("choose a new output directory")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as scratch:
        ready = Path(scratch) / "sealed"
        wallet.write_json(ready / "genesis.json", ledger.genesis)
        scope = "financial activation held" if "financial_authority" in ledger.genesis else "valueless testnet"
        wallet.write_json(ready / "ceremony.json", {"chain_id": expected, "ports": candidate["ports"], "scope": scope})
        bundle = {"chain_id": expected, "approvals": consents}
        if "round_protocol" in ledger.genesis:
            bundle["ports"] = candidate["ports"]
        wallet.write_json(ready / "consents.json", bundle)
        os.rename(ready, destination)
    return {"chain_id": expected, "approved_roles": len(consents),
            "supply_base_units": str(sum(a["balance"] for a in ledger.state["accounts"].values()))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="action", required=True)
    issue = cmds.add_parser("prepare")
    issue.add_argument("--spec", type=Path, required=True)
    issue.add_argument("--registration", type=Path, action="append", required=True)
    signer = cmds.add_parser("approve")
    signer.add_argument("--role", choices=("owner", "validator", "governor", "founder"), required=True)
    signer.add_argument("--id", required=True)
    signer.add_argument("--wallet", type=Path, required=True)
    final = cmds.add_parser("seal")
    final.add_argument("--approval", type=Path, action="append", required=True)
    for p in (issue, signer, final):
        p.add_argument("--output", type=Path, required=True)
    for p in (signer, final):
        p.add_argument("--candidate", type=Path, required=True)
        p.add_argument("--chain-id", required=True)
    args = parser.parse_args()
    if args.action == "prepare":
        result = prepare(wallet.read_json(args.spec), args.registration)
        wallet.write_json(args.output, result)
        print(result["chain_id"])
        return
    candidate = wallet.read_json(args.candidate)
    if args.action == "approve":
        ledger = inspect(candidate, args.chain_id)
        result = approve(candidate, args.chain_id, args.role, args.id, wallet.load_wallet(args.wallet, ledger.crypto))
        wallet.write_json(args.output, result)
    else:
        result = seal(candidate, args.chain_id, [wallet.read_json(p) for p in args.approval], args.output)
        print(codec.canonical(result).decode())


if __name__ == "__main__":
    main()
