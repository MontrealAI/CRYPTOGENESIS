"""Recognition of the one immutable Ω Asset v1 contract template."""

from base64 import b64encode
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from cryptogenesis.crypto import _decode_base64
from cryptogenesis.ledger import LedgerError


PROFILE = "omega-assets-v1"
TEMPLATE = Path(__file__).with_name("contracts") / "omega_asset.wat"
TEMPLATE_BYTES = 1132
TEMPLATE_SHA256 = "4cd079d40dcedb21a0cb8e86997ceed67c8d689ff18411aad6529c42830461cc"
NAME = b"sovereign.omega.v1"
PREFIX = bytes((0, 1 + len(NAME) + 96, len(NAME))) + NAME
MODULE_BYTES = TEMPLATE_BYTES + len(PREFIX) + 96
MODULE_BASE64_BYTES = 4 * ((MODULE_BYTES + 2) // 3)


@lru_cache(maxsize=1)
def _template():
    from wasmtime import wat2wasm

    code = bytes(wat2wasm(TEMPLATE.read_text(encoding="utf-8")))
    if len(code) != TEMPLATE_BYTES or sha256(code).hexdigest() != TEMPLATE_SHA256:
        raise LedgerError("Ω Asset template differs from its reviewed bytecode")
    return code


def make_module(commitment):
    left, right = commitment.split(":")
    return b64encode(_template() + PREFIX + bytes.fromhex(left + right)).decode("ascii")


def descriptor(encoded):
    """Read the exact fixed-size commitment. Never interpret metadata as code."""
    if type(encoded) is not str or len(encoded) != MODULE_BASE64_BYTES:
        return None
    try:
        code = _decode_base64(encoded, MODULE_BYTES)
    except ValueError:
        return None
    template = code[:TEMPLATE_BYTES]
    if (len(code) != MODULE_BYTES or code[TEMPLATE_BYTES:-96] != PREFIX
            or sha256(template).hexdigest() != TEMPLATE_SHA256):
        return None
    return code[-96:-48].hex() + ":" + code[-48:].hex()
