import unittest
import dossier
from register_view import render


class Dossier(unittest.TestCase):
    def test_wrong_inputs(self):
        with self.assertRaises(ValueError):
            dossier.build(b'other',b'other')

    def test_routes(self):
        self.assertEqual(len(dossier.ROUTES),32)
        self.assertEqual(len(dossier.FR),29)
        self.assertEqual(len(dossier.TESTS),29)

    def test_html_escape(self):
        data=dict(review_pdf='a'*64,matrix=[],cases=[],applications={},
                  supplement_review={'Q1':{'text':'<script>invalid()</script>'}})
        self.assertNotIn('<script>invalid',render(data))
