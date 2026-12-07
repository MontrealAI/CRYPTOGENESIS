"""Chain-bound presentation of the existing native EVM account namespace.

A 20-byte address is a compatibility identifier, never a native signing key
or a stand-alone payment destination. Only use a separately verified ledger.
"""

import ctypes as C
import re

REFERENCE = "cryptogenesis.wallet.evm-address.v1"
_HEX = re.compile(r"[0-9a-f]{40}\Z")


def checksum_address(raw, crypto):
    """ERC-55 using the selected OpenSSL default provider, not SHA3-256."""
    if type(raw) is not str or _HEX.fullmatch(raw) is None:
        raise ValueError("expected a canonical 20-byte address")
    message = raw.encode("ascii")
    if crypto.memory is not None:
        try:
            digest = crypto.memory.lib.EVP_Q_digest
        except AttributeError:
            raise ValueError("Keccak is unavailable in the selected backend") from None
        digest.restype = C.c_int
        digest.argtypes = (C.c_void_p, C.c_char_p, C.c_char_p, C.c_void_p,
                           C.c_size_t, C.c_void_p, C.POINTER(C.c_size_t))
        source = C.create_string_buffer(message)
        output = C.create_string_buffer(32)
        size = C.c_size_t()
        if digest(None, b"KECCAK-256", b"provider=default", source, len(message),
                  output, C.byref(size)) != 1 or size.value != 32:
            raise ValueError("Keccak is unavailable in the selected backend")
        hashed = output.raw
    else:
        hashed = crypto._run(["dgst", "-keccak-256", "-binary", *crypto._provider_options()],
                             input_bytes=message).stdout
    if len(hashed) != 32:
        raise ValueError("invalid Keccak digest length")
    return "0x" + "".join(c.upper() if int(h, 16) >= 8 else c
                          for c, h in zip(raw, hashed.hex()[:40], strict=True))


def describe(verified_ledger, account):
    """Derive an alias from the certified account, never from a supplied key/address."""
    from .ledger import _identifier
    from .native_accounts import Accounts
    from .wallet_sdk import address
    from sovereign_compute.evm import native_address

    account = _identifier(account, "receiving account")
    # The ledger is the same locally verified snapshot used by the native wallet.
    # Do not materialize a second index or accept a gateway's address mapping.
    state = verified_ledger._state
    accounts = state["accounts"]
    record = accounts.get(account)
    if record is None or "compute" not in state or "compute_id" not in record:
        raise ValueError("no certified native Compute address for this account")
    identity = record["compute_id"]
    if type(identity) is not int or not 1 <= identity <= len(accounts):
        raise ValueError("invalid certified native Compute identity")
    if isinstance(accounts, Accounts):
        unique = accounts.compute_name(identity) == account
    else:
        unique = [name for name, row in accounts.items() if row.get("compute_id") == identity] == [account]
    if not unique:
        raise ValueError("ambiguous native Compute identity")
    raw = native_address(identity)
    if raw in state["compute"].get("evm", {}):
        raise ValueError("native compatibility identifier overlaps an EVM account record")
    return {"schema": REFERENCE, "chain_id": verified_ledger.chain_id, "account": account,
            "evm_address": checksum_address(raw, verified_ledger.crypto),
            "native_address": address(verified_ledger.chain_id, account)}


def resolve(verified_ledger, reference):
    """Recompute every field against the selected certified native network."""
    if (type(reference) is not dict or set(reference) !=
            {"schema", "chain_id", "account", "evm_address", "native_address"}
            or reference["schema"] != REFERENCE or reference["chain_id"] != verified_ledger.chain_id):
        raise ValueError("a complete SOVEREIGN network-bound address reference is required")
    expected = describe(verified_ledger, reference["account"])
    if reference != expected:
        raise ValueError("address reference differs from the certified native identity")
    return expected["native_address"]


def prepare_transfer(verified_ledger, actor, reference, amount, fee):
    """Use the existing exact native transfer review; no new authorization path."""
    from .wallet_sdk import TRANSFER_HANDOFF, prepare_transfer_handoff

    proposal = {"schema": TRANSFER_HANDOFF, "chain_id": verified_ledger.chain_id, "actor": actor,
                "recipient": resolve(verified_ledger, reference), "amount": amount, "fee": fee}
    return prepare_transfer_handoff(verified_ledger, proposal, actor)


PAYMENT_PREFIX = "sovereign:pay-native:v1:"
MAX_PAYMENT_ADDRESS = 384
_PAYMENT = re.compile(
    r"sovereign:pay-native:v1:([0-9a-f]{96}:[0-9a-f]{96}):"
    r"(0x[0-9a-fA-F]{40}):([A-Za-z0-9][A-Za-z0-9_.:-]{0,63})\Z"
)


def payment_address(verified_ledger, account):
    """Canonical native-currency payment reference, not an executable request."""
    ref = describe(verified_ledger, account)
    return PAYMENT_PREFIX + ref["chain_id"] + ":" + ref["evm_address"] + ":" + ref["account"]


def resolve_payment(verified_ledger, value):
    """Resolve both identities against the same locally verified native state."""
    if type(value) is not str or len(value) > MAX_PAYMENT_ADDRESS:
        raise ValueError("invalid native payment address")
    parsed = _PAYMENT.fullmatch(value)
    if parsed is None:
        raise ValueError("invalid native payment address")
    chain, alias, account = parsed.groups()
    if chain != verified_ledger.chain_id:
        raise ValueError("payment address belongs to a different SOVEREIGN network")
    ref = describe(verified_ledger, account)
    if alias != ref["evm_address"]:
        raise ValueError("payment identifier differs from the certified native account")
    return ref["native_address"]
