"""Canonical public bytes, constrained identifiers and range decoding used by custody."""
import hashlib
import json
import re
import os
from tempfile import NamedTemporaryFile
from pathlib import Path


HERE = Path(__file__).resolve().parent
CONTRACT_SHA = 'ce59336d741e622d31d24bc908eff93bc72e9313ec37e7199e06b1a14498481c'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    with Path(path).open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def decode_json(raw):
    def unique(pairs):
        result = dict(pairs)
        require(len(pairs) == len(result), 'duplicate JSON key')
        return result
    return json.loads(raw, object_pairs_hook=unique)


def data(path):
    return decode_json(Path(path).read_bytes())


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, prefix='.pending-', delete=False) as handle:
        hold=Path(handle.name)
        try:
            handle.write(canonical(value));handle.flush();os.fsync(handle.fileno())
        except BaseException:
            hold.unlink(missing_ok=True);raise
    try:os.replace(hold,path)
    finally:hold.unlink(missing_ok=True)


def token(value):
    return isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,99}', value) is not None


def number(value, minimum=0):
    return type(value) is int and minimum <= value <= 2**53 - 1


def sha_string(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def contract():
    path = HERE / 'contract.json'
    require(file_hash(path) == CONTRACT_SHA, 'prospectively registered contract differs')
    return data(path)
