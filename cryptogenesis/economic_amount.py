"""Exact application denominations and canonical bounded integer strings."""

from dataclasses import dataclass
import re


SCHEMA = "sovereign.economic-amount.uint256.v1"
MODULUS = 1 << 256
MAX_ATOMS = MODULUS - 1
_DECIMAL = re.compile(r"0|[1-9][0-9]{0,77}")
_ASSET = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")


def asset_id(value):
    if type(value) is not str or not _ASSET.fullmatch(value):
        raise ValueError("expected a canonical economic asset commitment")
    return value


def atoms(value):
    if type(value) is not str or not _DECIMAL.fullmatch(value):
        raise ValueError("expected canonical decimal atomic units")
    number = int(value)
    if number > MAX_ATOMS:
        raise ValueError("atomic quantity exceeds uint256")
    return number


def precision(value):
    if type(value) is not int or not 0 <= value <= 18:
        raise ValueError("economic precision must be from 0 through 18")
    return value


@dataclass(frozen=True)
class Amount:
    asset: str
    decimals: int
    atoms: int

    def __post_init__(self):
        asset_id(self.asset)
        precision(self.decimals)
        if type(self.atoms) is not int or not 0 <= self.atoms <= MAX_ATOMS:
            raise ValueError("atomic quantity exceeds uint256")

    @classmethod
    def read(cls, data):
        if (type(data) is not dict or set(data) != {"schema", "asset", "decimals", "atoms"}
                or data["schema"] != SCHEMA):
            raise ValueError("expected a typed uint256 economic quantity")
        return cls(data["asset"], data["decimals"], atoms(data["atoms"]))

    def record(self):
        return {"schema": SCHEMA, "asset": self.asset, "decimals": self.decimals, "atoms": str(self.atoms)}

    def in_asset(self, asset, decimals):
        if (self.asset, self.decimals) != (asset, decimals):
            raise ValueError("economic asset or denomination differs")
        return self.atoms
