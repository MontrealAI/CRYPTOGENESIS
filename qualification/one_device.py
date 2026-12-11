"""Bounded ONE transport and independent native TEST payment review.

The caller supplies an independently verified local ledger and owner. The device
callback runs on the trusted side, displays the complete review, and returns
the observed request ID on local confirmation, or None on cancellation. The
host never provides the confirmation, an approval flag or a signing transcript.
The in-memory example is not hardware attestation or a physical custody test.
"""

from hashlib import sha256
from struct import Struct

from cryptogenesis import codec, custody, ledger, wallet, wallet_sdk

HEADER = Struct("!4sBHHI32s32s")
MAGIC = b"ONE1"
REQUEST, RESPONSE = 1, 2
FRAME_LIMIT = 1024
CHUNK = FRAME_LIMIT - HEADER.size
LENGTH = Struct("!H")
LIMITS = {REQUEST: 8192, RESPONSE: 65536}
ALGORITHMS = ledger.PQ_ONLY_ALGORITHMS


def capabilities():
    return {"interface": "sovereign.one-test.v1", "network": "TEST", "operations": ["transfer"],
            "algorithms": list(ALGORITHMS), "maximum_frame": FRAME_LIMIT,
            "maximum_request": LIMITS[REQUEST], "maximum_response": LIMITS[RESPONSE],
            "physical_qualification": False}


def write_frames(port, frames):
    """Write one delimited batch to a timeout-configured binary stream."""
    limit = 2 * ((max(LIMITS.values()) + CHUNK - 1) // CHUNK)
    for index, frame in enumerate(frames):
        if index >= limit or type(frame) is not bytes or not HEADER.size < len(frame) <= FRAME_LIMIT:
            raise ValueError("invalid ONE stream frame")
        remaining = memoryview(LENGTH.pack(len(frame)) + frame)
        while remaining:
            written = port.write(remaining)
            if type(written) is not int or not 0 < written <= len(remaining):
                raise OSError("ONE write interrupted, delivery unknown")
            remaining = remaining[written:]
    if port.write(LENGTH.pack(0)) != LENGTH.size:
        raise OSError("ONE batch incomplete, delivery unknown")
    port.flush()


def read_frames(port):
    """Read one batch from a wired transport. The caller supplies its I/O deadline."""
    def exact(size):
        data = bytearray()
        while len(data) < size:
            chunk = port.read(size - len(data))
            if type(chunk) is not bytes or not 0 < len(chunk) <= size - len(data):
                raise OSError("ONE connection interrupted, outcome unknown")
            data.extend(chunk)
        return bytes(data)

    limit = 2 * ((max(LIMITS.values()) + CHUNK - 1) // CHUNK)
    for index in range(limit + 1):
        size, = LENGTH.unpack(exact(LENGTH.size))
        if not size and index:
            return
        if index == limit or not HEADER.size < size <= FRAME_LIMIT:
            raise ValueError("invalid ONE batch")
        yield exact(size)


def _frames(kind, raw, request_hash):
    if not 0 < len(raw) <= LIMITS[kind]:
        raise ValueError("message outside the ONE transfer limit")
    count = (len(raw) + CHUNK - 1) // CHUNK
    digest = sha256(raw).digest()
    return tuple(HEADER.pack(MAGIC, kind, i, count, len(raw), request_hash, digest)
                 + raw[i*CHUNK:(i+1)*CHUNK] for i in range(count))


def _receive(frames, kind, expected=None):
    """Assemble one complete transmission. Accept identical bounded retries only."""
    chunks = {}
    identity = None
    for received, frame in enumerate(frames, 1):
        if type(frame) is not bytes or not HEADER.size < len(frame) <= FRAME_LIMIT:
            raise ValueError("invalid ONE frame length")
        magic, message, index, count, size, request_hash, digest = HEADER.unpack_from(frame)
        if (magic != MAGIC or message != kind or not 0 < size <= LIMITS[kind]
                or count != (size + CHUNK - 1) // CHUNK or index >= count
                or received > 2 * count or len(frame) - HEADER.size != min(CHUNK, size - index * CHUNK)):
            raise ValueError("inconsistent ONE bounds")
        if expected is not None and request_hash != expected:
            raise ValueError("wrong ONE request")
        current = (count, size, request_hash, digest)
        if identity is not None and current != identity:
            raise ValueError("interleaved ONE messages")
        identity = current
        data = frame[HEADER.size:]
        if chunks.setdefault(index, data) != data:
            raise ValueError("conflicting ONE frame")
    if identity is None or len(chunks) != identity[0]:
        raise ValueError("incomplete ONE message")
    raw = b"".join(chunks[i] for i in range(count))
    if sha256(raw).digest() != digest or (kind == REQUEST and request_hash != digest):
        raise ValueError("ONE message digest mismatch")
    document = codec.loads(raw, max_bytes=LIMITS[kind])
    if codec.canonical(document) != raw:
        raise ValueError("noncanonical ONE message")
    return document, request_hash


def transfer_frames(request):
    raw = codec.canonical(request, max_bytes=LIMITS[REQUEST])
    return _frames(REQUEST, raw, sha256(raw).digest())


def _review(chain, owner, request):
    profile = chain.genesis
    if (profile.get("validator_capacity") not in (ledger.COMPONENT_TEST_PROFILE, ledger.COMMITTEE_TEST_PROFILE)
            or profile.get("launch_profile") != ledger.PQ_ONLY_LAUNCH_PROFILE
            or profile.get("native_asset") != {"symbol": "TEST", "decimals": 0}
            or "financial_authority" in profile or "evolution_registry" in profile):
        raise ValueError("ONE requires an isolated native TEST chain")
    ledger._object(request, {"schema", "anchor", "transaction"}, "ONE request")
    body = ledger._object(request["transaction"], label="ONE payment")
    if body.get("kind") != "transfer" or body.get("actor") != ledger._identifier(owner, "selected owner"):
        raise ValueError("only the selected owner's transfer may be reviewed")
    pay = ledger._object(body.get("payload"), {"amount", "fee", "to"}, "simple transfer")
    info = custody.inspect_request(chain, request)
    policy = info["authorization_policy"]
    if (set(policy["keys"]) != set(ALGORITHMS) or policy["threshold"] != 2
            or not chain._policy_ready(policy, set(chain.state["retired_families"]))):
        raise ValueError("the full dual-family policy is required")
    return {"request_id": info["request_id"], "network": "TEST", "checkpoint": info["anchor"],
            "from": owner, "recipient": wallet_sdk.address(chain.chain_id, pay["to"]),
            "amount_atoms": pay["amount"], "fee_atoms": pay["fee"],
            "maximum_debit_atoms": pay["amount"] + pay["fee"], "nonce": body["nonce"],
            "valid_until_height": body["valid_until"], "policy_version": body["policy_version"],
            "delegated": False}


def inspect(chain, owner, frames):
    request, _ = _receive(frames, REQUEST)
    return _review(chain, owner, request)


def respond(chain, owner, frames, *, confirm, device):
    """Device side. Perform a complete local review and return an all-or-nothing response."""
    request, request_hash = _receive(frames, REQUEST)
    display = _review(chain, owner, request)
    approved = display["request_id"]
    choice = confirm(display)
    if choice is None:
        raise ValueError("review cancelled")
    if choice != approved or _review(chain, owner, request)["request_id"] != approved:
        raise ValueError("approval changed")
    fragments = [wallet_sdk.sign_with_device(chain, request, approved, family, "authorize", device)
                 for family in ALGORITHMS]
    wallet_sdk.assemble(chain, request, approved, fragments)
    return _frames(RESPONSE, codec.canonical(fragments, max_bytes=LIMITS[RESPONSE]), request_hash)


def verify(chain, owner, request, frames):
    """Host side. Recheck each native signature and its receipt before assembly."""
    raw = codec.canonical(request, max_bytes=LIMITS[REQUEST])
    request = codec.loads(raw)
    display = _review(chain, owner, request)
    fragments, _ = _receive(frames, RESPONSE, sha256(raw).digest())
    if (type(fragments) is not list or len(fragments) != 2 or
            any(type(f) is not dict or f.get("purpose") != "authorize" or f.get("algorithm") != family
                for f, family in zip(fragments, ALGORITHMS, strict=True))):
        raise ValueError("ONE requires both ordered authorization fragments")
    return wallet_sdk.assemble(chain, request, display["request_id"], fragments)


def continuity(providers, unavailable=()):
    """Report common dependencies without mistaking algorithm diversity for independent custody."""
    ledger._object(providers, set(ALGORITHMS), "ONE providers")
    if type(unavailable) not in (tuple, list) or not set(unavailable) <= set(ALGORITHMS):
        raise ValueError("unknown unavailable family")
    for name in providers.values():
        ledger._identifier(name, "provider")
    return {"required_algorithms": list(ALGORITHMS), "provider_count": len(set(providers.values())),
            "shared_provider": len(set(providers.values())) == 1, "hold_required": bool(unavailable),
            "independent_custody_proven": False, "signing_authorized": False}


def _fixture():
    from .unified_network import StandardCrypto
    from .unified_rules import StandardNativeLedger

    backend = StandardCrypto()
    validators = tuple(f"seat-{i}" for i in range(4))
    governors = tuple(f"governor-{i}" for i in range(4))
    accounts = ("alice", "bob", "fees")
    keys = {k: wallet.new_keys(backend, ALGORITHMS) for k in (*accounts, *validators, *governors)}
    policies = {k: ledger.make_policy(pair.values()) for k, pair in keys.items()}
    genesis = ledger.make_genesis(
        {k: {"balance": 100 if k == "alice" else 0, "policy": policies[k]} for k in accounts},
        {k: policies[k] for k in validators}, name="ONE disposable native TEST", pq_only=True,
        native_asset={"symbol": "TEST", "decimals": 0}, validator_replacement=True,
        native_rounds=True, sustained_rounds=True, governors={k: policies[k] for k in governors},
        native_fees={"collector": "fees", "transfer": 2, "registration": 1},
        validator_capacity=ledger.COMPONENT_TEST_PROFILE)
    return StandardNativeLedger(genesis, backend), validators, keys


def _simulator(backend, keys):
    from base64 import b64decode

    def device(review, transcript):
        return backend.sign(keys[transcript["algorithm"]], b64decode(transcript["message_base64"], validate=True))
    return device


def rehearse():
    """Confirm, certify, and replay an ephemeral native TEST transfer."""
    from .unified_network import StandardCrypto, verify_certified
    from .unified_rules import StandardNativeLedger
    from .wallet_journey import SealingFixture

    chain, roles, keys = _fixture()
    request = wallet_sdk.prepare(chain, "transfer", "alice", {"to": "bob", "amount": 25})["request"]
    frames = transfer_frames(request)
    device_chain = StandardNativeLedger(chain.genesis, StandardCrypto())
    review = inspect(device_chain, "alice", frames)

    def confirm(display):
        if display["maximum_debit_atoms"] == 27 and display["recipient"] == wallet_sdk.address(chain.chain_id, "bob"):
            return display["request_id"]
        return None

    response = respond(device_chain, "alice", frames, confirm=confirm,
                       device=_simulator(device_chain.crypto, keys["alice"]))
    tx = verify(chain, "alice", request, response)
    network = SealingFixture(chain, roles, keys)
    network.include(tx["envelope"])
    replay = verify_certified(StandardNativeLedger(chain.genesis, StandardCrypto()), network.seals[0])
    receipt = wallet_sdk.certify([network.seals[0]["native_block"]], tx["id"])
    balances = {name: replay.state["accounts"][name]["balance"] for name in ("alice", "bob", "fees")}
    if not receipt or balances != {"alice": 73, "bob": 25, "fees": 2}:
        raise ValueError("ONE payment readback failed")
    providers = {family: "openssl" for family in ALGORITHMS}
    return {**capabilities(), "review": review, "status": "certified-test", "receipt": receipt,
            "balances_atoms": balances, "request_frames": len(frames), "response_frames": len(response),
            "one_family_unavailable": continuity(providers, [ALGORITHMS[0]]),
            "physical_device": False, "production_authorized": False}


if __name__ == "__main__":
    print(codec.canonical(rehearse()).decode("ascii"))
