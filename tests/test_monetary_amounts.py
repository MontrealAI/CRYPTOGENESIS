import unittest

from cryptogenesis import codec
from qualification.monetary.amounts import Amount, UINT256_MAX, exact_mul_div


ASSET = codec.digest("qualification.amount.asset", {"fixture": "unit-a"})
OTHER = codec.digest("qualification.amount.asset", {"fixture": "unit-b"})


class AmountTests(unittest.TestCase):
    def test_canonical_and_native_limits(self):
        for n in (0, 2**53 - 1, 2**53 + 1, codec.MAX_INT, 2**63, 2**64, 2**128, UINT256_MAX):
            with self.subTest(n=n):
                amount = Amount(ASSET, 18, n)
                self.assertEqual(Amount.decode(amount.encode()), amount)
                self.assertEqual(codec.loads(amount.encode())["atoms"], str(n))
                if n <= codec.MAX_INT:
                    self.assertEqual(amount.native_atoms(), n)
                else:
                    with self.assertRaisesRegex(ValueError, "native v1"):
                        amount.native_atoms()
        for bad in (-1, True, "5", UINT256_MAX + 1):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                Amount(ASSET, 18, bad)

    def test_wire_rejects_alternate_encodings(self):
        valid = Amount(ASSET, 9, 2).encode()
        for bad in ("00", "02", "+2", "-2", "2.0", "2e0", "２", "2" * 79, 2, str(UINT256_MAX + 1)):
            with self.subTest(bad=bad):
                changed = {**codec.loads(valid), "atoms": bad}
                # A Unicode numeral also fails the underlying v1 ASCII constraint.
                if bad == "２":
                    with self.assertRaises(codec.CodecError):
                        codec.canonical(changed)
                else:
                    with self.assertRaises(ValueError):
                        Amount.decode(codec.canonical(changed))
        for raw in (b" " + valid, valid.replace(b'"atoms":', b'"atoms":"2","atoms":'),
                    valid.replace(b"uint256.v1", b"uint256.v2"), b" " * 385):
            with self.subTest(raw=raw[:90]), self.assertRaises(ValueError):
                Amount.decode(raw)

    def test_same_unit_conservation_and_exact_rescaling(self):
        funded = Amount(ASSET, 9, 128 * 10**27)
        moved = Amount(ASSET, 9, 15 * 10**24)
        balance = funded.subtract(moved)
        self.assertEqual(balance.add(moved), funded)
        self.assertEqual(funded.rescale(18).rescale(9), funded)
        with self.assertRaises(ValueError):
            funded.add(Amount(OTHER, 9, 1))
        with self.assertRaises(ValueError):
            funded.subtract(Amount(ASSET, 18, 1))
        with self.assertRaises(ValueError):
            Amount(ASSET, 9, 1).rescale(2)
        with self.assertRaises(ValueError):
            Amount(ASSET, 0, UINT256_MAX).rescale(1)
        with self.assertRaises(ValueError):
            Amount(ASSET, 9, UINT256_MAX).add(Amount(ASSET, 9, 1))
        with self.assertRaises(ValueError):
            Amount(ASSET, 9, 0).subtract(Amount(ASSET, 9, 1))

    def test_checked_intermediates_and_explicit_precision(self):
        self.assertEqual(exact_mul_div(UINT256_MAX, UINT256_MAX, UINT256_MAX), UINT256_MAX)
        self.assertEqual(exact_mul_div(15 * 10**24, 3, 5), 9 * 10**24)
        for values in ((1, 1, 0), (1, 1, 2), (UINT256_MAX, 2, 1), (True, 1, 1)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                exact_mul_div(*values)
