"""Qualify detached custody against a disposable real SoftHSM software token."""

from contextlib import ExitStack
import ctypes as C
import os
from pathlib import Path
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis import archive, crypto, custody, governance, ledger, pkcs11, wallet

U, P = pkcs11.U, pkcs11.P
A = pkcs11.Attribute


def _module_path():
    configured = os.environ.get("CRYPTOGENESIS_SOFTHSM_MODULE")
    if configured:
        path = Path(configured)
        if not path.is_absolute() or not path.is_file():
            raise ValueError("CRYPTOGENESIS_SOFTHSM_MODULE must be an absolute existing library path")
        return path
    candidates = (Path("/usr/lib/softhsm/libsofthsm2.so"),
                  *Path("/usr/lib").glob("*-linux-gnu/softhsm/libsofthsm2.so"))
    return next((path for path in candidates if path.is_file()), None)


def _vendor(module, name, arguments, *values):
    function = getattr(module.library, name)
    function.argtypes, function.restype = arguments, U
    return function(*values)


def _assert_vendor(module, name, arguments, *values):
    result = _vendor(module, name, arguments, *values)
    if result:
        raise AssertionError(f"disposable fixture {name} failed (0x{result:x})")


def _slots(module):
    count = U()
    slots = (U * 16)()
    types = (C.c_ubyte, C.POINTER(U), C.POINTER(U))
    count.value = len(slots)
    _assert_vendor(module, "C_GetSlotList", types, 1, slots, C.byref(count))
    return list(slots)[:count.value]


def _labeled_slot(module, label):
    for slot in _slots(module):
        info = C.create_string_buffer(512)
        _assert_vendor(module, "C_GetTokenInfo", (U, P), slot, info)
        if info.raw[:32] == label:
            return slot
    raise AssertionError("initialized token not found in isolated store")


def _attributes(mapping):
    storage = []
    fields = []
    for kind, value in mapping.items():
        if type(value) is bytes:
            stored = (C.c_ubyte * len(value)).from_buffer_copy(value)
        elif type(value) is bool:
            stored = C.c_ubyte(value)
        else:
            stored = U(value)
        storage.append(stored)
        fields.append(A(kind, C.cast(C.byref(stored), P), C.sizeof(stored)))
    return (A * len(fields))(*fields), storage


def _generate_key(module, session, identifier, exportable):
    public, public_storage = _attributes({
        pkcs11.CKA_TOKEN: True, pkcs11.CKA_ID: identifier, 0x121: 3072,
        pkcs11.CKA_PUBLIC_EXPONENT: b"\x01\x00\x01", 0x10A: True,
    })
    private, private_storage = _attributes({
        pkcs11.CKA_TOKEN: True, pkcs11.CKA_PRIVATE: True, pkcs11.CKA_ID: identifier,
        pkcs11.CKA_SENSITIVE: True, pkcs11.CKA_EXTRACTABLE: exportable, pkcs11.CKA_SIGN: True,
        pkcs11.CKA_DECRYPT: False, pkcs11.CKA_UNWRAP: False,
        pkcs11.CKA_SIGN_RECOVER: False, pkcs11.CKA_DERIVE: False,
    })
    pair_generation = pkcs11.Mechanism(0, None, 0)
    pub_handle, private_handle = U(), U()
    parameters = (U, C.POINTER(pkcs11.Mechanism), C.POINTER(A), U, C.POINTER(A), U,
                  C.POINTER(U), C.POINTER(U))
    _assert_vendor(module, "C_GenerateKeyPair", parameters, session, C.byref(pair_generation),
                   public, len(public), private, len(private), C.byref(pub_handle), C.byref(private_handle))
    return private_handle


class PKCS11InputTest(unittest.TestCase):
    def test_uri_and_pin_are_bounded(self):
        self.assertEqual(pkcs11.parse_uri("pkcs11:type=private;id=%A0%0b;slot-id=19"), (19, b"\xa0\x0b"))
        for uri in (
            "pkcs11:slot-id=1;id=%AB;type=private?pin-value=fixture",
            "pkcs11:slot-id=1;id=%AB;type=public",
            "pkcs11:slot-id=1;slot-id=1;id=%AB",
            "pkcs11:slot-id=1;id=text;type=private",
        ):
            with self.subTest(uri=uri), self.assertRaises(pkcs11.TokenError):
                pkcs11.parse_uri(uri)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "test-file"
            path.write_bytes(b"local-test-pin\n")
            path.chmod(0o644)
            with path.open("rb") as stream, self.assertRaisesRegex(pkcs11.TokenError, "private"):
                pkcs11._pin_from_fd(stream.fileno())
            path.chmod(0o600)
            with path.open("rb") as stream:
                self.assertEqual(pkcs11._pin_from_fd(stream.fileno()), b"local-test-pin")
            path.write_bytes(b"x" * 65)
            with path.open("rb") as stream, self.assertRaisesRegex(pkcs11.TokenError, "bounded"):
                pkcs11._pin_from_fd(stream.fileno())


class SoftHSMCustodyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module_path = _module_path()
        if cls.module_path is None:
            if os.environ.get("CRYPTOGENESIS_REQUIRE_SOFTHSM") == "1":
                raise RuntimeError("custody qualification requires a real SoftHSM library")
            raise unittest.SkipTest("Debian libsofthsm2 or CRYPTOGENESIS_SOFTHSM_MODULE is required")
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        cls.root = Path(stack.enter_context(TemporaryDirectory(prefix="cg-softhsm-")))
        tokens = cls.root / "tokens"
        tokens.mkdir(mode=0o700)
        config = cls.root / "softhsm2.conf"
        config.write_text(f"directories.tokendir = {tokens}\nobjectstore.backend = file\nlog.level = ERROR\n")
        stack.enter_context(patch.dict(os.environ, {"SOFTHSM2_CONF": str(config)}))
        cls.pin = secrets.token_hex(12).encode("ascii")
        so_pin = secrets.token_hex(12).encode("ascii")
        label = b"CryptoGenesis disposable".ljust(32, b" ")
        module = pkcs11.Module(cls.module_path)
        module.invoke("C_Initialize", None)
        try:
            info = C.create_string_buffer(512)
            _assert_vendor(module, "C_GetInfo", (P,), info)
            if info.raw[2:34].strip() != b"SoftHSM":
                raise AssertionError("qualification only provisions disposable SoftHSM stores")
            slots = _slots(module)
            if len(slots) != 1:
                raise AssertionError("disposable token store did not start empty")
            _assert_vendor(module, "C_GetTokenInfo", (U, P), slots[0], info)
            if U.from_buffer_copy(info.raw[96:96 + C.sizeof(U)]).value & 0x400:
                raise AssertionError("qualification must never initialize an existing token")
            _assert_vendor(module, "C_InitToken", (U, P, U, P), slots[0], so_pin, len(so_pin), label)
            cls.slot = _labeled_slot(module, label)
            session = U()
            module.invoke("C_OpenSession", cls.slot, pkcs11.CKF_SERIAL_SESSION | 2, None, None, C.byref(session))
            try:
                module.invoke("C_Login", session, 0, so_pin, len(so_pin))
                _assert_vendor(module, "C_InitPIN", (U, P, U), session, cls.pin, len(cls.pin))
                module.invoke("C_Logout", session)
                module.invoke("C_Login", session, pkcs11.CKU_USER, cls.pin, len(cls.pin))
                handle = _generate_key(module, session, b"\x01", False)
                _generate_key(module, session, b"\x02", False)
                _generate_key(module, session, b"\x03", True)
                exponent = A(0x123, None, 0)
                result = _vendor(module, "C_GetAttributeValue", (U, U, C.POINTER(A), U), session,
                                 handle, C.byref(exponent), 1)
                if result != 0x11 or exponent.size != U(-1).value:
                    raise AssertionError("fixture did not protect the private exponent")
                module.invoke("C_Logout", session)
            finally:
                module.invoke("C_CloseSession", session)
        finally:
            module.invoke("C_Finalize", None)
        # SoftHSM reassigns its stable numeric slot when reloading its store.
        module.invoke("C_Initialize", None)
        try:
            cls.slot = _labeled_slot(module, label)
        finally:
            module.invoke("C_Finalize", None)

    def _uri(self, number):
        return f"pkcs11:slot-id={self.slot};id=%{number:02x};type=private"

    def _token_command(self, command, output, *options):
        reader, writer = os.pipe()
        try:
            try:
                os.write(writer, self.pin + b"\n")
            finally:
                os.close(writer)
            return subprocess.run(
                [sys.executable, "-m", "cryptogenesis.pkcs11", command,
                 "--module", str(self.module_path), "--uri", self._uri(1), "--pin-fd", str(reader),
                 "--output", str(output), *options],
                pass_fds=(reader,), capture_output=True, timeout=30,
            )
        finally:
            os.close(reader)

    def _research_chain(self):
        backend = crypto.OpenSSLCrypto()
        suites = ("ml-dsa-65", "slh-dsa-sha2-128f")
        validators = tuple(f"v{index}" for index in range(1, 5))
        keys = {name: wallet.new_keys(backend, suites) for name in ("alice", "bob", *validators)}
        genesis = ledger.make_genesis(
            {"alice": {"balance": 23, "policy": ledger.make_policy(keys["alice"].values())},
             "bob": {"balance": 0, "policy": ledger.make_policy(keys["bob"].values())}},
            {name: ledger.make_policy(keys[name].values()) for name in validators},
            survivor_only_retirement=True,
            research_reserve=True,
        )
        chain = ledger.Ledger(genesis)
        blocks = []

        def certify(transaction):
            body = chain.prepare_block([transaction])
            certificate = {name: wallet.sign_message(backend, keys[name], ledger.block_message(body))
                           for name in validators[:3]}
            block = {"body": body, "certificate": certificate}
            chain.commit(block)
            blocks.append(block)

        for action, payload in (("retire_family", {"family": "elliptic-curve"}),
                                ("admit_reserve", {"algorithm": pkcs11.ALGORITHM})):
            body = chain.transaction(action, "governance", payload)
            approvals = {name: wallet.sign_message(backend, keys[name], ledger.tx_message(body))
                         for name in validators[:3]}
            certify(ledger.envelope(body, approvals=approvals))
        return chain, keys, blocks, certify

    def test_only_token_nonextractable_profile_is_admitted(self):
        backend = crypto.OpenSSLCrypto()
        with pkcs11.open_signer(self.module_path, self._uri(1), bytearray(self.pin), backend) as signer:
            self.assertTrue(backend.validate_public_key(pkcs11.ALGORITHM, signer.public_key))
            self.assertTrue(backend.verify(pkcs11.ALGORITHM, signer.public_key,
                                           signer.sign(b"approved token exercise"), b"approved token exercise"))
        with self.assertRaisesRegex(pkcs11.TokenError, "nonextractable"):
            with pkcs11.open_signer(self.module_path, self._uri(3), bytearray(self.pin), backend):
                self.fail("extractable token key entered the signing profile")
        with self.assertRaisesRegex(pkcs11.TokenError, "one matching"):
            with pkcs11.open_signer(self.module_path, self._uri(8), bytearray(self.pin), backend):
                self.fail("nonexistent token key entered the signing profile")

    def test_real_detached_proof_and_custody_signature_finalize(self):
        chain, keys, blocks, certify = self._research_chain()
        public_path = self.root / "rsa-public.json"
        exported = self._token_command("public-key", public_path)
        self.assertEqual(exported.returncode, 0, exported.stderr.decode())
        token_public = wallet.read_json(public_path)["public_key"]
        pq = keys["alice"]["ml-dsa-65"]
        replacement = ledger.make_policy({"ml-dsa-65": pq.public_key, pkcs11.ALGORITHM: token_public}, version=2)
        rotation = custody.prepare_request(chain, "rotate", "alice", {"policy": replacement})
        request_id = custody.inspect_request(chain, rotation)["request_id"]
        signatures = []
        for algorithm, key in keys["alice"].items():
            private = self.root / f"detached-{algorithm}.wallet.json"
            wallet.save_wallet(private, {algorithm: key})
            signatures.append(custody.sign_request(chain, rotation, request_id, private, algorithm))
            if algorithm == "ml-dsa-65":
                signatures.append(custody.sign_request(chain, rotation, request_id, private, algorithm, purpose="proof"))

        signatures.append(pkcs11.sign_request(chain, rotation, request_id, self.module_path,
                                              self._uri(1), bytearray(self.pin), purpose="proof"))
        certify(custody.combine_fragments(chain, rotation, request_id, signatures))

        transaction = custody.prepare_request(chain, "transfer", "alice", {"to": "bob", "amount": 7})
        request_id = custody.inspect_request(chain, transaction)["request_id"]
        pinned_archive = self.root / "prior-ledger.jsonl"
        archive.write_archive(pinned_archive, chain.genesis, blocks)
        request_path, fragment_path = self.root / "request.json", self.root / "fragment.json"
        wallet.write_json(request_path, transaction)
        with patch.object(pkcs11.Signer, "sign", side_effect=AssertionError("wrong key signed")):
            with self.assertRaisesRegex(pkcs11.TokenError, "differs from"):
                pkcs11.sign_request(chain, transaction, request_id, self.module_path, self._uri(2), bytearray(self.pin))

        result = self._token_command("sign", fragment_path, "--request", str(request_path),
                                     "--approved-request", request_id, "--archive", str(pinned_archive),
                                     "--expected-chain-id", chain.chain_id, "--expected-tip", chain.tip)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.assertNotIn(self.pin, result.stdout + result.stderr)
        token = wallet.read_json(fragment_path)
        pq_fragment = custody.sign_request(chain, transaction, request_id,
                                           self.root / "detached-ml-dsa-65.wallet.json", "ml-dsa-65")
        with self.assertRaisesRegex(ValueError, "threshold|insufficient"):
            custody.combine_fragments(chain, transaction, request_id, [token])
        certify(custody.combine_fragments(chain, transaction, request_id, [token, pq_fragment]))
        self.assertEqual(chain.height, 4)
        self.assertEqual(chain.state["accounts"]["alice"]["balance"], 16)
        self.assertEqual(chain.state["accounts"]["bob"]["balance"], 7)

    def test_governance_command_proves_the_enrolled_token_key(self):
        chain, keys, blocks, certify = self._research_chain()
        with pkcs11.open_signer(self.module_path, self._uri(1), bytearray(self.pin), chain.crypto) as signer:
            token_public = signer.public_key
        replacement = ledger.make_policy({"ml-dsa-65": keys["v1"]["ml-dsa-65"].public_key,
                                          pkcs11.ALGORITHM: token_public}, version=2)
        action = governance.prepare_request(chain, "rotate_validator", {"validator": "v1", "policy": replacement})
        approved = governance.inspect_request(chain, action)["request_id"]
        archive_path = self.root / "governance-ledger.jsonl"
        request_path = self.root / "governance-request.json"
        fragment_path = self.root / "governance-fragment.json"
        archive.write_archive(archive_path, chain.genesis, blocks)
        wallet.write_json(request_path, action)
        result = self._token_command("sign-governance", fragment_path, "--request", str(request_path),
                                     "--approved-request", approved, "--archive", str(archive_path),
                                     "--expected-chain-id", chain.chain_id, "--expected-tip", chain.tip,
                                     "--member", "v1", "--purpose", "proof")
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.assertNotIn(self.pin, result.stdout + result.stderr)
        fragments = [wallet.read_json(fragment_path)]
        for member in ("v1", "v2", "v3"):
            path = self.root / f"governance-{member}.wallet.json"
            wallet.save_wallet(path, keys[member])
            for algorithm in keys[member]:
                fragments.append(governance.sign_request(chain, action, approved, path, member, algorithm))
            if member == "v1":
                fragments.append(governance.sign_request(chain, action, approved, path, member, "ml-dsa-65",
                                                          purpose="proof"))
        certify(governance.combine_fragments(chain, action, approved, fragments))
        self.assertEqual(chain.state["validators"]["v1"], replacement)


if __name__ == "__main__":
    unittest.main()
