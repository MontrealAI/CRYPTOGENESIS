"""Generate bounded, source-pinned synthetic certificate evidence using both native PQ suites."""

from argparse import ArgumentParser
from base64 import b64decode
from hashlib import sha256
from json import dumps, loads
from pathlib import Path
from resource import RUSAGE_SELF, getrusage
from struct import pack
import subprocess
from time import perf_counter_ns
from zlib import ZLIB_RUNTIME_VERSION, compress

from cryptogenesis import codec, ledger, wallet
from cryptogenesis.crypto import OpenSSLCrypto, SUPPORTED_ALGORITHMS
from qualification.certificate_transport_readback import readback


ROOT = Path(__file__).resolve().parents[1]
REGISTRATION = Path(__file__).with_name("certificate_transport_registration.json")
DOMAIN = b"CRYPTOGENESIS/synthetic-certificate-transport/v1\0"
SUITES = ledger.PQ_ONLY_ALGORITHMS
MARGIN = codec.MAX_BYTES - ledger.MAX_BLOCK_BODY_BYTES


def check(condition, error):
    if not condition:
        raise ValueError(error)


def canonical(value):
    return dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":"), sort_keys=True).encode("ascii")


def name_of(seat):
    return f"validator-{seat:06d}"


def framed(payload):
    return pack(">I", len(payload)) + payload


def json_wire(rows):
    return canonical({name_of(seat): proof for seat, proof in rows})


def json_pages(rows, page_budget, expansion_limit):
    result = []
    remaining = rows
    while remaining:
        accepted = None
        accepted_count = 0
        for count in range(1, len(remaining) + 1):
            plain = json_wire(remaining[:count])
            if len(plain) > expansion_limit:
                break
            trial = framed(compress(plain, 9))
            if len(trial) <= page_budget:
                accepted = trial
                accepted_count = count
        check(accepted is not None, "one Deflate vote cannot fit the bounded frame")
        result.append(accepted)
        remaining = remaining[accepted_count:]
    return result


def binary_pages(rows, page_budget):
    signature_length = sum(SUPPORTED_ALGORITHMS[suite].signature_bytes for suite in SUITES)
    rows_per_page = (page_budget - 10) // (2 + signature_length)
    check(rows_per_page > 0, "one dual-family binary vote cannot fit the bounded frame")
    result = []
    for start in range(0, len(rows), rows_per_page):
        selected = rows[start:start + rows_per_page]
        payload = bytearray(b"SCB1" + pack(">H", len(selected)))
        for seat, proof in selected:
            payload.extend(pack(">H", seat))
            for suite in SUITES:
                raw = b64decode(proof[suite], validate=True)
                check(len(raw) == SUPPORTED_ALGORITHMS[suite].signature_bytes, "unexpected native signature length")
                payload.extend(raw)
        result.append(framed(payload))
    return result


def write_condition(path, mode, frames, roster_pin, statement_pin, vote_count, page_budget):
    path.mkdir()
    for index, frame in enumerate(frames):
        (path / f"page-{index:02}.frame").write_bytes(frame)
    manifest = framed(canonical({"schema": "sov.synthetic-certificate-pages.v1", "condition": mode,
                                 "roster": roster_pin, "statement": statement_pin, "signatures": vote_count,
                                 "pages": [sha256(frame).hexdigest() for frame in frames]}))
    check(len(manifest) <= page_budget, "manifest exceeds one bounded frame")
    (path / "manifest.frame").write_bytes(manifest)
    return sha256(manifest).hexdigest()


def refused(call, expected):
    try:
        call()
    except (ValueError, FileNotFoundError) as error:
        check(expected in str(error), "readback returned the wrong refusal")
        return
    raise ValueError("readback accepted an invalid or incomplete public certificate")


def campaign_row(directory, seats, plan, registration_pin, source, backend, library):
    f = (seats - 1) // 3
    threshold = 2 * f + 1
    started = perf_counter_ns()
    all_keys = [wallet.new_keys(backend, SUITES) for _ in range(seats)]
    keygen_ns = perf_counter_ns() - started
    roster = {name_of(seat): {suite: pair[suite].public_key for suite in SUITES}
              for seat, pair in enumerate(all_keys)}
    roster_data = canonical(roster)
    roster_pin = sha256(roster_data).hexdigest()
    statement_data = canonical({"schema": "sov.synthetic-transport-vote.v1", "scope": "valueless",
                                "base": plan["base_source"], "source": source, "registration": registration_pin,
                                "roster": roster_pin, "epoch": 1, "slot": 1, "seats": seats})
    statement_pin = sha256(statement_data).hexdigest()
    message = DOMAIN + statement_data
    # Include nonadjacent seats to exercise both row representations.
    voters = [index * seats // threshold for index in range(threshold)]
    started = perf_counter_ns()
    rows = [(seat, wallet.sign_message(backend, all_keys[seat], message)) for seat in voters]
    signing_ns = perf_counter_ns() - started
    del all_keys
    directory.mkdir()
    paths = (directory / "roster.json", directory / "statement.json")
    paths[0].write_bytes(roster_data)
    paths[1].write_bytes(statement_data)
    pins = (roster_pin, statement_pin)
    budget = plan["page_max_bytes"]
    reference = json_wire(rows)
    conditions = []
    for mode, builder in (("native-size-reference", lambda: [framed(reference)]),
                          ("paged-deflate", lambda: json_pages(rows, budget, plan["expanded_page_max_bytes"])),
                          ("paged-binary", lambda: binary_pages(rows, budget))):
        started = perf_counter_ns()
        frames = builder()
        encoding_ns = perf_counter_ns() - started
        if mode != "native-size-reference":
            check(all(len(frame) <= budget for frame in frames) and len(frames) <= plan["page_max_count"],
                  "candidate page budget exceeded")
        path = directory / mode
        manifest_pin = write_condition(path, mode, frames, roster_pin, statement_pin, threshold, budget)
        verifier = OpenSSLCrypto(memory_library=library)
        started = perf_counter_ns()
        verified = readback(path, *paths, *pins, manifest_pin, verifier)
        verification_ns = perf_counter_ns() - started
        if mode != "native-size-reference":
            refused(lambda: readback(path, *paths, roster_pin, "0" * 64, manifest_pin, verifier),
                    "trusted current commitment")
            refused(lambda: readback(path, *paths, *pins, "0" * 64, verifier), "retained commitment")
            last = path / f"page-{len(frames) - 1:02}.frame"
            detached = directory / "temporary-detached.frame"
            last.rename(detached)
            try:
                refused(lambda: readback(path, *paths, *pins, manifest_pin, verifier), last.name)
            finally:
                detached.rename(last)
            verified["untrusted_statement_or_manifest_refused"] = True
            verified["incomplete_page_set_refused"] = True
        conditions.append(verified | {"encoding_ns": encoding_ns, "verification_ns": verification_ns})
    check(len({entry["normalized_votes_sha256"] for entry in conditions}) == 1, "conditions carried different votes")
    if seats == 13:
        check(conditions[-1]["bytes_with_manifest"] <= budget, "13-seat binary bundle exceeds the registered budget")
    return {"seats": seats, "quorum": threshold, "fault_bound": f, "genuine_signatures": 2 * threshold,
            "roster_sha256": roster_pin, "statement_sha256": statement_pin,
            "prepositioned_roster_bytes": len(roster_data), "prepositioned_statement_bytes": len(statement_data),
            "native_vote_map_bytes": len(reference), "fits_native_certificate_reservation": len(reference) <= MARGIN,
            "fits_native_object_budget": len(reference) <= codec.MAX_BYTES, "native_seat_count_admitted": seats in (4, 7),
            "keygen_ns": keygen_ns, "signing_ns": signing_ns, "conditions": conditions}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source", required=True)
    parser.add_argument("--libcrypto")
    args = parser.parse_args()
    current = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    check(args.source == current, "candidate source differs from expected commit")
    check(not subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT),
          "tracked candidate source must be clean")
    registration = REGISTRATION.read_bytes()
    pin = sha256(registration).hexdigest()
    plan = loads(registration)
    check(plan["page_max_bytes"] == MARGIN and tuple(plan["algorithms"]) == SUITES, "registered native bounds differ")
    args.output.mkdir()
    backend = OpenSSLCrypto(memory_library=args.libcrypto)
    began = perf_counter_ns()
    results = [campaign_row(args.output / str(count), count, plan, pin, current, backend, args.libcrypto)
               for count in plan["seat_counts"]]
    report = {"schema": "sov.synthetic-certificate-transport-result.v1", "status": "PASS_SYNTHETIC_TRANSPORT_ONLY",
              "base": plan["base_source"], "source": current, "registration_sha256": pin,
              "openssl": backend.version, "zlib": ZLIB_RUNTIME_VERSION,
              "wall_ns": perf_counter_ns() - began, "peak_rss_linux_kib": getrusage(RUSAGE_SELF).ru_maxrss,
              "rows": results}
    (args.output / "report.json").write_text(dumps(report, indent=2) + "\n", encoding="utf-8")
    print(dumps(report, indent=2))


if __name__ == "__main__":
    main()
