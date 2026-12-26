"""Check the frozen TEST split, commitments, failed gate and local application."""

from base64 import b64encode
from collections import defaultdict
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path
from shutil import copyfile, which
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from qualification.frontier_trace import app, summary, trial


class TraceChronologyTests(TestCase):
    def test_all_sealed_requests_use_previous_offers_and_seven_complete_days(self):
        sources = trial.inputs()
        offers, labels, meters = sources
        batches = defaultdict(list)
        training = ['id,cores,limit,seconds,watts,status,allocated']
        for row in offers:
            submitted = int(row['submitted'])
            features = ','.join(row[k] for k in ('id', 'cores', 'limit'))
            if submitted < 27 * 86400:
                wait, *observed = labels[row['id']]
                self.assertLessEqual(submitted + wait + observed[0], 28 * 86400)
                training.append(features + ',' + ','.join(map(str, observed)))
            else:
                batches[submitted // 86400].append(features)
        self.assertEqual((len(training) - 1, sum(map(len, batches.values()))), (509, 2665))
        for packet in trial.sealed(trial.ARCHIVE):
            d = packet['d']
            with self.subTest(day=d):
                site, day, q = trial.request(sources, d)
                origin = date(2016, 1, 12) if d < 112 else date(2016, 6, 10)
                self.assertEqual((site, day), ('belgium', d) if d < 112 else ('homeh', d - 105))
                self.assertEqual(q['date'], (origin + timedelta(days=day)).isoformat())
                self.assertEqual(q['history'].splitlines(), training)
                self.assertEqual(q['jobs'].splitlines(), ['id,cores,limit', *batches[d - 1]])
                past = meters[site][144 * (day - 7):144 * day]
                self.assertEqual(q['meter'].splitlines(), ['date,time,watts', *past])
                self.assertEqual(trial.digest(trial.encode(q)), packet['request_sha256'])

    def test_replacing_all_held_out_labels_and_target_meter_cannot_change_request(self):
        sources = trial.inputs()
        offers, labels, meters = sources
        masked = labels | {r['id']: [1, 2, 3, 5, 4] for r in offers if int(r['submitted']) >= 27 * 86400}
        for d in (28, 111, 112, 153):
            with self.subTest(day=d):
                site, day, original = trial.request(sources, d)
                # Replace the target day's timestamps too. Its date must come from the past.
                changed = meters[site].copy()
                changed[day * 144:(day + 1) * 144] = ['2001-01-01,00:00,999999'] * 144
                inputs = offers, masked, {site: changed}
                self.assertEqual(trial.request(inputs, d), (site, day, original))
                # A previous reading must still matter.
                changed[day * 144 - 1] = changed[day * 144 - 1].rsplit(',', 1)[0] + ',999998'
                self.assertNotEqual(trial.request(inputs, d)[2]['meter'], original['meter'])

    def test_exact_training_cutoff_and_invalid_decision_days(self):
        sources = trial.inputs()
        for d in (27, 154):
            with self.assertRaises(ValueError):
                trial.request(sources, d)
        offers, labels, _ = sources
        row = offers[0]
        label = labels[row['id']]
        label[0] = 28 * 86400 - int(row['submitted']) - label[1]
        self.assertEqual(len(trial.request(sources, 28)[2]['history'].splitlines()), 510)
        label[0] += 1
        # Losing one of the 509 pinned training rows fails closed.
        with self.assertRaises(ValueError):
            trial.request(sources, 28)


class TraceEvidenceTests(TestCase):
    def test_seal_rejects_changed_schedule_and_changed_source_pin(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        seal = trial.read(trial.ARCHIVE / 'seal.json')
        for name in ['seal.json', *seal['weeks']]:
            copyfile(trial.ARCHIVE / name, folder / name)
        receipt = trial.read(trial.ARCHIVE / 'verification.json')
        self.assertEqual(trial.digest((folder / 'seal.json').read_bytes()), receipt['seal_sha256'])
        self.assertEqual(len(trial.sealed(folder)), 126)
        path = folder / trial.week(28)
        week = trial.read(path)
        week[0]['results'][0]['stop'] += 1
        path.write_bytes(trial.encode(week) + b'\n')
        with self.assertRaisesRegex(ValueError, 'changed plan'):
            trial.sealed(folder)
        copyfile(trial.ARCHIVE / path.name, path)
        seal['files']['qualification/frontier_trace/policy.js'] = '0' * 64
        (folder / 'seal.json').write_bytes(trial.encode(seal) + b'\n')
        with self.assertRaises(ValueError):
            trial.sealed(folder)

    def test_archived_failure_survives_reaggregation(self):
        result = summary.summarize(trial.read(trial.ARCHIVE / 'rows.json'))
        self.assertEqual(result, trial.read(trial.ARCHIVE / 'summary.json'))
        self.assertFalse(result['gate'])
        for site, positive, excess, clean in [('belgium', False, 5328, -2), ('homeh', True, 1709, 0)]:
            cohort = result['cohorts'][site]
            change = cohort['comparisons']['locked']
            self.assertFalse(cohort['gate'])
            self.assertEqual(cohort['checks'], dict(positive_net=positive,
                                                   no_more_active_excess=False, weekly_sign_tail=False))
            self.assertEqual((change['excess_s'], change['clean']), (excess, clean))
            self.assertEqual(change['after_compute'] > 0, positive)


class TraceApplicationTests(TestCase):
    def test_html_is_reproducible_and_matches_the_offline_browser_run(self):
        page = app.render()
        self.assertEqual(page, app.render())
        receipt = json.loads((trial.ARCHIVE / 'browser.json').read_bytes())
        self.assertEqual(trial.digest(page), receipt['html_sha256'])
        self.assertEqual(trial.digest((trial.HERE / 'browser.cjs').read_bytes()), receipt['script_sha256'])
        self.assertEqual((receipt['offline'], receipt['external_requests'], receipt['errors']), (True, 0, 0))
        before, script = page.split(b'<script>')
        script, _ = script.split(b'</script>')
        self.assertIn(b"script-src 'sha256-" + b64encode(sha256(script).digest()) + b"'", before)
        self.assertIn(b"connect-src 'none'", before)
        self.assertIn(b'const TraceExample=' + trial.encode(app.example()) + b';', script)

    def test_export_rejects_noncanonical_or_unbound_input_before_replay(self):
        path = Path(self.enterContext(TemporaryDirectory())) / 'decision.json'
        obj = dict(request=app.example(), plan=dict(method='locked'), schema=app.SCHEMA)
        checksum = trial.digest(trial.encode(obj))
        raw = trial.encode(dict(obj, sha256=checksum))
        for data in (raw, raw + b'\r\n', b'{"request":{},' + raw[1:] + b'\n'):
            path.write_bytes(data)
            with self.assertRaisesRegex(ValueError, 'keep the original JSON export'):
                app.replay(path)
        obj['request']['proposed'] += 1
        path.write_bytes(trial.encode(dict(obj, sha256=checksum)) + b'\n')
        with self.assertRaises(ValueError):
            app.replay(path)

    @skipUnless(which('node'), 'local Node runtime required for policy replay')
    def test_export_replays_a_valid_plan_and_rejects_rechecksummed_wrong_schedule(self):
        path = Path(self.enterContext(TemporaryDirectory())) / 'decision.json'
        q = app.example()
        q['jobs'] = '\n'.join(q['jobs'].splitlines()[:2]) + '\n'
        with trial.worker('replay') as ask:
            doc = dict(request=q, plan=ask(q), schema=app.SCHEMA)
        checksum = trial.digest(trial.encode(doc))
        trial.write(path, dict(doc, sha256=checksum))
        self.assertEqual(app.replay(path)['selected'], 1)
        doc['plan']['jobs'][0]['start'] += 1
        changed = dict(doc, sha256=trial.digest(trial.encode(doc)))
        path.write_bytes(trial.encode(changed) + b'\n')
        with self.assertRaisesRegex(ValueError, 'policy replay disagrees'):
            app.replay(path)
