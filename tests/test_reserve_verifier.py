from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from cryptogenesis.sovereign_pq import LabError, Sandbox
from qualification.detached_bridge import DetachedSignatureVerifier
from qualification.reserve_verifier import _inspect


class PublicReserveVerifierTests(unittest.TestCase):
    def test_bridge_exposes_only_public_inputs_to_the_verifier(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            sandbox = Mock(workspace=root)

            def run(directory, command, *, timeout):
                self.assertEqual(command, ["/verifier", "verify"])
                self.assertEqual({file.name: file.read_bytes() for file in (root / directory).iterdir()},
                                 {"key.pub": b"pk", "message.bin": b"m", "signature.bin": b"sig"})
                return "valid\n"

            sandbox.run.side_effect = run
            verifier = DetachedSignatureVerifier(sandbox, {}, program=("/verifier",), public_size=2,
                                                 signature_size=3, name="fixture")
            self.assertFalse(hasattr(verifier, "keygen"))
            self.assertFalse(hasattr(verifier, "sign"))
            self.assertFalse(verifier.verify(b"pk", b"m", b"si"))
            sandbox.run.assert_not_called()
            self.assertTrue(verifier.verify(b"pk", b"m", b"sig"))
            self.assertEqual(list(root.iterdir()), [])

    @patch("qualification.reserve_verifier.elf64_machine", return_value=62)
    def test_build_gate_rejects_signing_entropy_and_external_crypto_dependencies(self, _machine):
        workspace = Path("/fixture")
        builder = Mock(workspace=workspace)
        binary = workspace / "test"
        symbols = "crypto_verify T 1 1\n"
        standard_c = "(NEEDED) Shared library: [libc.so.6]\n"
        for case, listing, dynamic, expected in (
            ("signer", symbols + "sqisign_p324_3_ref_crypto_sign_keypair T 1 1\n", standard_c, "signing or entropy"),
            ("entropy", symbols + "getrandom@GLIBC_2.25 U\n", standard_c, "signing or entropy"),
            ("no verifier", "crypto_verify U\n", standard_c, "pinned verification symbol"),
            ("external crypto", symbols, standard_c + "(NEEDED) Shared library: [libcrypto.so.3]\n", "dynamic dependency"),
            ("loader search path", symbols, standard_c + "(RUNPATH) Library runpath: [/opt/extra]\n", "search path"),
        ):
            with self.subTest(case=case):
                builder.run.side_effect = (listing, dynamic)
                with self.assertRaisesRegex(LabError, expected):
                    _inspect(builder, binary, "x86_64", "crypto_verify")
        builder.run.side_effect = (symbols, standard_c)
        self.assertEqual(_inspect(builder, binary, "x86_64", "crypto_verify")["dynamic_libraries"], ["libc.so.6"])

    @patch("cryptogenesis.sovereign_pq._capture", return_value="")
    def test_read_only_mount_applies_only_to_the_selected_runtime(self, capture):
        workspace = Path("/fixture")
        policy = Mock()
        Sandbox(workspace, policy, read_only_workspace=True).run(".", ["test"])
        public = capture.call_args.args[0]
        binding = public.index(str(workspace))
        self.assertEqual(public[binding - 1:binding + 2], ["--ro-bind", str(workspace), "/lab"])
        Sandbox(workspace, policy).run(".", ["test"])
        builder = capture.call_args.args[0]
        binding = builder.index(str(workspace))
        self.assertEqual(builder[binding - 1:binding + 2], ["--bind", str(workspace), "/lab"])
