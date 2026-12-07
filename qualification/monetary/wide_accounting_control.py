"""Reconcile a two-level prefunded TEST allocation under the uint256 candidate."""

from argparse import ArgumentParser
import json

from cryptogenesis.codec import MAX_INT, digest

from .amounts import Amount, UINT256_MAX, exact_mul_div


def allocation():
    decimals = 18
    asset = digest("sovereign.wide-accounting-control.v1", "synthetic service claim")
    funding = Amount(asset, decimals, 128 * 10**18 * 10**decimals)
    reserved = Amount(asset, decimals, exact_mul_div(funding.atoms, 1, 8000))
    parent_residual = funding.subtract(reserved)
    # The fee is one atom of the claim's own denomination.
    fee = Amount(asset, decimals, 1)
    child_budget = reserved.subtract(fee)
    # Allocate the residual explicitly after a whole-atom division of the child reserve.
    worker, dust = divmod(child_budget.atoms, 3)
    worker = Amount(asset, decimals, worker)
    supplier = worker.add(worker)
    remainder = Amount(asset, decimals, dust)
    if parent_residual.add(fee).add(worker).add(supplier).add(remainder) != funding:
        raise ValueError("allocation failed to conserve the prefunded reserve")

    # Each segment has a bounded amount. Gross turnover is a statistic across segments.
    segments = [Amount(asset, decimals, UINT256_MAX), Amount(asset, decimals, UINT256_MAX)]
    observed = sum(Amount.decode(item.encode()).atoms for item in segments)
    return {
        "schema": "sovereign.qualification.wide-accounting-control.v1",
        "scope": "unsigned typed arithmetic over one synthetic service claim",
        "asset_id": asset,
        "decimals": decimals,
        "root_funding_atoms": str(funding.atoms),
        "root_residual_atoms": str(parent_residual.atoms),
        "child_reserved_atoms": str(reserved.atoms),
        "child_worker_atoms": str(worker.atoms),
        "child_supplier_atoms": str(supplier.atoms),
        "child_fee_atoms": str(fee.atoms),
        "child_rounding_reserve_atoms": str(remainder.atoms),
        "gross_segments": [str(item.atoms) for item in segments],
        "gross_atoms": str(observed),
        "gross_bit_length": observed.bit_length(),
        "native_scalar_limit": str(MAX_INT),
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(allocation(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
