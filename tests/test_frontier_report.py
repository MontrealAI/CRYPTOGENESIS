"""Check the offline report against field decisions rather than static copy."""

from copy import deepcopy
from html.parser import HTMLParser
from unittest import TestCase

from qualification.frontier_resilience import field, field_report


class Inspect(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.nodes = []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.nodes.append((tag, dict(attrs)))


class FieldReportTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = field.plan(*field.example())

    def test_bilingual_standalone_and_printable(self):
        html = field_report.render(self.record)
        self.assertEqual(html, field_report.render(field.plan(*field.example())))
        nodes = Inspect(html).nodes
        self.assertEqual([a['lang'] for t, a in nodes if t == 'article'], ['en', 'fr'])
        self.assertEqual([a['href'] for _, a in nodes if 'href' in a], ['#en', '#fr'])
        self.assertFalse(any('src' in a or t in ('script', 'object', 'iframe', 'link', 'form') for t, a in nodes))
        self.assertEqual(sum(t == 'svg' for t, _ in nodes), 2)
        self.assertIn('@media print', html)
        self.assertIn("default-src 'none'", html)
        for token in ['12:55–13:55', '12:00–13:00', '+34 pts', 'backup', 'Écartée', 'Declined', '105 min',
                      '08:30', '16:30', '10.24432/C58K54', '3100 W', '16 W', 'Points lost', 'Points perdus']:
            self.assertIn(token, html)
        for key in ('csv_sha256', 'request_sha256', 'index_sha256'):
            self.assertEqual(html.count(self.record[key]), 2)

    def test_labels_cannot_add_markup_or_change_chart_coordinates(self):
        altered = deepcopy(self.record)
        payload = '"><script>alert(1)</script><img src=x onerror="x">'
        altered['date'] = altered['request_sha256'] = payload
        altered['recommended']['jobs'][0]['id'] = payload
        altered['recommended']['declined'].append(payload)
        html = field_report.render(altered)
        self.assertIn('&lt;script&gt;', html)
        self.assertFalse(any(t in ('script', 'img') or 'onerror' in a for t, a in Inspect(html).nodes))
        altered['scores_by_start_from_ready'][0] = payload
        with self.assertRaises(ValueError):
            field_report.render(altered)

    def test_single_start_zero_score_and_local_source(self):
        raw, request = field.example()
        request.update(minutes=1440, proposed_start=0, window={'ready': 0, 'deadline': 1440})
        request['queue']['import_limit_watts'] = 1
        raw = raw.replace(b'00:00,316', b'00:00,')
        result = field.plan(raw, request)
        html = field_report.render(result)
        self.assertIn('00:00–24:00', html)
        self.assertIn('No job fits', html)
        self.assertIn('Aucune tâche admissible', html)
        self.assertNotIn('10.24432/C58K54', html)
        self.assertIn('1 min', html)

    def test_refuse_inconsistent_decision(self):
        for key in ('points_recovered', 'valid_start_count', 'minutes'):
            with self.assertRaises(ValueError):
                field_report.render(self.record | {key: self.record[key] + 1})
