"""Tamper checks for new detached range and absence observations."""

from copy import deepcopy
import unittest

from qualification.observation_frontier.challenge import exact, root_for_exact
from qualification.observation_frontier.index import Index
from qualification.observation_frontier.review import verify


class ObservationFrontierTests(unittest.TestCase):
    def setUp(self):
        self.rows = {"a/0": 0, "a/1": 1, "a/2": 2, "b/3": 3, "c/4": 4}
        self.index = Index(self.rows, "fixture")

    def test_batches_cover_the_exact_reference(self):
        for requests in (["a/"], ["0/"], ["a/0", "a/"], ["z/"], ["b/2", "b/4"], ["c/4"], ["d"]):
            for mode in ("paths", "shared"):
                self.assertEqual(verify(self.index.pin, requests, self.index.disclose(requests, mode)),
                                 exact(self.rows, requests))
        self.assertEqual(self.index.pin["root"], root_for_exact(self.rows))

    def test_a_narrow_authentic_interval_cannot_stand_for_a_wider_request(self):
        packet = self.index.disclose(["a/0"])
        packet["prefixes"] = ["a/"]
        with self.assertRaisesRegex(ValueError, "boundary"):
            verify(self.index.pin, ["a/"], packet)

    def test_mutated_data_or_external_pin_cannot_be_verified(self):
        packet = self.index.disclose(["a/"])
        for action in (lambda p: p["leaves"].pop(1), lambda p: p["leaves"][1].__setitem__(3, 5),
                       lambda p: p["proof"].append(None), lambda p: p["pin"].update(scope="wrong")):
            copy = deepcopy(packet)
            action(copy)
            with self.assertRaises(ValueError):
                verify(self.index.pin, ["a/"], copy)

    def test_empty_absence_between_two_valid_neighbors(self):
        request = ["bb/", "ac/"]
        self.assertEqual(verify(self.index.pin, request, self.index.disclose(request)),
                         {"bb/": [], "ac/": []})

    def test_adjacent_unrequested_values_are_withheld(self):
        request = ["a/1"]
        for mode in ("paths", "shared"):
            packet = self.index.disclose(request, mode)
            self.assertEqual([row[2] for row in packet["leaves"]], [False, True, False])
            self.assertEqual(verify(self.index.pin, request, packet), {"a/1": [["a/1", 1]]})
            packet["leaves"][0][2:] = [True, 0]
            with self.assertRaisesRegex(ValueError, "disclosure"):
                verify(self.index.pin, request, packet)


if __name__ == "__main__":
    unittest.main()
