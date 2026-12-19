# Executed in the actual browser reader namespace and the pinned native adapter.
# A codec fixture only. No private material, chain creation or simulated vote.
from cryptogenesis.codec import CodecError

def check_adapter_limits():
    normal, expanded = ledger.MAX_BYTES, ledger.EXPANDED_TEST_ROUND_BYTES
    assert (normal, expanded) == (2 << 20, 3 << 20)

    def decode(capacity, raw, field="seals"):
        parts = dict(profile=json.dumps({"genesis": {"validator_capacity": capacity}}),
                     seals=[], checkpoints=[], receipts=[])
        parts[field] = [raw]
        return decode_parts(parts)[field][0]

    def reject(fn, *args):
        try:
            fn(*args)
        except CodecError:
            return
        raise AssertionError("codec accepted a disallowed input")

    # Use bounded strings so only total size is at issue.
    payload = ["x" * 250000] * 12 + [""]
    payload[-1] = "x" * (expanded - len(canonical(payload,max_bytes=expanded)))
    raw = canonical(payload, max_bytes=expanded)
    assert len(raw) == expanded
    v2 = ledger.EXPANDED_TEST_PROFILE
    assert decode(v2, raw) == payload
    assert seal_digest(SimpleNamespace(round_envelope_budget=expanded),payload) == hashlib.sha256(raw).hexdigest()
    reject(decode, v2, raw+b" ")
    reject(decode, v2, '{"height": 1,"height": 1}')
    reject(decode, v2, "NaN")
    reject(decode, v2, '"'+("x"*262145)+'"')
    reject(decode, v2, raw, "receipts")
    reject(decode, v2, raw, "checkpoints")
    reject(digest, payload)
    reject(seal_digest, SimpleNamespace(round_envelope_budget=normal),payload)
    for capacity in (None, ledger.COMPONENT_TEST_PROFILE, "unrecognized"):
        assert decode(capacity, b"0"+b" "*(normal-1)) == 0
        reject(decode, capacity, b"0"+b" "*normal)
    payload[-1] += "x"
    reject(seal_digest, SimpleNamespace(round_envelope_budget=expanded),payload)
    return True

if not __debug__ or not check_adapter_limits():
    raise RuntimeError("adapter wire checks unavailable")
