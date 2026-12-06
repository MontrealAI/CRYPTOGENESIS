"""Verify public synthetic vote evidence without using the producer or its page planner."""

from argparse import ArgumentParser
from base64 import b64decode, b64encode
from hashlib import sha256
from json import dumps
from pathlib import Path
from re import fullmatch
from struct import unpack_from
from zlib import decompressobj, error as CompressionError

from cryptogenesis import codec
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.research_storage import read_bounded


SUITES = ("ml-dsa-65", "slh-dsa-sha2-128f")
SIG_LENGTHS = (3309, 17088)
SEATS = (4, 7, 13, 25, 49, 97, 193)
DOMAIN = b"CRYPTOGENESIS/synthetic-certificate-transport/v1\0"
PAGE_LIMIT = 192 * 1024
EXPANSION_LIMIT = 256 * 1024
PAGE_COUNT_LIMIT = 20
MODES = ("native-size-reference", "paged-deflate", "paged-binary")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical_map(value):
    return dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":"), sort_keys=True).encode("ascii")


def signer_name(index):
    return f"validator-{index:06d}"


def parse_map(payload):
    if len(payload) <= codec.MAX_BYTES:
        value = codec.loads(payload)
    else:
        # The largest offline reference exceeds the native limit. Reconstruct
        # its canonical structure using the bounded JSON object tree directly.
        from json import loads

        def distinct(pairs):
            row = dict(pairs)
            require(len(row) == len(pairs), "duplicate map keys")
            return row

        value = loads(payload, object_pairs_hook=distinct)
    require(isinstance(value, dict) and canonical_map(value) == payload, "noncanonical object")
    return value


def json_votes(data, known_seats):
    for name, signatures in parse_map(data).items():
        require(name in known_seats and isinstance(signatures, dict)
                and set(signatures) == set(SUITES), "vote or signature is outside the roster")
        components = tuple(b64decode(signatures[suite], validate=True) for suite in SUITES)
        require(all(len(raw) == length and b64encode(raw).decode("ascii") == signatures[suite]
                    for suite, raw, length in zip(SUITES, components, SIG_LENGTHS, strict=True)),
                "signature is outside the exact suite representation")
        yield known_seats[name], components


def binary_votes(data):
    row_bytes = 2 + sum(SIG_LENGTHS)
    require(data.startswith(b"SCB1") and len(data) >= 6, "wrong binary page header")
    count, = unpack_from(">H", data, 4)
    require(count >= 1 and len(data) == 6 + count * row_bytes, "incomplete binary page")
    for offset in range(6, len(data), row_bytes):
        seat, = unpack_from(">H", data, offset)
        start = offset + 2
        split = start + SIG_LENGTHS[0]
        yield seat, (data[start:split], data[split:offset + row_bytes])


def bounded_deflate(data):
    stream = decompressobj()
    try:
        expanded = stream.decompress(data, EXPANSION_LIMIT + 1)
    except CompressionError as error:
        raise ValueError("invalid compressed page") from error
    require(len(expanded) <= EXPANSION_LIMIT and stream.eof and not stream.unused_data
            and not stream.unconsumed_tail, "compressed page exceeded its framing or expansion bound")
    return expanded


def framed(path, limit):
    data = read_bounded(path, limit)
    require(len(data) >= 5 and int.from_bytes(data[:4], "big") == len(data) - 4,
            "incomplete length-prefixed record")
    return data


def readback(directory, roster_path, statement_path, expected_roster, expected_statement, expected_manifest, backend):
    roster_data = read_bounded(roster_path, codec.MAX_BYTES)
    statement_data = read_bounded(statement_path, PAGE_LIMIT)
    require(sha256(roster_data).hexdigest() == expected_roster, "roster does not match the trusted commitment")
    require(sha256(statement_data).hexdigest() == expected_statement, "statement does not match the trusted current commitment")
    roster = parse_map(roster_data)
    seats = len(roster)
    require(seats in SEATS, "roster outside this experimental protocol")
    names = {signer_name(index): index for index in range(seats)}
    require(roster.keys() == names.keys(), "unrecognized roster")
    enrolled = set()
    for keys in roster.values():
        require(isinstance(keys, dict) and set(keys) == set(SUITES), "wrong enrolled key families")
        for suite in SUITES:
            key = keys[suite]
            require(isinstance(key, str) and key not in enrolled and backend.validate_public_key(suite, key),
                    "wrong, repeated or mislabeled public credential")
            enrolled.add(key)

    threshold = 2 * ((seats - 1) // 3) + 1
    statement = parse_map(statement_data)
    require(set(statement) == {"schema", "scope", "base", "source", "registration", "roster", "epoch", "slot", "seats"}
            and statement["schema"] == "sov.synthetic-transport-vote.v1" and statement["scope"] == "valueless"
            and statement["roster"] == expected_roster and type(statement["seats"]) is int
            and statement["seats"] == seats and all(type(statement[key]) is int and statement[key] == 1
                                                    for key in ("epoch", "slot")),
            "statement is outside the research roster")
    require(all(isinstance(statement[key], str) and fullmatch(r"[a-f0-9]{40}", statement[key])
                for key in ("base", "source")) and isinstance(statement["registration"], str)
            and fullmatch(r"[a-f0-9]{64}", statement["registration"]), "invalid research source commitment")
    manifest_frame = framed(directory / "manifest.frame", PAGE_LIMIT)
    manifest_digest = sha256(manifest_frame).hexdigest()
    require(manifest_digest == expected_manifest, "manifest does not match the retained commitment")
    manifest = parse_map(manifest_frame[4:])
    require(set(manifest) == {"schema", "roster", "statement", "condition", "signatures", "pages"}
            and manifest["schema"] == "sov.synthetic-certificate-pages.v1" and manifest["roster"] == expected_roster
            and manifest["statement"] == expected_statement and type(manifest["signatures"]) is int
            and manifest["signatures"] == threshold and manifest["condition"] in MODES, "wrong certificate metadata")
    mode, pages = manifest["condition"], manifest["pages"]
    require(isinstance(pages, list) and 1 <= len(pages) <= PAGE_COUNT_LIMIT
            and (mode != "native-size-reference" or len(pages) == 1), "page count outside the declared policy")
    names_expected = {"manifest.frame", *(f"page-{index:02}.frame" for index in range(len(pages)))}
    require(all(item.name in names_expected for item in directory.iterdir()), "unexpected certificate record")

    message = DOMAIN + statement_data
    vote_digest = sha256()
    count, previous = 0, -1
    total_bytes, maximum = len(manifest_frame), len(manifest_frame)
    for index, digest in enumerate(pages):
        cap = 4 * 1024 * 1024 if mode == "native-size-reference" else PAGE_LIMIT
        record = framed(directory / f"page-{index:02}.frame", cap)
        require(sha256(record).hexdigest() == digest, "unexpected page commitment or order")
        total_bytes += len(record)
        maximum = max(maximum, len(record))
        data = record[4:]
        if mode == "paged-binary":
            votes = binary_votes(data)
        else:
            votes = json_votes(bounded_deflate(data) if mode == "paged-deflate" else data, names)
        before_page = count
        for seat, parts in votes:
            require(previous < seat < seats and count < threshold, "duplicate, unordered or excessive vote")
            keys = roster[signer_name(seat)]
            for suite, raw in zip(SUITES, parts, strict=True):
                require(backend.verify(suite, keys[suite], b64encode(raw).decode("ascii"), message),
                        "invalid enrolled signature")
            vote_digest.update(seat.to_bytes(2, "big"))
            for raw in parts:
                vote_digest.update(raw)
            count += 1
            previous = seat
        require(count > before_page, "empty certificate page")
    require(count == threshold, "certificate is incomplete")
    return {"seats": seats, "votes": count, "pages": len(pages), "bytes_with_manifest": total_bytes,
            "maximum_record_bytes": maximum, "normalized_votes_sha256": vote_digest.hexdigest(),
            "manifest_sha256": manifest_digest, "source": statement["source"], "condition": mode}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--statement", type=Path, required=True)
    parser.add_argument("--roster-sha256", required=True)
    parser.add_argument("--statement-sha256", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--libcrypto")
    args = parser.parse_args()
    backend = OpenSSLCrypto(memory_library=args.libcrypto)
    print(canonical_map(readback(args.directory, args.roster, args.statement, args.roster_sha256,
                                 args.statement_sha256, args.manifest_sha256, backend)).decode("ascii"))


if __name__ == "__main__":
    main()
