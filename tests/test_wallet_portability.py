"""Cross-check the memory provider against the established subprocess wire format."""

import base64
from pathlib import Path
import os
import shutil
import socket
import subprocess
from struct import pack
import sysconfig
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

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

    @unittest.skipIf(os.name == "nt", "POSIX CLI and inherited socket descriptors")
    def test_private_input_without_a_reopenable_stdin_path(self):
        baseline = OpenSSLCrypto()
        paths = (Path(baseline.binary).parent.parent / "lib/libcrypto.3.dylib",
                 Path("/usr/lib") / str(sysconfig.get_config_var("MULTIARCH")) / "libcrypto.so.3")
        library = next((p for p in paths if p.is_file()), None)
        if library is None:
            self.skipTest("requires the selected OpenSSL shared library")
        pairs = {name: baseline.generate(name) for name in SUPPORTED_ALGORITHMS}
        original_run = subprocess.run
        key_commands = []

        def inherited_input(command, *, stdin=None, input=None, **kwargs):
            if input is None:
                return original_run(command, stdin=stdin, **kwargs)
            key_commands.append(command[1:])
            reader, writer = socket.socketpair()
            with reader, writer:
                writer.sendall(input)
                writer.shutdown(socket.SHUT_WR)
                return original_run(command, stdin=reader, **kwargs)

        with tempfile.TemporaryDirectory() as directory:
            prefix = Path(directory)
            (prefix / "bin").mkdir()
            (prefix / "lib").mkdir()
            shutil.copy2(baseline.binary, prefix / "bin/openssl")
            (prefix / "lib/libcrypto.3.dylib").symlink_to(library)
            ssl = library.parent / "libssl.3.dylib"
            if ssl.is_file():
                (prefix / "lib/libssl.3.dylib").symlink_to(ssl)
            with (mock.patch("cryptogenesis.crypto.sys", SimpleNamespace(platform="darwin"), create=True),
                  mock.patch.dict(os.environ, PATH=str(prefix / "bin") + os.pathsep + os.environ["PATH"])):
                backend = OpenSSLCrypto()
            message = b"CRYPTOGENESIS/private input transport test\0"
            with mock.patch("cryptogenesis.crypto.subprocess.run", side_effect=inherited_input):
                for name, pair in pairs.items():
                    with self.subTest(algorithm=name):
                        signature = backend.sign(pair, message)
                        self.assertEqual(backend._private_public_bytes(pair.private_pem), base64.b64decode(pair.public_key))
                        self.assertTrue(baseline.verify(name, pair.public_key, signature, message))
                        self.assertFalse(baseline.verify(name, pair.public_key, signature, message + b"!"))
                with self.assertRaises(CryptoError) as refusal:
                    backend.sign(KeyPair("ed25519", b"private-marker", pairs["ed25519"].public_key), message)
                self.assertNotIn("private-marker", str(refusal.exception))
            private_derivations = [args for args in key_commands if args[0] == "pkey" and "-pubout" in args]
            self.assertTrue(private_derivations)
            self.assertTrue(all("-in" not in args for args in private_derivations))
            self.assertFalse(any(args[0] == "pkeyutl" and "-sign" in args for args in key_commands))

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
