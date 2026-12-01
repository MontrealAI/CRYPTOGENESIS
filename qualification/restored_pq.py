"""Isolated state-machine rules for restoring a dormant PQ reserve."""

from base64 import b64encode
from types import MappingProxyType

from cryptogenesis.crypto import Algorithm, CryptoError, KeyPair, _decode_base64
from cryptogenesis.ledger import Ledger, LedgerError, _object

from .prepared_pq import INCUMBENT_FAMILIES, PreparedCrypto, PreparedLedger, SUITES


PROFILE = "restored-pq-research-v1"
REPLACEMENT = "faest-128f-v3-research"
REPLACEMENT_FAMILY = "aes-vole-research"
REPLACEMENT_DOMAIN = b"CRYPTOGENESIS/faest-128f-v3/research/v1\0"
PUBLIC_BYTES = 32
SIGNATURE_BYTES = 5170


def pq_retirements(retired):
    return set(retired) - {"elliptic-curve"}


class RestoredLedger(PreparedLedger):
    _PROFILE = PROFILE
    _LAUNCH_PROFILES = MappingProxyType({PROFILE: SUITES})
    _SIGNATURE_SUITES = MappingProxyType({
        **PreparedLedger._SIGNATURE_SUITES,
        REPLACEMENT: Algorithm(REPLACEMENT, "", REPLACEMENT_FAMILY, "", PUBLIC_BYTES, SIGNATURE_BYTES),
    })

    def __init__(self, genesis, crypto=None):
        if not isinstance(crypto, RestoredCrypto):
            raise LedgerError("restored research genesis requires both isolated PQ backends")
        super().__init__(genesis, crypto)
        self._state["admitted_reserves"] = []

    def _admitted_algorithms(self, state):
        return (*SUITES, *state["admitted_reserves"])

    def _policy(self, policy, retired, expected_version=None, *, admitted=SUITES):
        Ledger._policy(self, policy, retired, expected_version, admitted=admitted)
        active = {suite for suite in admitted if self._family(suite) not in retired}
        if set(policy["keys"]) != active or policy["threshold"] != 2:
            raise LedgerError("restored research policy requires every active suite with threshold two")

    def _governance_policy(self, state, kind, payload):
        if kind != "admit_reserve":
            return super()._governance_policy(state, kind, payload)
        _object(payload, {"algorithm"}, "reserve admission payload")
        retired = pq_retirements(state["retired_families"])
        if payload["algorithm"] != REPLACEMENT or state["admitted_reserves"] or len(retired) != 1 or not retired <= INCUMBENT_FAMILIES:
            raise LedgerError("replacement admission requires one retired standardized incumbent and no prior admission")
        return None, None

    def restoration_ready(self, state=None):
        state = self._state if state is None else state
        retired = pq_retirements(state["retired_families"])
        if len(retired) != 1 or REPLACEMENT not in state["admitted_reserves"]:
            return False
        active = {suite for suite in self._active_algorithms(state)}
        policies = list(state["validators"].values())
        for account in state["accounts"].values():
            policies.append(account["policy"])
            if account.get("recovery"):
                policies.append(account["recovery"])
        return len(active) == 3 and all(active <= policy["keys"].keys() for policy in policies)

    def _retirement(self, family, state):
        next_retired = super()._retirement(family, state)
        if pq_retirements(state["retired_families"]) and family != REPLACEMENT_FAMILY and not self.restoration_ready(state):
            raise LedgerError("replacement still needs authenticated enrollment for all current policies")
        return next_retired

    def authorization_suites(self, retired):
        current = super().authorization_suites(retired)
        if len(pq_retirements(retired)) >= 2 and REPLACEMENT_FAMILY not in retired:
            return (*current, REPLACEMENT)
        return current

    def _authorize(self, policy, signatures, message, retired, *, all_keys=False, exclude_retired=False):
        if (type(signatures) is dict and REPLACEMENT in signatures and not all_keys
                and len(pq_retirements(retired)) < 2):
            raise LedgerError("replacement remains dormant until a second PQ family retires")
        super()._authorize(policy, signatures, message, retired, all_keys=all_keys, exclude_retired=exclude_retired)


class RestoredCrypto(PreparedCrypto):
    """Bind FAEST bytes to the research domain and preserve the existing suites."""

    def __init__(self, bridge, replacement):
        super().__init__(bridge)
        self.replacement = replacement

    def validate_public_key(self, algorithm, public):
        if algorithm != REPLACEMENT:
            return super().validate_public_key(algorithm, public)
        try:
            return len(_decode_base64(public, PUBLIC_BYTES)) == PUBLIC_BYTES
        except CryptoError:
            return False

    def generate(self, algorithm):
        if algorithm != REPLACEMENT:
            return super().generate(algorithm)
        public, secret = self.replacement.keygen()
        return KeyPair(REPLACEMENT, secret, b64encode(public).decode("ascii"))

    def sign(self, key, message):
        if key.algorithm != REPLACEMENT:
            return super().sign(key, message)
        signature = self.replacement.sign(key.private_pem, REPLACEMENT_DOMAIN + message)
        return b64encode(signature).decode("ascii")

    def verify(self, algorithm, public, signature, message):
        if algorithm != REPLACEMENT:
            return super().verify(algorithm, public, signature, message)
        try:
            public_bytes = _decode_base64(public, PUBLIC_BYTES)
            signature_bytes = _decode_base64(signature, SIGNATURE_BYTES)
        except CryptoError:
            return False
        if len(public_bytes) != PUBLIC_BYTES or len(signature_bytes) != SIGNATURE_BYTES:
            return False
        return self.replacement.verify(public_bytes, REPLACEMENT_DOMAIN + message, signature_bytes)
