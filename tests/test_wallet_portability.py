"""Cross-check the memory provider against the established subprocess wire format."""

from pathlib import Path
import os
from struct import pack
import sysconfig
import unittest

from cryptogenesis.crypto import CryptoError, KeyPair, OpenSSLCrypto, SUPPORTED_ALGORITHMS
from cryptogenesis.ledger_adapter import LedgerHID


class PortableWalletTest(unittest.TestCase):
    def test_memory_provider_matches_the_established_transcripts(self):
        path = os.environ.get("CRYPTOGENESIS_LIBCRYPTO")
        if not path:
            multiarch = sysconfig.get_config_var("MULTIARCH")
            locations = (Path("/usr/lib") / str(multiarch) / "libcrypto.so.3",
                         Path("/opt/homebrew/opt/openssl@3/lib/libcrypto.3.dylib"),
                         Path("/usr/local/opt/openssl@3/lib/libcrypto.3.dylib"))
            path = next((item for item in locations if item.is_file()), None)
        if path is None:
            self.skipTest("point CRYPTOGENESIS_LIBCRYPTO to the local OpenSSL 3.5+ library")
        memory = OpenSSLCrypto(memory_library=path)
        baseline = OpenSSLCrypto()
        message = b"CRYPTOGENESIS consensus-and-wallet portability test\0exact context"
        for name in SUPPORTED_ALGORITHMS:
            with self.subTest(algorithm=name):
                for source, destination in ((memory, baseline), (baseline, memory)):
                    pair = source.generate(name)
                    signature = source.sign(pair, message)
                    self.assertTrue(destination.verify(name, pair.public_key, signature, message))
                    self.assertFalse(destination.verify(name, pair.public_key, signature, message + b"!"))
                incorrect = KeyPair(name, source.generate(name).private_pem, pair.public_key)
                with self.assertRaisesRegex(CryptoError, "does not match"):
                    memory.sign(incorrect, message)

    def test_ledger_hid_rejects_cross_channel_reports_and_bounds_multireport_responses(self):
        written, responses = [], []
        transport = LedgerHID(written.append, lambda _: responses.pop(0))
        channel = transport.channel
        data = bytes(range(100)) + b"\x90\x00"
        responses.extend([
            pack(">HBHH", channel, 5, 0, len(data)) + data[:57],
            (pack(">HBH", channel, 5, 1) + data[57:]).ljust(64, b"\0"),
        ])
        request = bytes((0xE0, 0x12, 0, 0, 220)) + bytes(range(220))
        self.assertEqual(transport(request), data)
        self.assertEqual(len(written), 4)
        self.assertEqual(written[0][:7], pack(">HBHH", channel, 5, 0, len(request)))
        responses.append((pack(">HBHH", channel ^ 1, 5, 0, 2) + b"\x90\x00").ljust(64, b"\0"))
        with self.assertRaisesRegex(ValueError, "channel"):
            transport(b"\xe0\x10\x00\x00\x00")
        with self.assertRaisesRegex(ValueError, "reopen"):
            transport(b"\xe0\x10\x00\x00\x00")
