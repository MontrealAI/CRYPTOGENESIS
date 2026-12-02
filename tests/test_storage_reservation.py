from copy import deepcopy
import unittest

from cryptogenesis import application_storage as storage, evolution_registry as registry, state_pages
from cryptogenesis.codec import digest
from cryptogenesis.ledger import LedgerError


class StorageReservationTests(unittest.TestCase):
    def setUp(self):
        self.initial = {"profile": storage.PROFILE, "pages": 5,
                        "reserved_bytes": state_pages.RECORD_RESERVES["contracts"] * 4}
        self.next = {**self.initial, "pages": 6, "reserved_bytes": self.initial["reserved_bytes"] + 2048}
        pin = digest("review", 1)
        self.descriptor = registry.descriptor(storage.GOVERNED, "1" * 40, pin,
                                              storage.specification(self.next), pin, reservation=self.next)

    def test_signed_descriptor_authenticates_reservation_and_rejects_other_domain(self):
        self.assertEqual(registry.validate_descriptor(self.descriptor), self.descriptor)
        old = {"implementation": storage.GENESIS}
        registry._edge(storage.COMPONENT, old, self.descriptor)
        for component in ("verification", "evm", "storage"):
            with self.assertRaises(LedgerError):
                registry._edge(component, old, self.descriptor)
        changed = deepcopy(self.descriptor)
        changed["reservation"]["pages"] += 1
        with self.assertRaises(LedgerError):
            registry.validate_descriptor(changed)
        with self.assertRaises(LedgerError):
            storage.specification({**self.next, "pages": storage.MAX_PAGES + 1})

    def test_monotonicity_in_both_units_and_existing_generations(self):
        storage.validate_growth(self.initial, self.next)
        for proposed in (self.initial, {**self.next, "pages": 2}, {**self.next, "reserved_bytes": 1}):
            with self.assertRaises(LedgerError):
                storage.validate_growth(self.initial, proposed)
        with self.assertRaises(LedgerError):
            registry._edge(storage.COMPONENT, self.descriptor, self.descriptor)
