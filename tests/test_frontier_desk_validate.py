"""Check published operations desk evidence without running a browser or a new timed study."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis.research_storage import sha256
from qualification.frontier_resilience.desk import build, trial, validate


class DeskValidationTests(TestCase):
    def test_complete_replay_and_render_binding(self):
        result = validate.validate()
        self.assertEqual((result['status'], result['matched_cases'], result['observations']), ('PASS', 24, 672))
        self.assertEqual(result['freeze'], validate.FREEZE)
        self.assertEqual(result['html_sha256'], sha256(build.render()))
        for name, key in [('decisions.json', 'decisions_sha256'), ('timings.json', 'timing_sha256')]:
            self.assertEqual(result[key], sha256((build.EVIDENCE / name).read_bytes()))

    def test_invalid_timing_records_and_pooled_medians(self):
        names = ('dense', 'packed', 'sparse', 'browser_js')
        rows = [{n: [[2 * i + j + 1, 30 - i] for j in range(7)] for n in names} for i in range(24)]
        self.assertEqual(validate.medians(rows), {name: [27, 18] for name in names})
        for change in (lambda r: r.pop(), lambda r: r[0].pop('packed'),
                       lambda r: r[1]['sparse'].pop(), lambda r: r[2]['dense'][0].pop(),
                       lambda r: r[3]['browser_js'][0].__setitem__(0, True),
                       lambda r: r[4]['sparse'][1].__setitem__(1, 0)):
            altered = deepcopy(rows)
            change(altered)
            with self.assertRaises(ValueError):
                validate.medians(altered)

    def test_reject_source_and_effect_changes(self):
        with patch.object(validate, 'CONVERTER', '0' * 64), self.assertRaises(ValueError):
            validate.inputs()
        with patch.object(validate, 'SUMMARY', '0' * 64), self.assertRaises(ValueError):
            validate.records()
        _, rows = validate.records()
        rows[0]['metrics']['additional_points'] += 1
        with self.assertRaises(ValueError):
            validate.check(rows[0], next(trial.cases(validate.FREEZE)), validate.inputs())
