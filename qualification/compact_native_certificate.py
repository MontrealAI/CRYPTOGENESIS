"""Measure a lossless binary encoding of independently verified native TEST certificates."""

import argparse
from base64 import b64decode, b64encode
import json
from pathlib import Path
from struct import Struct
from time import perf_counter_ns

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.crypto import ALGORITHMS, OpenSSLCrypto
from cryptogenesis.ledger import (
    LedgerError, PQ_ONLY_ALGORITHMS, PQ_ONLY_LAUNCH_PROFILE, _object, block_id,
)
from cryptogenesis.wallet import read_json

from .native_history import seal_reader
from .unified_network import verify_certified
from .unified_rules import StandardNativeLedger


MAGIC = b"CGNC\x01"
HEADER = Struct(">5s96s96sI")
SUITES = PQ_ONLY_ALGORITHMS
WIDTHS = tuple(ALGORITHMS[suite].signature_bytes for suite in SUITES)
SIZE = sum(WIDTHS)


def _bytes(commitment):
    return bytes.fromhex(commitment.replace(":", ""))


def _context(parent):
    state = parent._state
    if (parent.genesis.get("launch_profile") != PQ_ONLY_LAUNCH_PROFILE
            or parent.genesis.get("native_asset", {}).get("symbol") != "TEST"
            or parent.active_algorithms != SUITES):
        raise LedgerError("compact TEST representation requires the native dual-PQ parent")
    roster = state["validators"]
    membership = digest("compact-native-roster-v1", {
        "chain_id": parent.chain_id, "parent": parent.tip, "epoch": state["epoch"],
        "quorum": parent.quorum, "validators": roster,
    })
    return sorted(roster), _bytes(membership)


def encode(parent, block):
    _object(block, {"body", "certificate"}, "native block")
    roster, membership = _context(parent)
    approvals = _object(block["certificate"], label="native approvals")
    if len(approvals) != parent.quorum or not approvals.keys() <= set(roster):
        raise LedgerError("compact representation requires one exact native quorum")
    body = canonical(block["body"])
    if len(body) > parent.block_body_budget:
        raise LedgerError("compact block body exceeds its native budget")
    mask = 0
    signatures = bytearray()
    for index, identity in enumerate(roster):
        if identity not in approvals:
            continue
        mask |= 1 << index
        entry = _object(approvals[identity], set(SUITES), "native dual-PQ approvals")
        for suite, size in zip(SUITES, WIDTHS, strict=True):
            signed = entry[suite]
            if type(signed) is not str or len(signed) != 4 * ((size + 2) // 3):
                raise LedgerError("invalid compact signature size")
            try:
                raw = b64decode(signed, validate=True)
            except ValueError as exc:
                raise LedgerError("invalid compact signature encoding") from exc
            if len(raw) != size or b64encode(raw).decode("ascii") != signed:
                raise LedgerError("compact encoding must preserve exact canonical signature bytes")
            signatures.extend(raw)
    return (HEADER.pack(MAGIC, membership, _bytes(block_id(block["body"])), len(body))
            + body + mask.to_bytes((len(roster) + 7) // 8, "little") + signatures)


def decode(parent, frame):
    """Recover the native block and verify it against the exact pre-block state."""
    roster, membership = _context(parent)
    mask_width = (len(roster) + 7) // 8
    overhead = HEADER.size + mask_width + parent.quorum * SIZE
    if type(frame) is not bytes or not overhead < len(frame) <= overhead + parent.block_body_budget:
        raise LedgerError("compact frame exceeds its exact native quorum bounds")
    magic, expected_roster, expected_body, length = HEADER.unpack_from(frame)
    if (magic, expected_roster, len(frame)) != (MAGIC, membership, overhead + length):
        raise LedgerError("compact frame differs from its version, parent roster or expected byte length")
    end = HEADER.size + length
    raw_body = frame[HEADER.size:end]
    body = loads(raw_body)
    if canonical(body) != raw_body or _bytes(block_id(body)) != expected_body:
        raise LedgerError("compact frame must retain its exact canonical block body")
    bitmap = int.from_bytes(frame[end:end + mask_width], "little")
    if bitmap.bit_length() > len(roster) or bitmap.bit_count() != parent.quorum:
        raise LedgerError("compact bitmap does not select the exact eligible quorum")
    cursor = end + mask_width
    approvals = {}
    for index, identity in enumerate(roster):
        if bitmap & (1 << index):
            approvals[identity] = {}
            for suite, size in zip(SUITES, WIDTHS, strict=True):
                approvals[identity][suite] = b64encode(frame[cursor:cursor + size]).decode("ascii")
                cursor += size
    block = {"body": body, "certificate": approvals}
    verified = parent.fork(reuse_proposal=False)
    verified.commit(block)
    return block, verified


def _reject(parent, frame):
    try:
        decode(parent, frame)
    except LedgerError:
        return
    raise LedgerError("invalid compact verifier control unexpectedly passed")


def benchmark(folder, pins):
    genesis = read_json(folder / "genesis.json")
    parent = StandardNativeLedger(genesis, OpenSSLCrypto())
    if parent.chain_id != pins["chain_id"]:
        raise LedgerError("compact benchmark requires a trusted genesis")
    read = seal_reader(folder / "seals", max_bytes=parent.round_envelope_budget)
    results = []
    for height in range(1, pins["height"] + 1):
        seal = read(height)
        certified = verify_certified(parent, seal)
        native = seal["native_block"]
        start = perf_counter_ns()
        frame = encode(parent, native)
        encoded_ns = perf_counter_ns() - start
        native_bytes = canonical(native)

        def check_json():
            stage = parent.fork(reuse_proposal=False)
            start = perf_counter_ns()
            stage.commit(loads(native_bytes))
            return stage, perf_counter_ns() - start

        def check_binary():
            start = perf_counter_ns()
            block, stage = decode(parent, frame)
            return block, stage, perf_counter_ns() - start

        if height % 2:
            ordinary, json_ns = check_json()
            block, decoded, binary_ns = check_binary()
        else:
            block, decoded, binary_ns = check_binary()
            ordinary, json_ns = check_json()
        if (canonical(block) != native_bytes or ordinary.tip != certified.tip or decoded.tip != certified.tip
                or certified.state_commitment() != decoded.state_commitment()):
            raise LedgerError("compact readback differs from the fully certified original")
        _reject(parent, frame[:-1])                  # no partial signature bundles
        _reject(certified, frame)                     # no stale-parent replay
        invalid_bitmap = bytearray(frame)
        last_mask_byte = HEADER.size + len(canonical(block["body"])) + (parent.validator_count + 7) // 8 - 1
        invalid_bitmap[last_mask_byte] ^= 0x80
        _reject(parent, bytes(invalid_bitmap))        # no unused seat or changed quorum
        results.append({"height": height, "seats": parent.validator_count, "quorum": parent.quorum,
                        "json_bytes": len(native_bytes), "binary_bytes": len(frame),
                        "binary_encode_ns": encoded_ns, "binary_verify_and_decode_ns": binary_ns,
                        "json_verify_and_decode_ns": json_ns})
        parent = certified
    if (parent.height, parent.tip, parent.state_commitment()) != (pins["height"], pins["tip"], pins["state_root"]):
        raise LedgerError("compact benchmark differs from the required terminal checkpoint")
    return {"scope": "lossless binary native application certificate; original round proofs replayed separately",
            "terminal": pins, "truncation_controls": len(results), "stale_parent_controls": len(results), "bitmap_controls": len(results),
            "blocks": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("history", type=Path)
    parser.add_argument("--trusted-checkpoint", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(benchmark(args.history, read_json(args.trusted_checkpoint)), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
