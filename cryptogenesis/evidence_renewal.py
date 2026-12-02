"""Re-anchor the exact bytes of a verified historical native prefix with a separately pinned witness generation."""
from argparse import ArgumentParser
from importlib.metadata import PackageNotFoundError, version
from hashlib import sha512, sha3_512, blake2b
from pathlib import Path
import re

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import ed25519, ed448
from cryptography.hazmat.primitives import serialization

from . import wallet
from .codec import canonical, digest
from .ledger import LedgerError, _object, _identifier, _integer

SUITES = {"archive-v1": (ed25519.Ed25519PrivateKey, ed25519.Ed25519PublicKey, sha512, sha3_512, 32, 64),
          "archive-v2": (ed448.Ed448PrivateKey, ed448.Ed448PublicKey, sha3_512, blake2b, 57, 114)}
DOMAIN = b"SOV/evidence-renewal/v1\0"


def policy_pin(policy):
    return digest("sov-out-of-band-renewal-policy-v1",policy)


def key_bytes(raw, size):
    if type(raw) is not str or len(raw) != 2*size or not re.fullmatch("[0-9a-f]+",raw):
        raise LedgerError("invalid evidence witness encoding")
    return bytes.fromhex(raw)


def validate_policy(policy, trusted):
    # Historical witness keys use a separate provider from native signing and TLS.
    for requirement in Path(__file__).with_name("witness-requirements.txt").read_text(encoding="ascii").splitlines():
        name, expected = requirement.split("==")
        try:
            matches = version(name) == expected
        except PackageNotFoundError:
            matches = False
        if not matches:
            raise LedgerError("install the exact historical witness dependency profile")
    _object(policy,{"suite","roster","threshold"},"historical evidence witness policy")
    if policy_pin(policy)!=trusted or policy["suite"] not in SUITES:
        raise LedgerError("untrusted historical witness policy or suite")
    roster=policy["roster"]
    if type(roster) is not dict or not 3 <= len(roster) <= 16 or len(set(roster.values())) != len(roster):
        raise LedgerError("historical witnesses require separate enrolled keys")
    for name,key in roster.items():
        _identifier(name)
        key_bytes(key,SUITES[policy["suite"]][4])
    _integer(policy["threshold"],2*len(roster)//3+1,len(roster),"witness quorum")


def prepare(directory,pins,policy,trusted,previous=None):
    from qualification.unified_network import verify_certified,StandardCrypto
    from qualification.unified_rules import StandardNativeLedger
    from qualification.native_history import seal_reader
    from .delayed_settlement import pins as native_pins
    validate_policy(policy,trusted)
    _object(pins,{"height","chain_id","tip","root"},"trusted native prefix")
    _integer(pins["height"],label="native archive height")
    if previous is None and policy["suite"]!="archive-v1":
        raise LedgerError("successor witness generation requires its authenticated predecessor")
    if previous is not None and policy["suite"]!="archive-v2":
        raise LedgerError("unsupported historical evidence renewal edge")
    chain=StandardNativeLedger(wallet.read_json(directory/"genesis.json"),StandardCrypto())
    if chain.chain_id!=pins["chain_id"]:
        raise LedgerError("historical genesis differs")
    _,_,hash_a,hash_b,_,_=SUITES[policy["suite"]]
    first,second=hash_a(),hash_b()
    def append(number,value):
        data=canonical(value)
        for h in (first,second):
            h.update(number.to_bytes(8,"big")+len(data).to_bytes(8,"big")+data)
    append(0,chain.genesis)
    read=seal_reader(directory/"seals")
    for n in range(1,pins["height"]+1):
        seal=read(n)
        chain=verify_certified(chain,seal)
        append(n,seal)
    if native_pins(chain)!=pins:
        raise LedgerError("historical verification under the original rules failed")
    return {"schema":"sov.historical-evidence-renewal.v1","suite":policy["suite"],"witness_policy":trusted,
            "canonical_prefix":pins,"ordered_native_bytes":[first.hexdigest(),second.hexdigest()],
            "previous":digest("sov-previous-renewal-certificate-v1",previous) if previous is not None else None}


def witness_sign(statement, policy, trusted, name, private_key):
    validate_policy(policy,trusted)
    suite=SUITES[policy["suite"]]
    if not isinstance(private_key,suite[0]) or statement["witness_policy"]!=trusted or statement["suite"]!=policy["suite"]:
        raise LedgerError("unapproved historical renewal suite")
    public=private_key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
    if policy["roster"].get(name)!=public:
        raise LedgerError("witness does not hold the enrolled key")
    return private_key.sign(DOMAIN+canonical(statement)).hex()


def verify(directory,pins,certificates,policies,independent_pins):
    if not certificates or len(certificates)!=len(policies) or len(certificates)!=len(independent_pins):
        raise LedgerError("supply the enrolled source and successor evidence generations")
    prior=None
    for certificate,policy,trusted in zip(certificates,policies,independent_pins):
        validate_policy(policy,trusted)
        _object(certificate,{"statement","signatures"},"renewal certificate")
        if prior is not None and prior["statement"]["witness_policy"] == trusted:
            raise LedgerError("successive witness generations require newly enrolled credentials")
        expected=prepare(directory,pins,policy,trusted,prior)
        signatures=certificate["signatures"]
        if (certificate["statement"]!=expected or type(signatures) is not dict or len(signatures)<policy["threshold"]
                or set(signatures)-set(policy["roster"])):
            raise LedgerError("historical prefix, prior certificate or independent witness quorum differs")
        _,public_class,_,_,key_size,sig_size=SUITES[policy["suite"]]
        for name,signature in signatures.items():
            pub=public_class.from_public_bytes(key_bytes(policy["roster"][name],key_size))
            try:
                pub.verify(key_bytes(signature,sig_size),DOMAIN+canonical(expected))
            except InvalidSignature as error:
                raise LedgerError("historical renewal signature failed") from error
        prior=certificate
    return {"prefix":pins,"verified_suites":[p["suite"] for p in policies],"monetary_authority":False}


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("history",type=Path)
    parser.add_argument("--pins",type=Path,required=True)
    parser.add_argument("--certificates",type=Path,required=True)
    parser.add_argument("--policies",type=Path,required=True)
    parser.add_argument("--witness-pins",type=Path,required=True)
    args=parser.parse_args()
    print(canonical(verify(args.history,wallet.read_json(args.pins),wallet.read_json(args.certificates),
                 wallet.read_json(args.policies),wallet.read_json(args.witness_pins))).decode())


if __name__=="__main__":
    main()
