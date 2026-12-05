"""Validate Ethereum-style values within unsigned native wallet handoffs."""

import re


_ADDRESS = re.compile(r"0x[0-9a-fA-F]{40}")
_QUANTITY = re.compile(r"0x(?:0|[1-9a-fA-F][0-9a-fA-F]{0,63})")


def address(value):
    if type(value) is not str or not _ADDRESS.fullmatch(value):
        raise ValueError("Expected a 20-byte hex address")
    return value[2:].lower()


def quantity(value):
    if type(value) is not str or not _QUANTITY.fullmatch(value):
        raise ValueError("Expected an Ethereum hex quantity")
    return int(value, 16)
