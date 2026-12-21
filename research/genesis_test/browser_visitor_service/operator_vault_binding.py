"""Local sponsor role binding; accepts only a locally unlocked document."""
from hashlib import sha256
from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical


def bind_sponsor(unlocked_document, backend, expected_policy_sha256):
    # Never pass the unlocked document or keyset to the gateway/coordinator.
    keyset=wallet.validate_wallet(unlocked_document["wallets"]["sponsor"],backend)
    policy=ledger.make_policy(keyset.values())
    if sha256(canonical(policy)).hexdigest()!=expected_policy_sha256:
        raise ValueError("local sponsor wallet does not match the reviewed public policy")
    def sign(message):
        return wallet.sign_message(backend,keyset,message)
    return sign

