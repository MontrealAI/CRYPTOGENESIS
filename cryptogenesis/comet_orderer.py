"""Optional verified CometBFT sequencing of already authorized ledger envelopes."""

from __future__ import annotations

import argparse
import base64
import binascii
from contextlib import contextmanager
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener

from .codec import canonical, loads
from .ledger import Ledger, LedgerError, block_id
from .network import Coordinator, NoRedirect
from .wallet import read_json, write_json

DOMAIN = b"CRYPTOGENESIS/ordered-envelope/v1\x00"
CURSOR = "cryptogenesis.comet-orderer-cursor.v2"
ADMISSION = "cryptogenesis.comet-orderer-admission.v1"
REJECTION = "cryptogenesis.comet-orderer-rejection.v1"
DEFINITE_REJECTIONS = {
    "insufficient distinct active signature families": "native_family_threshold",
    "transaction has expired": "native_expiry",
    "transaction belongs to another chain": "native_chain",
    "stale account nonce or policy version": "native_nonce_or_policy",
    "insufficient balance": "native_balance",
}
MAX_PROOF_BYTES = 8 * 1024 * 1024
MAX_ENVELOPE_BYTES = 512 * 1024
MAX_ORDERER_HEIGHT = 100_000
HEX256 = re.compile(r"[0-9a-fA-F]{64}\Z")


class OrdererError(ValueError):
    """External sequencing proof or native finalization did not pass."""


def orderable(envelope):
    if type(envelope) is not dict or set(envelope) != {"body", "signatures", "proof", "approvals"}:
        raise OrdererError("expected a signed CRYPTOGENESIS transaction envelope")
    data = canonical(envelope)
    if len(data) > MAX_ENVELOPE_BYTES:
        raise OrdererError("ordered transaction exceeds the bridge size limit")
    return DOMAIN + data


def _payload(raw):
    if type(raw) is not str or len(raw) > (MAX_ENVELOPE_BYTES + len(DOMAIN)) * 2:
        raise OrdererError("invalid ordered transaction bytes")
    try:
        data = base64.b64decode(raw, validate=True)
    except (ValueError, binascii.Error):
        raise OrdererError("invalid ordered transaction encoding") from None
    return data[len(DOMAIN):] if data.startswith(DOMAIN) else None


def _signed_transaction(data):
    transaction = loads(data)
    if orderable(transaction) != DOMAIN + data:
        raise OrdererError("an admitted transaction does not retain its canonical signed bytes")
    return transaction


def _rpc(origin, route, *, params=None):
    target = urlsplit(origin)
    if (target.scheme != "http" or target.hostname != "127.0.0.1" or target.port is None
            or origin != f"http://127.0.0.1:{target.port}"):
        raise OrdererError("sequencer RPC requires a direct loopback origin")
    payload = None if params is None else json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": route, "params": params}
    ).encode("ascii")
    path = "/" if payload is not None else route
    call = Request(origin + path, data=payload, headers={"Content-Type": "application/json"})
    with build_opener(ProxyHandler({}), NoRedirect()).open(call, timeout=8) as response:
        raw = response.read(MAX_PROOF_BYTES + 1)
    if len(raw) > MAX_PROOF_BYTES:
        raise OrdererError("sequencer response exceeds evidence bound")
    result = json.loads(raw)
    if type(result) is not dict or "error" in result or type(result.get("result")) is not dict:
        raise OrdererError("sequencer RPC did not return a valid result")
    return result["result"]


def broadcast(origin, transaction):
    raw = orderable(transaction)
    result = _rpc(origin, "broadcast_tx_sync", params={"tx": base64.b64encode(raw).decode("ascii")})
    expected = sha256(raw).hexdigest().upper()
    if result.get("code") != 0 or result.get("hash") != expected:
        raise OrdererError("sequencer did not accept the exact envelope")
    return expected


def capture(origin, height, destination):
    if type(height) is not int or not 1 <= height <= MAX_ORDERER_HEIGHT:
        raise OrdererError("sequencer height outside evidence bounds")
    proof = {query: _rpc(origin, f"/{query}?height={height}") for query in ("block", "commit")}
    data = json.dumps(proof, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    if len(data) > MAX_PROOF_BYTES:
        raise OrdererError("sequencer proof exceeds the bridge size limit")
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with destination.open("xb") as stream:
        stream.write(data)
    return destination


def verify_proof(helper, genesis, pin, proof):
    if type(pin) is not str or not HEX256.fullmatch(pin):
        raise OrdererError("an independently trusted genesis SHA-256 is required")
    tool = helper.resolve(strict=True)
    if not tool.is_file() or not os.access(tool, os.X_OK):
        raise OrdererError("provide a built pinned CometBFT proof verifier")
    result = subprocess.run((str(tool), "verify", str(genesis), pin.lower(), str(proof)),
                            capture_output=True, check=False, timeout=25)
    if result.returncode != 0 or len(result.stdout) > MAX_PROOF_BYTES:
        raise OrdererError("native CometBFT proof verification rejected the ordered block")
    record = json.loads(result.stdout)
    fields = {"height", "hash", "parent", "proposer", "chain_id", "key_type",
              "signature_bytes", "votes", "transactions"}
    if (type(record) is not dict or set(record) != fields or record["key_type"] != "ml_dsa_65"
            or record["signature_bytes"] != 3309
            or type(record["votes"]) is not int or not 3 <= record["votes"] <= 7
            or type(record["height"]) is not int or not 1 <= record["height"] <= MAX_ORDERER_HEIGHT
            or type(record["hash"]) is not str or not HEX256.fullmatch(record["hash"])
            or type(record["transactions"]) is not list):
        raise OrdererError("sequencer verifier returned an unexpected receipt")
    return record


@contextmanager
def _relay_lock(directory):
    info = directory.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077):
        raise OrdererError("relay configuration directory must be private and operator-owned")
    flags = os.O_CREAT | os.O_RDWR | os.O_NONBLOCK | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(directory / "comet-orderer.lock", flags, 0o600)
    with os.fdopen(descriptor, "a+b") as lock:
        info = os.fstat(lock.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077):
            raise OrdererError("relay lock must be a private, regular file")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise OrdererError("another process holds the ordered relay lock") from None
        yield


def admission_commitment(document):
    return sha256(canonical(document)).hexdigest()


def _admitted(path, pin, expected_native_chain):
    if type(pin) is not str or not HEX256.fullmatch(pin):
        raise OrdererError("an independently trusted admission manifest SHA-256 is required")
    document = read_json(path)
    if (admission_commitment(document) != pin.lower() or type(document) is not dict
            or set(document) != {"schema", "native_chain_id", "envelopes_sha256"}
            or document["schema"] != ADMISSION or document["native_chain_id"] != expected_native_chain):
        raise OrdererError("admission manifest differs from the pinned stream or native chain")
    entries = document["envelopes_sha256"]
    if (type(entries) is not list or not 1 <= len(entries) <= 2048
            or any(type(entry) is not str or not HEX256.fullmatch(entry) or entry != entry.lower()
                   for entry in entries) or len(set(entries)) != len(entries)):
        raise OrdererError("invalid admission envelope commitments")
    return set(entries)


def _ordered_cursor(path, coordinator, pin, admission_pin):
    initial = {"schema": CURSOR, "native_chain_id": coordinator.chain_id,
               "orderer_genesis_sha256": pin, "admission_sha256": admission_pin,
               "height": 0, "hash": "", "orderer_chain_id": None, "native_height": 0,
               "native_tip": coordinator.chain_id}
    if not path.exists() and not path.is_symlink():
        return initial
    cursor = read_json(path)
    constant = ("schema", "native_chain_id", "orderer_genesis_sha256", "admission_sha256")
    if (type(cursor) is not dict or cursor.keys() != initial.keys()
            or any(cursor[key] != initial[key] for key in constant)
            or type(cursor["height"]) is not int or not 1 <= cursor["height"] <= MAX_ORDERER_HEIGHT
            or type(cursor["hash"]) is not str or not HEX256.fullmatch(cursor["hash"])
            or type(cursor["orderer_chain_id"]) is not str
            or type(cursor["native_height"]) is not int or not 0 <= cursor["native_height"] <= 10_000
            or type(cursor["native_tip"]) is not str):
        raise OrdererError("retained ordered cursor belongs to another stream or chain")
    return cursor


def _retain(path, value):
    if not path.exists() and not path.is_symlink():
        write_json(path, value)
    elif canonical(read_json(path)) != canonical(value):
        raise OrdererError("retained evidence conflicts with reproduced stream evidence")


def _native_prefix(coordinator, cursor):
    anchor = None if cursor["native_height"] == 0 else {
        "schema": 1, "chain_id": coordinator.chain_id, "height": cursor["native_height"],
        "block_id": cursor["native_tip"],
    }
    snapshot, blocks = coordinator.snapshot(checkpoint=anchor)
    chain = Ledger(snapshot.genesis, crypto=coordinator.crypto)
    index = {}
    for certified in blocks:
        for transaction in certified["body"]["transactions"]:
            index[sha256(canonical(transaction)).hexdigest()] = certified
    for certified in blocks[:cursor["native_height"]]:
        chain.commit(certified)
    if chain.height != cursor["native_height"] or chain.tip != cursor["native_tip"]:
        raise OrdererError("native history does not reach the retained cursor commitment")
    return chain, blocks, index


def _native_receipt(certified, position):
    body = certified["body"]
    return {**position, "ledger_height": body["height"], "ledger_block_id": block_id(body),
            "native_certificate_validators": sorted(certified["certificate"])}


def _execute(coordinator, directory, chain, history, seen, transaction, position):
    digest = position["envelope_sha256"]
    retained = seen.get(digest)
    if retained is not None:
        if not any(canonical(item) == canonical(transaction) for item in retained["body"]["transactions"]):
            raise OrdererError("native envelope digest collides with a different transaction")
        known_height = retained["body"]["height"]
        if known_height <= chain.height:
            return _native_receipt(retained, position), None
        if known_height != chain.height + 1:
            raise OrdererError("ordered transaction matches a later native block; native order differs")

    try:
        body = chain.prepare_block([transaction])
    except LedgerError as exc:
        reason = DEFINITE_REJECTIONS.get(str(exc))
        if retained is not None or reason is None:
            raise OrdererError("native eligibility could not be established; stopped without advancing") from exc
        return None, reason
    if chain.height < len(history):
        certified = history[chain.height]
        if canonical(certified["body"]) != canonical(body):
            raise OrdererError("ordered stream diverges from verified native history")
    else:
        # Resume the exact computed proposal, not the envelope reinterpreted
        # against a later head. A competing relay therefore cannot move it.
        proposal = directory / "comet-proposals" / (block_id(body).replace(":", "-") + ".json")
        _retain(proposal, body)
        result = coordinator.resume(proposal)
        if not result["committed_nodes"]:
            raise OrdererError("native certificate delivery pending; ordered cursor was not advanced")
        certified = result["block"]
        if canonical(certified["body"]) != canonical(body):
            raise OrdererError("relay returned a different native proposal")
        history.append(certified)
    chain.commit(certified)
    seen[digest] = certified
    return _native_receipt(certified, position), None


def reconcile(directory, helper, genesis, pin, proofs, *, through, admission, admission_sha256):
    """Replay certified orderer blocks against the exact native state at each position."""
    if type(through) is not int or not 1 <= through <= MAX_ORDERER_HEIGHT:
        raise OrdererError("requested orderer height outside bridge bounds")
    if type(pin) is not str or not HEX256.fullmatch(pin):
        raise OrdererError("an independently trusted genesis SHA-256 is required")
    pin = pin.lower()
    with _relay_lock(directory):
        coordinator = Coordinator(directory)
        admitted = _admitted(admission, admission_sha256, coordinator.chain_id)
        path = directory / "comet-cursor.json"
        cursor = _ordered_cursor(path, coordinator, pin, admission_sha256.lower())
        if through < cursor["height"]:
            raise OrdererError("requested height precedes the retained orderer cursor")
        chain, history, seen = _native_prefix(coordinator, cursor)
        receipts, observed, rejections = [], [], []
        for height in range(cursor["height"] + 1, through + 1):
            record = verify_proof(helper, genesis, pin, proofs / f"{height:08d}.json")
            if (record["height"] != height or record["parent"] != cursor["hash"]
                    or cursor["orderer_chain_id"] not in (None, record["chain_id"])):
                raise OrdererError("ordered proof does not extend the retained certified cursor")
            for item_index, item in enumerate(record["transactions"]):
                data = _payload(item)
                if data is None:
                    continue
                digest = sha256(data).hexdigest()
                position = {"orderer_height": height, "orderer_tx_index": item_index, "envelope_sha256": digest}
                if digest in admitted:
                    transaction = _signed_transaction(data)
                    receipt, reason = _execute(coordinator, directory, chain, history, seen, transaction, position)
                else:
                    receipt, reason = None, "outside_pinned_admission"
                if receipt is not None:
                    receipts.append(receipt)
                    continue
                rejection = {"schema": REJECTION, **position, "orderer_block_id": record["hash"],
                             "admission_sha256": admission_sha256.lower(), "native_height": chain.height,
                             "native_tip": chain.tip, "reason": reason}
                _retain(directory / "comet-rejections" / f"{height:08d}-{item_index:06d}.json", rejection)
                rejections.append(rejection)
            cursor.update(height=height, hash=record["hash"], orderer_chain_id=record["chain_id"],
                          native_height=chain.height, native_tip=chain.tip)
            write_json(path, cursor, replace=True)
            observed.append({key: record[key] for key in ("height", "hash", "proposer", "votes", "key_type",
                                                        "signature_bytes")})
        return {"cursor": cursor, "ordered_blocks": observed, "native_receipts": receipts, "rejections": rejections}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--helper", type=Path, required=True)
    parser.add_argument("--orderer-genesis", type=Path, required=True)
    parser.add_argument("--orderer-genesis-sha256", required=True)
    parser.add_argument("--proofs", type=Path, required=True)
    parser.add_argument("--admission", type=Path, required=True)
    parser.add_argument("--admission-sha256", required=True)
    parser.add_argument("--through", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        report = reconcile(args.directory, args.helper, args.orderer_genesis, args.orderer_genesis_sha256,
                           args.proofs, through=args.through,
                           admission=args.admission, admission_sha256=args.admission_sha256)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"Ordered relay stopped: {error}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
