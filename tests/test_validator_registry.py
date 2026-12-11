from copy import deepcopy
from hashlib import sha256
from random import Random
from unittest import TestCase

from cryptogenesis.codec import digest
from cryptogenesis.validator_registry import (
    ValidatorRegistry, committee_ordinals, member_commitment, update_commitment, verify_committee, verify_member,
)


def record(number, *, operator=None, domain=None):
    return {
        "role": f"validator-{number}",
        "signing_policy": digest("disposable-validator-policy", number),
        "operator": digest("disposable-validator-operator", number if operator is None else operator),
        "fault_domain": digest("disposable-validator-domain", number if domain is None else domain),
        "transport": digest("disposable-validator-transport", number),
        "enrollment": digest("disposable-validator-enrollment", number),
    }


def registry(records):
    result = ValidatorRegistry()
    for entry in records:
        result = result.add(entry)
    return result


def scope(epoch=1):
    return {
        "chain_id": digest("disposable-validator-chain", 0),
        "parent": digest("disposable-validator-parent", 0),
        "policy": digest("disposable-validator-enrollment-review", 0),
        "epoch": epoch,
        "seed": "ef" * 32,
    }


class RegistryTests(TestCase):
    def test_order_independent_roots_and_certified_rank(self):
        members = [record(number) for number in range(127)]
        shuffled = members.copy()
        Random(7).shuffle(shuffled)
        first, second = registry(members), registry(shuffled)
        self.assertEqual(first.summary, second.summary)
        members.sort(key=lambda item: sha256(item["role"].encode()).digest())
        for position, entry in enumerate(members):
            proof = first.prove(position)
            self.assertEqual(proof, second.prove(position))
            self.assertEqual(verify_member(first.summary, proof, position), entry)

    def test_growth_rotation_retirement_and_predecessor_fence(self):
        members = [record(number) for number in range(17)]
        first = registry(members)
        later = first.add(record(17))
        self.assertEqual(later.summary["count"], 18)
        with self.assertRaisesRegex(ValueError, "already active"):
            later.add(members[0])
        updated = {**members[0], "signing_policy": record(30)["signing_policy"]}
        rotated = later.replace(updated, member_commitment(members[0]))
        with self.assertRaisesRegex(ValueError, "predecessor"):
            rotated.retire(updated["role"], member_commitment(members[0]))
        closed = rotated.retire(updated["role"], member_commitment(updated))
        self.assertEqual(closed.summary, registry([*members[1:], record(17)]).summary)
        self.assertEqual(first.summary, registry(members).summary)

    def test_moved_rank_and_changed_population_or_record_are_refused(self):
        subject = registry(record(number) for number in range(16))
        original = subject.prove(4)
        changed_rank = deepcopy(original)
        changed_rank["ordinal"] = 5
        changed_count = deepcopy(original)
        changed_count["path"][0][1] += 1
        changed_member = deepcopy(original)
        changed_member["member"]["transport"] = record(500)["transport"]
        for summary, proof, ordinal in (
            (subject.summary, changed_rank, 5),
            (subject.summary, changed_count, 4),
            (subject.summary, changed_member, 4),
            ({**subject.summary, "count": 17}, original, 4),
            (subject.add(record(16)).summary, original, 4),
        ):
            with self.subTest(proof=proof["ordinal"]):
                with self.assertRaises(ValueError):
                    verify_member(summary, proof, ordinal)

    def test_replayable_draw_binds_exact_registered_scope(self):
        subject = registry(record(number) for number in range(64))
        context = scope()
        ordinals = committee_ordinals(subject.summary, 7, **context)
        self.assertEqual(len(set(ordinals)), 7)
        proofs = [subject.prove(rank) for rank in ordinals]
        members = verify_committee(subject.summary, proofs, size=7, minimum_domains=7, **context)
        self.assertEqual([item["member"] for item in proofs], list(members))
        for parameter, changed in (
            ("chain_id", digest("other-validator-chain", 0)),
            ("parent", digest("other-validator-parent", 0)),
            ("policy", digest("other-validator-policy", 0)),
            ("epoch", 2), ("seed", "ed" * 32),
        ):
            with self.subTest(parameter=parameter):
                with self.assertRaises(ValueError):
                    verify_committee(subject.summary, proofs, size=7, minimum_domains=7, **(context | {parameter: changed}))

    def test_operator_and_fault_domain_concentration_are_fenced(self):
        for field in ("operator", "domain"):
            with self.subTest(field=field):
                subject = registry(record(number, **{field: 0}) for number in range(7))
                context = scope()
                proofs = [subject.prove(rank) for rank in committee_ordinals(subject.summary, 7, **context)]
                with self.assertRaisesRegex(ValueError, "fault concentration"):
                    verify_committee(subject.summary, proofs, size=7, minimum_domains=1, **context)

    def test_bad_bounds_fail_without_deriving_a_committee(self):
        subject = registry(record(number) for number in range(9))
        with self.assertRaises(ValueError):
            committee_ordinals(subject.summary, 10, **scope())
        with self.assertRaises(ValueError):
            committee_ordinals(subject.summary, 4, **(scope() | {"epoch": True}))
        with self.assertRaises(ValueError):
            committee_ordinals(subject.summary, 4, **(scope() | {"seed": "unverified"}))

    def test_keyless_replay_matches_registry_edits_and_rejects_stale_paths(self):
        member = record(0)
        subject = ValidatorRegistry()
        for number in range(127):
            member = record(number)
            proof = subject.prove_role(member["role"])
            candidate = subject.add(member)
            self.assertEqual(update_commitment(subject.summary, proof, role=member["role"], previous=None,
                                               record=member), candidate.summary)
            with self.assertRaises(ValueError):
                update_commitment(candidate.summary, proof, role=member["role"], previous=None, record=member)
            subject = candidate

        for number in reversed(range(127)):
            member = record(number)
            changed = {**member, "signing_policy": record(500)["signing_policy"]}
            proof = subject.prove_role(member["role"])
            previous = member_commitment(member)
            rotated = subject.replace(changed, previous)
            self.assertEqual(update_commitment(subject.summary, proof, role=member["role"], previous=previous,
                                               record=changed), rotated.summary)
            closed = subject.retire(member["role"], previous)
            self.assertEqual(update_commitment(subject.summary, proof, role=member["role"], previous=previous,
                                               record=None), closed.summary)
            subject = closed

    def test_enrollment_requires_the_non_inclusion_path_for_the_proposed_role(self):
        subject = registry(record(number) for number in range(50))
        member = record(100)
        path = subject.prove_role(member["role"])
        different = next(subject.prove(i) for i in range(50) if i != path["ordinal"])
        with self.assertRaisesRegex(ValueError, "different search path"):
            update_commitment(subject.summary, different, role=member["role"], previous=None, record=member)
