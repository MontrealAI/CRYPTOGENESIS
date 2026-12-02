"""Private qualification rules for an opt-in valueless prepared PQ reserve."""

from base64 import b64encode
from types import MappingProxyType

from cryptogenesis.codec import canonical
from cryptogenesis.crypto import Algorithm, CryptoError, KeyPair, OpenSSLCrypto, SUPPORTED_ALGORITHMS, _decode_base64
from cryptogenesis.ledger import Ledger, LedgerError, PQ_ONLY_ALGORITHMS, make_genesis


PROFILE = "prepared-pq-research-v1"
RESERVE = "sqisign-p324-3-research"
SUITES = (*PQ_ONLY_ALGORITHMS, RESERVE)
INCUMBENT_FAMILIES = frozenset(SUPPORTED_ALGORITHMS[suite].family for suite in PQ_ONLY_ALGORITHMS)
ASSET = MappingProxyType({"symbol": "PQLAB", "decimals": 0})
RESERVE_DOMAIN = b"CRYPTOGENESIS/sqisign-p324-3/research/v1\0"
GENESIS_DOMAIN = b"CRYPTOGENESIS/prepared-pq/genesis-possession/v1\0"


class PreparedLedger(Ledger):
    _PROFILE = PROFILE
    _ALLOW_VALIDATOR_REPLACEMENT = False
    _LAUNCH_PROFILES = MappingProxyType({PROFILE: SUITES})
    _SIGNATURE_SUITES = MappingProxyType({
        **SUPPORTED_ALGORITHMS, RESERVE: Algorithm(RESERVE, "", "isogeny-research", "", 83, 200),
    })

    def __init__(self, genesis, crypto=None):
        if not isinstance(crypto, PreparedCrypto):
            raise LedgerError("prepared research genesis requires the isolated SQIsign backend")
        if (type(genesis) is not dict or genesis.get("launch_profile") != self._PROFILE
                or genesis.get("native_asset") != dict(ASSET)
                or ("validator_membership" in genesis) != self._ALLOW_VALIDATOR_REPLACEMENT):
            raise LedgerError("prepared research genesis must use the fixed valueless profile")
        super().__init__(genesis, crypto)

    def _policy(self, policy, retired, expected_version=None, *, admitted=SUITES):
        super()._policy(policy, retired, expected_version, admitted=admitted)
        active = {suite for suite in SUITES if self._family(suite) not in retired}
        if set(policy["keys"]) != active or policy["threshold"] != 2:
            raise LedgerError("prepared research policy requires every active suite with threshold two")

    def authorization_suites(self, retired):
        # The reserve may prove possession while dormant. It can contribute
        # to authority only in or after an incumbent-family exit.
        use_reserve = bool(INCUMBENT_FAMILIES.intersection(retired))
        return tuple(suite for suite in SUITES if self._family(suite) not in retired
                     and (suite != RESERVE or use_reserve))

    def _authorize(self, policy, signatures, message, retired, *, all_keys=False, exclude_retired=False):
        if (type(signatures) is dict and RESERVE in signatures and not all_keys
                and not INCUMBENT_FAMILIES.intersection(retired)):
            raise LedgerError("the prepared reserve is dormant until incumbent-family retirement")
        super()._authorize(policy, signatures, message, retired, all_keys=all_keys, exclude_retired=exclude_retired)

    def _execute(self, transactions, height, *, share_payment_rows=False):
        if type(transactions) is list and len(transactions) > 1 and any(
            type(item) is dict and type(item.get("body")) is dict and item["body"].get("kind") == "retire_family"
            for item in transactions
        ):
            raise LedgerError("prepared retirement must be certified in its own block")
        return super()._execute(transactions, height, share_payment_rows=share_payment_rows)

    def verify_genesis_possession(self, bundle):
        if type(bundle) is not dict or set(bundle) != {"chain_id", "accounts", "validators"}:
            raise LedgerError("invalid prepared genesis possession bundle")
        if bundle["chain_id"] != self.chain_id:
            raise LedgerError("prepared genesis possession refers to a different chain")
        for role in ("accounts", "validators"):
            policies = self._genesis[role]
            proofs = bundle[role]
            if type(proofs) is not dict or proofs.keys() != policies.keys():
                raise LedgerError("prepared genesis possession must cover every enrolled identity")
            for identity, policy in policies.items():
                actual = policy["policy"] if role == "accounts" else policy
                self._authorize(actual, proofs[identity], genesis_possession(self.chain_id, role, identity),
                                ["elliptic-curve"], all_keys=True)


def genesis(accounts, validators, name, *, profile=PROFILE):
    initial = make_genesis(accounts, validators, name, pq_only=True, native_asset=dict(ASSET))
    initial["launch_profile"] = profile
    return initial


def genesis_possession(chain_id, role, identity):
    return GENESIS_DOMAIN + canonical({"chain_id": chain_id, "role": role, "identity": identity})


class PreparedCrypto:
    """Adapt a pinned, offline qualification bridge to the ledger verifier."""

    def __init__(self, bridge):
        self.bridge = bridge
        self.standard = OpenSSLCrypto()

    def validate_public_key(self, algorithm, public):
        if algorithm != RESERVE:
            return self.standard.validate_public_key(algorithm, public)
        try:
            return len(_decode_base64(public, 83)) == 83
        except CryptoError:
            return False

    def generate(self, algorithm):
        if algorithm != RESERVE:
            return self.standard.generate(algorithm)
        public, secret = self.bridge.keygen()
        return KeyPair(RESERVE, secret, b64encode(public).decode("ascii"))

    def sign(self, key, message):
        if key.algorithm != RESERVE:
            return self.standard.sign(key, message)
        return b64encode(self.bridge.sign(key.private_pem, RESERVE_DOMAIN + message)).decode("ascii")

    def verify(self, algorithm, public, signature, message):
        if algorithm != RESERVE:
            return self.standard.verify(algorithm, public, signature, message)
        try:
            public_bytes = _decode_base64(public, 83)
            signature_bytes = _decode_base64(signature, 200)
        except CryptoError:
            return False
        if len(public_bytes) != 83 or len(signature_bytes) != 200:
            return False
        return self.bridge.verify(public_bytes, RESERVE_DOMAIN + message, signature_bytes)
