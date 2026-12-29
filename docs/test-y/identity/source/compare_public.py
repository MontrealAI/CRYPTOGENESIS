"""Offline public interoperability vector for TEST-Y, RC9 and index zero.

No wallet inputs. No signature or transaction is created. The OpenSSL test
provider is asked to encode only SubjectPublicKeyInfo. Never use this public
zero-entropy vector for a real account.
"""

import base64
import ctypes as C
from hashlib import sha256, sha384, sha3_384
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from zipfile import ZipFile

KIT = "SOVEREIGN-WALLET-RC9-531461ada348-TEST"
ZIP_SHA = "2a9a83f9c25857b370888cd69c380bc118fee48c14c2395fd32ace73afdfa23c"
WHEEL_SHA = "785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa"
GENESIS_SHA = "49ce73f064d7d091480c608ddfe9df3eef92f33809baa9b979b5b449544f89a8"

# Independently observed with the #427 JS adapters, English BIP-39 entropy
# bytes(32), no additional secret, on the exact TEST-Y chain at account index 0.
EXPECTED_ACCOUNT = "78f15abe7f266875c3987b0dd224e7301ef547729d91eca5195aa5798b96934a"
EXPECTED_FINGERPRINT = (
    "d3e416f3bce766ad91e3864ae5058f1d89d83ce2b4d757f76b19ac7501fca7e2f29650bdcf86e445b131d0edfd9e49b6:"
    "1efd63c0457fcd1c59b46c1bbb63a5ac17a9aeb7056afb24217264ad4abd5e02898194456565cfb20d2395baf9f8e4d4"
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def commit(domain, obj):
    payload = json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("ascii")
    message = b"CRYPTOGENESIS/digest/v1\0" + domain + b"\0" + payload
    return sha384(message).hexdigest() + ":" + sha3_384(message).hexdigest()


def public_der(memory, suite, material):
    # Use RC9's in-memory provider with the public-vector input. Only the
    # public DER leaves the provider. The private PEM encoder is never called.
    from cryptogenesis._evp import PTR, PROP, _checked
    from cryptogenesis.crypto import _algorithm
    from qualification.sovereign_key_recovery.reference import Param

    lib = memory.lib
    for name, restype, args in (
        ("OSSL_PARAM_construct_octet_string", Param, (C.c_char_p, PTR, C.c_size_t)),
        ("OSSL_PARAM_construct_end", Param, ()),
        ("EVP_PKEY_CTX_set_params", C.c_int, (PTR, C.POINTER(Param))),
    ):
        fn = getattr(lib, name)
        fn.restype, fn.argtypes = restype, args
    buf = C.create_string_buffer(material)
    try:
        alg = _algorithm(suite).openssl_name.encode("ascii")
        with memory._owned(
            lib.EVP_PKEY_CTX_new_from_name(None, alg, PROP), lib.EVP_PKEY_CTX_free
        ) as ctx:
            _checked(lib.EVP_PKEY_keygen_init(ctx))
            params = (Param * 2)(
                lib.OSSL_PARAM_construct_octet_string(b"seed", buf, len(material)),
                lib.OSSL_PARAM_construct_end(),
            )
            _checked(lib.EVP_PKEY_CTX_set_params(ctx, params))
            key = PTR()
            _checked(lib.EVP_PKEY_generate(ctx, C.byref(key)))
            with memory._owned(key, lib.EVP_PKEY_free):
                return memory._encode(key, public=True)
    finally:
        C.memset(buf, 0, len(buf))


def compare(genesis, library):
    from cryptogenesis import codec, ledger, wallet_sdk
    from cryptogenesis._evp import MemoryCrypto
    from qualification.sovereign_key_recovery import reference

    memory = MemoryCrypto(library)
    chain = commit(b"genesis", genesis)
    require(codec.digest("genesis", genesis) == chain, "chain mismatch")
    inputs = reference.derive_inputs(reference.encode_entropy(bytes(32)), "", chain, 0)
    names = ("ml-dsa-65", "slh-dsa-sha2-128f")
    identity = b"SOVEREIGN/native-account/v1\0" + chain.encode("ascii")
    keys = {}
    for suite in names:
        der = public_der(memory, suite, inputs[suite])
        keys[suite] = base64.b64encode(der).decode("ascii")
        identity += (
            b"\0" + suite.encode("ascii") + b"\0" + len(der).to_bytes(4, "big") + der
        )
    account = sha256(identity).hexdigest()
    pairs = {
        name: SimpleNamespace(algorithm=name, public_key=value)
        for name, value in keys.items()
    }
    require(reference.candidate_account_id(chain, pairs) == account, "account mismatch")
    body = {
        "schema": "cryptogenesis.wallet.receive.v1",
        "chain_id": chain,
        "account": account,
        "policy": {"version": 1, "threshold": 2, "keys": keys},
    }
    fingerprint = commit(b"wallet-receive-card", body)
    require(
        wallet_sdk.receive_card(chain, account, ledger.make_policy(keys))
        == {**body, "fingerprint": fingerprint},
        "receive card mismatch",
    )
    require(
        account == EXPECTED_ACCOUNT and fingerprint == EXPECTED_FINGERPRINT,
        "different result from the #427 JS adapters",
    )
    print(json.dumps({"account": account, "fingerprint": fingerprint}, sort_keys=True))


def main():
    require(
        len(sys.argv) == 2,
        "pass an absolute path to the OpenSSL 3.5+ libcrypto library",
    )
    root = Path("docs/test-y")
    genesis = (root / "ledger/genesis.json").read_bytes()
    require(sha256(genesis).hexdigest() == GENESIS_SHA, "unexpected TEST-Y Genesis")
    data = (root / "downloads" / (KIT + ".zip")).read_bytes()
    require(sha256(data).hexdigest() == ZIP_SHA, "unexpected WALLET kit")
    with ZipFile(BytesIO(data)) as kit:
        wheel = kit.read(
            KIT + "/cryptogenesis_omega_constitutional_test-8.8.8rc9-py3-none-any.whl"
        )
    require(sha256(wheel).hexdigest() == WHEEL_SHA, "unexpected RC9 wheel")
    with TemporaryDirectory() as tmp, ZipFile(BytesIO(wheel)) as source:
        for name in source.namelist():
            if (
                name.endswith(".py")
                or name == "qualification/sovereign_key_recovery/english.txt"
            ):
                source.extract(name, tmp)
        sys.path.insert(0, tmp)
        compare(json.loads(genesis), sys.argv[1])


if __name__ == "__main__":
    main()
