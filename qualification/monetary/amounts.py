"""Qualification of versioned, exact amounts carried in bounded v1 JSON."""

from dataclasses import dataclass
import re

from cryptogenesis import codec


SCHEMA = "sovereign.qualification.amount.uint256.v1"
UINT256_MAX = (1 << 256) - 1
MAX_WIRE_BYTES = 384
COMMITMENT = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")
UNSIGNED_DECIMAL = re.compile(r"0|[1-9][0-9]{0,77}")
FIELDS = {"schema", "asset_id", "decimals", "atoms"}


def _uint256(value: int) -> int:
    if type(value) is not int or not 0 <= value <= UINT256_MAX:
        raise ValueError("expected an unsigned 256-bit quantity")
    return value


def _precision(value: int) -> int:
    if type(value) is not int or not 0 <= value <= 18:
        raise ValueError("expected a precision from 0 to 18")
    return value


def exact_mul_div(value: int, numerator: int, denominator: int) -> int:
    """Calculate an explicit rational rate with a product of at most 512 bits."""
    denominator = _uint256(denominator)
    if denominator == 0:
        raise ValueError("rate denominator must be positive")
    result, remainder = divmod(_uint256(value) * _uint256(numerator), denominator)
    if remainder:
        raise ValueError("rate would lose atomic precision")
    return _uint256(result)


@dataclass(frozen=True)
class Amount:
    asset_id: str
    decimals: int
    atoms: int

    def __post_init__(self):
        if type(self.asset_id) is not str or not COMMITMENT.fullmatch(self.asset_id):
            raise ValueError("asset ID must be a canonical dual commitment")
        _precision(self.decimals)
        _uint256(self.atoms)

    def encode(self) -> bytes:
        return codec.canonical({
            "schema": SCHEMA, "asset_id": self.asset_id,
            "decimals": self.decimals, "atoms": str(self.atoms),
        })

    @classmethod
    def decode(cls, data: bytes) -> "Amount":
        if type(data) is not bytes or len(data) > MAX_WIRE_BYTES:
            raise ValueError("amount wire bytes exceed the qualification profile")
        record = codec.loads(data)
        if type(record) is not dict or set(record) != FIELDS or record["schema"] != SCHEMA:
            raise ValueError("unknown amount record")
        atoms = record["atoms"]
        if type(atoms) is not str or not UNSIGNED_DECIMAL.fullmatch(atoms):
            raise ValueError("atoms must be a bounded canonical decimal string")
        amount = cls(record["asset_id"], record["decimals"], int(atoms))
        if amount.encode() != data:
            raise ValueError("amount record is not canonically encoded")
        return amount

    def _same_unit(self, other: "Amount"):
        if not isinstance(other, Amount) or (self.asset_id, self.decimals) != (other.asset_id, other.decimals):
            raise ValueError("asset or denomination differs")

    def add(self, other: "Amount") -> "Amount":
        self._same_unit(other)
        return Amount(self.asset_id, self.decimals, self.atoms + other.atoms)

    def subtract(self, other: "Amount") -> "Amount":
        self._same_unit(other)
        return Amount(self.asset_id, self.decimals, self.atoms - other.atoms)

    def rescale(self, decimals: int) -> "Amount":
        shift = _precision(decimals) - self.decimals
        if shift >= 0:
            atoms = self.atoms * 10**shift
        else:
            atoms = exact_mul_div(self.atoms, 1, 10**(-shift))
        return Amount(self.asset_id, decimals, atoms)

    def native_atoms(self) -> int:
        if self.atoms > codec.MAX_INT:
            raise ValueError("amount exceeds the existing native v1 magnitude limit")
        return self.atoms
