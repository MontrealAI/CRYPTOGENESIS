from base64 import b64encode
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zlib import compress

from cryptogenesis import codec, ledger
from qualification.certificate_transport import binary_pages, framed, json_pages
from qualification.certificate_transport_readback import (
    EXPANSION_LIMIT, PAGE_LIMIT, SIG_LENGTHS, SUITES, binary_votes, bounded_deflate, json_votes, signer_name,
)


class CertificateTransportTests(unittest.TestCase):
    def test_certificate_frame_budget_matches_native_reservation(self):
        self.assertEqual(PAGE_LIMIT, codec.MAX_BYTES - ledger.MAX_BLOCK_BODY_BYTES)

    def test_binary_frames_round_trip_distinct_sparse_seats(self):
        indices = list(range(0, 100, 3))
        rows = [tuple(bytes([seat + family]) * size for family, size in enumerate(SIG_LENGTHS)) for seat in indices]
        encode = lambda parts: {suite: b64encode(raw).decode("ascii") for suite, raw in zip(SUITES, parts, strict=True)}
        frames = binary_pages([(seat, encode(parts)) for seat, parts in zip(indices, rows, strict=True)], PAGE_LIMIT)
        self.assertEqual(len(frames), 4)
        self.assertTrue(all(4 + int.from_bytes(frame[:4], "big") == len(frame) <= PAGE_LIMIT for frame in frames))
        self.assertEqual([item for frame in frames for item in binary_votes(frame[4:])], list(zip(indices, rows, strict=True)))

    def test_compressed_frames_enforce_expansion_and_complete_rows(self):
        parts = tuple(bytes(size) for size in SIG_LENGTHS)
        proof = {suite: b64encode(raw).decode("ascii") for suite, raw in zip(SUITES, parts, strict=True)}
        frames = json_pages([(index, proof) for index in range(25)], PAGE_LIMIT, EXPANSION_LIMIT)
        self.assertGreater(len(frames), 1)
        known = {signer_name(index): index for index in range(25)}
        self.assertEqual([item for frame in frames for item in json_votes(bounded_deflate(frame[4:]), known)],
                         [(index, parts) for index in range(25)])
        with self.assertRaisesRegex(ValueError, "expansion bound"):
            bounded_deflate(compress(bytes(EXPANSION_LIMIT + 1)))

    def test_length_prefix_and_incomplete_binary_page_refuse(self):
        from qualification.certificate_transport_readback import framed as read_frame

        with TemporaryDirectory() as directory:
            path = Path(directory) / "page.frame"
            frame = framed(b"SCB1\0\x01")
            path.write_bytes(frame[:6])
            with self.assertRaisesRegex(ValueError, "incomplete length"):
                read_frame(path, PAGE_LIMIT)
            path.write_bytes(frame)
            with self.assertRaisesRegex(ValueError, "incomplete binary page"):
                list(binary_votes(read_frame(path, PAGE_LIMIT)[4:]))
