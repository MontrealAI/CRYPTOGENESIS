"""Authenticate the historical state writer and its independently reviewed executing source."""

from hashlib import sha256

from cryptogenesis.codec import canonical


HISTORICAL_PRODUCER = "9be4f644d76776a280388b81f98db1d242588146"
HISTORICAL_FILES = "68578daa88efff53879e44e7891ad7a0e54c98be8acf484f0b48fb2b98187afd"
READER_PROFILES = {
    HISTORICAL_FILES,
    "054b6ed22a52b3ba2cdd9ed6081702e9b322fa3cad183d4057c3ea17de92d771",  # 40762b2, terminal Jobs
}


def verify_source(source, recorded, names, installed_root):
    installed = {name: sha256((installed_root / name).read_bytes()).hexdigest() for name in names}
    if source == HISTORICAL_PRODUCER:
        if sha256(canonical(recorded)).hexdigest() != HISTORICAL_FILES:
            raise ValueError("historical state producer source differs from the enrolled Git tree")
        if sha256(canonical(installed)).hexdigest() not in READER_PROFILES:
            raise ValueError("installed state reader source differs from the enrolled replay profiles")
    elif recorded != installed:
        raise ValueError("installed writer source differs")
