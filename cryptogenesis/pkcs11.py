"""Sign a reviewed detached custody request with a PKCS#11 RSA-PSS key."""

from __future__ import annotations

import argparse
import base64
from contextlib import contextmanager
import ctypes as C
from getpass import GetPassWarning, getpass
import hmac
import json
import os
from pathlib import Path
import re
import selectors
import stat
import sys
import time
import warnings

from . import crypto, custody, governance, wallet

ALGORITHM = "rsa-pss-3072-sha384"
RSA_BYTES = 384
MAX_PIN = 64
U = C.c_ulong
P = C.c_void_p
_TRUE = b"\x01"
_FALSE = b"\x00"
# PKCS#11 v2.40 names and native POSIX widths.
CKA_CLASS, CKA_TOKEN, CKA_PRIVATE = 0, 1, 2
CKA_KEY_TYPE, CKA_ID, CKA_SENSITIVE = 0x100, 0x102, 0x103
CKA_DECRYPT, CKA_UNWRAP, CKA_SIGN, CKA_SIGN_RECOVER = 0x105, 0x107, 0x108, 0x109
CKA_DERIVE = 0x10C
CKA_MODULUS, CKA_PUBLIC_EXPONENT = 0x120, 0x122
CKA_EXTRACTABLE, CKA_LOCAL, CKA_NEVER_EXTRACTABLE, CKA_ALWAYS_SENSITIVE = 0x162, 0x163, 0x164, 0x165
CKO_PRIVATE_KEY, CKK_RSA, CKF_SERIAL_SESSION, CKU_USER = 3, 0, 4, 1
CKM_SHA384_RSA_PKCS_PSS, CKM_SHA384, CKG_MGF1_SHA384 = 0x44, 0x260, 3


class TokenError(ValueError):
    """A token operation could not meet the independent custody policy."""


class Attribute(C.Structure):
    _fields_ = [("kind", U), ("value", P), ("size", U)]


class Mechanism(C.Structure):
    _fields_ = [("kind", U), ("parameter", P), ("size", U)]


class PSSParameters(C.Structure):
    _fields_ = [("hash_algorithm", U), ("mgf", U), ("salt_size", U)]


# Only this initial prefix of CK_FUNCTION_LIST is read. C_GetFunctionList
# is the one symbol that a portable module must expose.
_FUNCTION_NAMES = """
C_Initialize C_Finalize C_GetInfo C_GetFunctionList C_GetSlotList C_GetSlotInfo
C_GetTokenInfo C_GetMechanismList C_GetMechanismInfo C_InitToken C_InitPIN C_SetPIN
C_OpenSession C_CloseSession C_CloseAllSessions C_GetSessionInfo C_GetOperationState
C_SetOperationState C_Login C_Logout C_CreateObject C_CopyObject C_DestroyObject
C_GetObjectSize C_GetAttributeValue C_SetAttributeValue C_FindObjectsInit C_FindObjects
C_FindObjectsFinal C_EncryptInit C_Encrypt C_EncryptUpdate C_EncryptFinal C_DecryptInit
C_Decrypt C_DecryptUpdate C_DecryptFinal C_DigestInit C_Digest C_DigestUpdate C_DigestKey
C_DigestFinal C_SignInit C_Sign
""".split()


class FunctionList(C.Structure):
    _fields_ = [("major", C.c_ubyte), ("minor", C.c_ubyte), *[(name, P) for name in _FUNCTION_NAMES]]


_SIGNATURES = {
    "C_Initialize": (P,), "C_Finalize": (P,),
    "C_OpenSession": (U, U, P, P, C.POINTER(U)), "C_CloseSession": (U,),
    "C_Login": (U, U, P, U), "C_Logout": (U,),
    "C_FindObjectsInit": (U, C.POINTER(Attribute), U), "C_FindObjects": (U, C.POINTER(U), U, C.POINTER(U)),
    "C_FindObjectsFinal": (U,), "C_GetAttributeValue": (U, U, C.POINTER(Attribute), U),
    "C_SignInit": (U, C.POINTER(Mechanism), U), "C_Sign": (U, P, U, P, C.POINTER(U)),
}


def parse_uri(uri):
    """Accept a bounded RFC 7512 subset using a slot and one binary object ID."""
    if type(uri) is not str or len(uri) > 160 or not uri.startswith("pkcs11:") or "?" in uri:
        raise TokenError("use a PKCS#11 URI containing only slot-id, id, and type=private")
    pairs = [item.partition("=") for item in uri[len("pkcs11:"):].split(";")]
    if len(pairs) != 3 or any(separator != "=" for _, separator, _ in pairs):
        raise TokenError("invalid PKCS#11 object selector")
    fields = {name: value for name, _, value in pairs}
    if set(fields) != {"slot-id", "id", "type"} or fields["type"] != "private":
        raise TokenError("invalid or duplicate PKCS#11 object selector")
    if not re.fullmatch(r"0|[1-9][0-9]{0,19}", fields["slot-id"]):
        raise TokenError("invalid PKCS#11 slot")
    slot = int(fields["slot-id"])
    if not 0 <= slot < U(-1).value:
        raise TokenError("PKCS#11 slot outside the native range")
    ident = fields["id"]
    if not re.fullmatch(r"(?:%[0-9A-Fa-f]{2}){1,32}", ident):
        raise TokenError("PKCS#11 id must contain only percent-encoded bytes")
    return slot, bytes.fromhex(ident.replace("%", ""))


class Module:
    """Bind the required standard operations from a locally trusted native module."""

    def __init__(self, path):
        path = Path(path)
        if not path.is_absolute() or not path.is_file():
            raise TokenError("provide an absolute path to the trusted PKCS#11 shared library")
        try:
            self.library = C.CDLL(os.fspath(path), mode=C.RTLD_LOCAL)
            get_functions = self.library.C_GetFunctionList
        except (OSError, AttributeError) as exc:
            raise TokenError("trusted PKCS#11 library is unavailable") from exc
        get_functions.argtypes = [C.POINTER(C.POINTER(FunctionList))]
        get_functions.restype = U
        table = C.POINTER(FunctionList)()
        if get_functions(C.byref(table)) or not table:
            raise TokenError("PKCS#11 function list is unavailable")
        if table.contents.major not in (2, 3) or (table.contents.major, table.contents.minor) < (2, 40):
            raise TokenError("PKCS#11 version 2.40 or newer is required")
        self.functions = {}
        for name, arguments in _SIGNATURES.items():
            address = getattr(table.contents, name)
            if not address:
                raise TokenError("token module lacks a required PKCS#11 operation")
            self.functions[name] = C.CFUNCTYPE(U, *arguments)(address)

    def invoke(self, name, *arguments):
        result = self.functions[name](*arguments)
        if result:
            raise TokenError(f"PKCS#11 {name} refused the operation (0x{result:x})")


def _der(kind, value):
    size = len(value)
    if size < 128:
        return bytes((kind, size)) + value
    length = size.to_bytes((size.bit_length() + 7) // 8, "big")
    return bytes((kind, 128 | len(length))) + length + value


def _public_key(modulus, exponent):
    if len(modulus) != RSA_BYTES or modulus[0] < 128 or exponent != b"\x01\x00\x01":
        raise TokenError("the selected token key is outside the RSA-3072 profile")
    rsa_public = _der(0x30, _der(2, b"\x00" + modulus) + _der(2, exponent))
    descriptor = _der(0x30, bytes.fromhex("06092a864886f70d01010a") + crypto._RSA_PSS_PARAMETERS)
    return base64.b64encode(_der(0x30, descriptor + _der(3, b"\x00" + rsa_public))).decode("ascii")


class Signer:
    def __init__(self, module, session, key, backend):
        self.module, self.session, self.key, self.backend = module, session, key, backend
        public = _public_key(self._attribute(CKA_MODULUS, RSA_BYTES), self._attribute(CKA_PUBLIC_EXPONENT, 3))
        if not backend.validate_public_key(ALGORITHM, public):
            raise TokenError("the selected token public key failed policy validation")
        for attr in (CKA_TOKEN, CKA_PRIVATE, CKA_LOCAL, CKA_SIGN, CKA_SENSITIVE,
                     CKA_ALWAYS_SENSITIVE, CKA_NEVER_EXTRACTABLE):
            if self._attribute(attr, 1) != _TRUE:
                raise TokenError("token must report a locally generated, always-sensitive, nonextractable signing key")
        for attr in (CKA_EXTRACTABLE, CKA_DECRYPT, CKA_UNWRAP, CKA_SIGN_RECOVER, CKA_DERIVE):
            if self._attribute(attr, 1) != _FALSE:
                raise TokenError("token key must disallow export and non-profile operations")
        self.public_key = public

    def _attribute(self, kind, maximum):
        data = (C.c_ubyte * maximum)()
        attribute = Attribute(kind, C.cast(data, P), maximum)
        self.module.invoke("C_GetAttributeValue", self.session, self.key, C.byref(attribute), 1)
        if not 1 <= attribute.size <= maximum:
            raise TokenError("token did not disclose the required public key metadata")
        return bytes(data[:attribute.size])

    def sign(self, message):
        if type(message) is not bytes or not 1 <= len(message) <= crypto.MAX_MESSAGE_BYTES:
            raise TokenError("the signing transcript exceeds the supported length")
        parameters = PSSParameters(CKM_SHA384, CKG_MGF1_SHA384, 48)
        mechanism = Mechanism(CKM_SHA384_RSA_PKCS_PSS, C.cast(C.pointer(parameters), P), C.sizeof(parameters))
        self.module.invoke("C_SignInit", self.session, C.byref(mechanism), self.key)
        output = (C.c_ubyte * RSA_BYTES)()
        size = U(RSA_BYTES)
        self.module.invoke("C_Sign", self.session, message, len(message), output, C.byref(size))
        if size.value != RSA_BYTES:
            raise TokenError("unexpected token signature size")
        signature = base64.b64encode(output).decode("ascii")
        if not self.backend.verify(ALGORITHM, self.public_key, signature, message):
            raise TokenError("token signature does not match the exact approved RSA-PSS profile")
        return signature


def _find_key(module, session, identifier):
    kind, key_type = U(CKO_PRIVATE_KEY), U(CKK_RSA)
    ident = (C.c_ubyte * len(identifier)).from_buffer_copy(identifier)
    attrs = (Attribute * 3)(
        Attribute(CKA_CLASS, C.cast(C.pointer(kind), P), C.sizeof(kind)),
        Attribute(CKA_KEY_TYPE, C.cast(C.pointer(key_type), P), C.sizeof(key_type)),
        Attribute(CKA_ID, C.cast(ident, P), len(ident)),
    )
    module.invoke("C_FindObjectsInit", session, attrs, len(attrs))
    try:
        found = (U * 2)()
        count = U()
        module.invoke("C_FindObjects", session, found, len(found), C.byref(count))
        if count.value != 1:
            raise TokenError("token must contain one matching private key")
        key = found[0]
        module.invoke("C_FindObjects", session, found, len(found), C.byref(count))
        if count.value != 0:
            raise TokenError("token contains ambiguous matching private keys")
        return key
    finally:
        module.invoke("C_FindObjectsFinal", session)


@contextmanager
def open_signer(path, uri, pin, backend):
    if type(pin) is not bytearray or not 1 <= len(pin) <= MAX_PIN:
        raise TokenError("provide a bounded token PIN")
    slot, identifier = parse_uri(uri)
    module = Module(path)
    session = U()
    module.invoke("C_Initialize", None)
    try:
        module.invoke("C_OpenSession", slot, CKF_SERIAL_SESSION, None, None, C.byref(session))
        try:
            secret = (C.c_ubyte * len(pin)).from_buffer(pin)
            try:
                module.invoke("C_Login", session, CKU_USER, secret, len(pin))
            finally:
                C.memset(secret, 0, len(pin))
            try:
                yield Signer(module, session, _find_key(module, session, identifier), backend)
            finally:
                module.invoke("C_Logout", session)
        finally:
            module.invoke("C_CloseSession", session)
    finally:
        module.invoke("C_Finalize", None)


def _pin_from_fd(descriptor):
    info = os.fstat(descriptor)
    if stat.S_ISREG(info.st_mode):
        if info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise TokenError("PIN file must be private and owned by the operator")
    elif not stat.S_ISFIFO(info.st_mode):
        raise TokenError("read PIN from a pipe or a mode-0600 regular file")
    storage = bytearray(MAX_PIN + 2)
    used = 0
    try:
        with selectors.DefaultSelector() as ready:
            pipe = stat.S_ISFIFO(info.st_mode)
            if pipe:
                ready.register(descriptor, selectors.EVENT_READ)
            deadline = time.monotonic() + 10
            while used < len(storage):
                if pipe and not ready.select(max(0, deadline - time.monotonic())):
                    raise TokenError("PIN pipe did not provide a complete line")
                with memoryview(storage)[used:] as rest:
                    read = os.readv(descriptor, [rest])
                used += read
                if not read or storage.find(b"\n", 0, used) >= 0:
                    break
        if used and storage[used - 1] == 10:
            used -= 1
        if not 1 <= used <= MAX_PIN or any(storage[index] < 32 or storage[index] == 127 for index in range(used)):
            raise TokenError("PIN must be one bounded line of text")
        return storage[:used]
    finally:
        storage[:] = b"\x00" * len(storage)


def _prompt_pin():
    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        data = bytearray(getpass("PKCS#11 token PIN: "), "utf-8")
    if not 1 <= len(data) <= MAX_PIN:
        data[:] = b"\x00" * len(data)
        raise TokenError("provide a bounded token PIN")
    return data


def sign_request(ledger, request, approved_request, module, uri, pin, *, purpose="authorize"):
    """Use a token only after resolving the exact transaction and expected key."""
    custody._commitment(approved_request, "approved request")
    body, authorization, proof = custody._resolve(ledger, request, approved_request)
    expected = custody._eligible_key(ledger, authorization, proof, purpose, ALGORITHM)
    with open_signer(module, uri, pin, ledger.crypto) as signer:
        if not hmac.compare_digest(signer.public_key, expected):
            raise TokenError("the token key differs from the independently pinned signing policy")
        fragment = {"schema": custody.FRAGMENT_SCHEMA, "request_id": approved_request, "purpose": purpose,
                    "algorithm": ALGORITHM, "signature": signer.sign(custody._transaction_message(body, purpose))}
        fragment["receipt"] = signer.sign(custody._receipt_message(fragment))
    return fragment


def sign_governance_request(ledger, request, approved_request, module, uri, pin, *, member, purpose):
    """Create an approved governance fragment with a pinned token identity."""
    governance._commitment(approved_request, "approved request")
    _, body, requirements = governance._resolve(ledger, request, approved_request)
    expected = governance._eligible_key(ledger, body, requirements, member, ALGORITHM, purpose)
    with open_signer(module, uri, pin, ledger.crypto) as signer:
        if not hmac.compare_digest(signer.public_key, expected):
            raise TokenError("the token key differs from the independently pinned governance policy")
        fragment = {"schema": governance.FRAGMENT_SCHEMA, "request_id": approved_request, "validator": member,
                    "purpose": purpose, "algorithm": ALGORITHM,
                    "signature": signer.sign(governance._message(body, purpose))}
        fragment["receipt"] = signer.sign(governance._receipt_message(fragment))
    return fragment


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("public-key", "sign", "sign-governance"):
        command = commands.add_parser(name)
        command.add_argument("--module", type=Path, required=True)
        command.add_argument("--uri", required=True)
        command.add_argument("--pin-fd", type=int, help="read one line from an inherited private file or pipe descriptor")
        command.add_argument("--output", type=Path, required=True)
        if name != "public-key":
            custody._pinned_arguments(command)
            command.add_argument("--request", type=Path, required=True)
            command.add_argument("--approved-request", required=True)
            if name == "sign":
                command.add_argument("--purpose", choices=("authorize", "proof"), default="authorize")
            else:
                command.add_argument("--member", required=True)
                command.add_argument("--purpose", choices=governance.PURPOSES, default="approve")
    arguments = parser.parse_args(argv)
    pin = bytearray()
    try:
        parse_uri(arguments.uri)
        if arguments.output.exists() or arguments.output.is_symlink():
            raise TokenError("choose a new output file")
        if arguments.command != "public-key":
            ledger = custody.load_pinned_history(arguments.archive, arguments.expected_chain_id, arguments.expected_tip)
            request = wallet.read_json(arguments.request)
        pin = _prompt_pin() if arguments.pin_fd is None else _pin_from_fd(arguments.pin_fd)
        if arguments.command == "public-key":
            with open_signer(arguments.module, arguments.uri, pin, crypto.OpenSSLCrypto()) as signer:
                result = {"algorithm": ALGORITHM, "public_key": signer.public_key}
            wallet.write_json(arguments.output, result)
            print(json.dumps({"algorithm": ALGORITHM, "public_key_exported": True}))
        else:
            if arguments.command == "sign-governance":
                result = sign_governance_request(ledger, request, arguments.approved_request,
                                                 arguments.module, arguments.uri, pin,
                                                 member=arguments.member, purpose=arguments.purpose)
            else:
                result = sign_request(ledger, request, arguments.approved_request,
                                      arguments.module, arguments.uri, pin, purpose=arguments.purpose)
            wallet.write_json(arguments.output, result)
            print(json.dumps({"algorithm": ALGORITHM, "purpose": arguments.purpose,
                              "request_id": result["request_id"]}))
        return 0
    except (OSError, ValueError, GetPassWarning, EOFError) as exc:
        print(f"PKCS#11 custody stopped: {exc}", file=sys.stderr)
        return 2
    finally:
        pin[:] = b"\x00" * len(pin)


if __name__ == "__main__":
    raise SystemExit(main())
