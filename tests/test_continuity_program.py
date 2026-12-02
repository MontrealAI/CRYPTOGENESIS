from copy import deepcopy
from unittest import TestCase

from cryptogenesis.continuity_program import compile_program, conventional_program, descriptor, execute_program
from cryptogenesis.continuity_program import validate_program
from cryptogenesis.continuity_research import Task
from qualification.continuity_synthesis import shortlist
from tests.test_continuity_research import question


class ContinuityProgramTests(TestCase):
    def setUp(self):
        self.task = Task.read(question())
        self.artifact, self.states = compile_program(self.task, descriptor("adaptive", 2))

    def test_compiler_builds_portable_candidate_without_observations(self):
        self.assertGreater(self.states, 0)
        evidence = validate_program(self.task, self.artifact)
        specialist, _ = conventional_program(self.task)
        benchmark = validate_program(self.task, specialist)
        self.assertEqual(evidence, benchmark)
        self.assertEqual(evidence["assignments"], 8)
        result = execute_program(self.task, self.artifact, {"checkpoint-anchor": False}.__getitem__)
        self.assertEqual(result, {"verdict": "refuted", "observations": {"checkpoint-anchor": False},
                                  "units": 1, "authority": "advisory"})

    def test_unjustified_positive_judgment_never_calls_evidence_provider(self):
        graph = {**self.artifact, "root": 0, "nodes": [{"verdict": "supported"}]}
        with self.assertRaisesRegex(ValueError, "does not support"):
            execute_program(self.task, graph, lambda _name: self.fail("unchecked code called the provider"))

    def test_scope_budget_and_operations_are_enforced(self):
        changed = question()
        changed["budget"] = 0
        altered_task = Task.read(changed)
        with self.assertRaisesRegex(ValueError, "scope"):
            validate_program(altered_task, self.artifact)
        with self.assertRaisesRegex(ValueError, "exceeded"):
            validate_program(altered_task, {**self.artifact, "task_sha256": altered_task.sha256})
        malformed = deepcopy(self.artifact)
        malformed["nodes"][malformed["root"]]["true"] = malformed["root"]
        with self.assertRaisesRegex(ValueError, "operation"):
            validate_program(self.task, malformed)
        malformed = deepcopy(self.artifact)
        malformed["nodes"][malformed["root"]]["check"] = "unreviewed-check"
        with self.assertRaisesRegex(ValueError, "operation"):
            validate_program(self.task, malformed)

    def test_search_shortlist_is_the_smallest_subset_preserving_each_development_best(self):
        def candidate(coverage, units):
            return {"validation": {"resolved": coverage, "evidence_units": units}}

        research = [
            {"alternatives": {"unchanged-1": candidate(6, 8), "direct-2": candidate(6, 8), "adaptive-3": candidate(1, 4)}},
            {"alternatives": {"unchanged-1": candidate(3, 8), "direct-2": candidate(5, 7), "adaptive-3": candidate(5, 8)}},
        ]
        self.assertEqual(shortlist(research), ("direct-2",))
