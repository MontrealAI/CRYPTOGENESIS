from contextlib import chdir
import copy
from datetime import datetime
from email.message import Message
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
import zipfile
from urllib.error import HTTPError

from cryptogenesis import codec, wallet
from qualification import artifact_relay as relay, relay_admission as admission, runner_ceremony as runner


EVIDENCE = Path(__file__).resolve().parents[1] / "evidence" / "hosted-ceremony-47198901767" / "provider-observations.json"
OBSERVED = json.loads(EVIDENCE.read_bytes())
REPO = "MontrealAI/CRYPTOGENESIS"
SOURCE = OBSERVED["source"]
SESSION = f"{OBSERVED['run']}-1-4"
PHASES = runner.phase_roles(4)


class Provider:
    """Only the public incident observations are historical; the reset response is a test control."""

    def __init__(self, now, responses):
        self.now = now
        self.responses = iter(responses)
        self.calls = []

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds

    def open(self, request, timeout):
        assert request.full_url == f"https://api.github.com/repos/{REPO}/actions/runs/{OBSERVED['run']}/artifacts?per_page=1"
        assert request.get_header("Authorization") == "Bearer fixture"
        self.calls.append(self.now)
        status, inventory, resource = next(self.responses)
        headers = Message()
        for key, value in resource.items():
            headers["X-RateLimit-" + key.title()] = str(value)
        if status == 403:
            raise HTTPError(request.full_url, 403, "Forbidden", headers, io.BytesIO(b"rate limit exceeded"))
        stream = io.BytesIO(json.dumps({"total_count": inventory, "artifacts": []}).encode())
        stream.headers = headers
        return stream

    def wait(self, directory, timeout=runner.ADMISSION_TIMEOUT, count=4):
        return admission.wait_for_capacity(REPO, OBSERVED["run"], runner.phase_roles(count), "fixture", timeout,
                                           directory / "cooldown", opener=self, clock=self.clock,
                                           wall_clock=self.clock, sleep=self.sleep)


def rate(remaining, reset, limit=5000):
    return {"resource": "core", "limit": limit, "remaining": remaining, "reset": reset}


class RelayAdmissionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)

    def test_observed_readiness_allowances_all_hold_until_real_reset_and_fresh_authentication(self):
        self.assertEqual([r["headers"]["remaining"] for r in OBSERVED["ready"]], [110, 151, 148, 146, 119, 141, 132])
        for row in OBSERVED["ready"]:
            with self.subTest(role=row["role"]), tempfile.TemporaryDirectory() as directory:
                headers = row["headers"]
                self.assertEqual((headers["resource"], headers["limit"], headers["reset"]), ("core", 5000, 1796334147))
                now = int(datetime.fromisoformat(row["at"]).timestamp())
                provider = Provider(now, [(200, 7, headers), (200, 7, rate(4999, headers["reset"] + 3600))])
                grant = provider.wait(Path(directory))
                self.assertEqual(provider.calls, [now, headers["reset"] + 1])
                self.assertEqual(grant["remaining"], 4999)
                self.assertEqual(grant["observed"], headers["reset"] + 1)
                self.assertFalse((Path(directory) / "protocol-clock.json").exists())

    def test_exact_cost_of_role_fanout_paging_and_nominal_retries(self):
        for count, plans in [(4, [(7, 216, 72, 151, 439), (100, 216, 116, 239, 571)]),
                             (7, [(10, 430, 102, 214, 746), (100, 430, 164, 338, 932)])]:
            for inventory, archives, lists, reserve, minimum in plans:
                plan = admission.request_budget(runner.phase_roles(count), inventory)
                self.assertEqual((plan["archive_requests"], plan["list_requests"], plan["retry_reserve"], plan["required"]),
                                 (archives, lists, reserve, minimum))
                now = 3000
                provider = Provider(now, [(200, inventory, rate(minimum, now + 100))])
                self.assertEqual(provider.wait(self.path, count=count)["observed"], now)
                self.assertEqual(provider.calls, [now])

    def test_persisted_cooldown_and_unsigned_deadline_prevent_probe_or_signing(self):
        now = 3000
        (self.path / "cooldown").write_text(str(now + 500))
        provider = Provider(now, [])
        with self.assertRaisesRegex(TimeoutError, "unsigned cohort relay admission deadline"):
            provider.wait(self.path, timeout=29)
        self.assertEqual(provider.calls, [])
        self.assertEqual(provider.now, now + 29)
        (self.path / "cooldown").unlink()
        for status, remaining in [(403, 0), (200, 110)]:
            with self.subTest(status=status):
                provider = Provider(now, [(status, 7, rate(remaining, now + 500))])
                with self.assertRaises(TimeoutError):
                    provider.wait(self.path, timeout=100)
                self.assertEqual(provider.calls, [now])
                self.assertGreaterEqual(int((self.path / "cooldown").read_text()), now + 501)
                (self.path / "cooldown").unlink()
        self.assertFalse((self.path / "protocol-clock.json").exists())

    def test_unconfirmed_budget_does_not_authorize_and_cannot_switch_resource(self):
        for headers in [{}, rate(4999, 1000), dict(rate(4999, 4000), resource="search"),
                        dict(rate(4999, 4000), remaining=5500)]:
            provider = Provider(3000, [(200, 7, headers)])
            with self.assertRaises(TimeoutError):
                provider.wait(self.path, timeout=30)
            self.assertEqual(provider.calls, [3000])
        with self.assertRaisesRegex(ValueError, "window limit"):
            Provider(3000, [(200, 7, rate(99, 4000, limit=100))]).wait(self.path)

    def test_stale_swapped_underfunded_or_pending_marker_never_starts_protocol_clock(self):
        clock = lambda: 3000
        runner.start_clock(self.path, "admission", runner.ADMISSION_TIMEOUT, SESSION, SOURCE, clock=clock)
        for role in PHASES["register"]:
            runner.announce_runner(self.path, role, SESSION, SOURCE, 7500)
        def admit(now=3000):
            runner.admit_runners(self.path, PHASES, SESSION, SOURCE, clock=clock, wall_clock=lambda: now)
        with self.assertRaises(wallet.WalletError):
            admit()
        observation = dict(resource="core", inventory=7, observed=3000, reset=5000, limit=5000, remaining=439)
        valid = admission.marker(SESSION, SOURCE, PHASES, 7500, observation)
        path = self.path / "admit" / "v0.json"
        for change in ({"source": "0" * 40}, {"session": SESSION.replace("-1-", "-2-")}, {"roles": list(reversed(PHASES["register"]))},
                       {"coordinator": "w0"}, {"admission_until": 8800}, {"capacity": dict(observation, resource="search")},
                       {"budget": dict(valid["budget"], required=1)},
                       {"capacity": dict(observation, remaining=438)}):
            wallet.write_json(path, dict(copy.deepcopy(valid), **change), replace=True)
            with self.assertRaises(ValueError):
                admit()
            self.assertFalse((self.path / "protocol-clock.json").exists())
        wallet.write_json(path, valid, replace=True)
        for now in [2990, 3600]:
            with self.assertRaisesRegex(ValueError, "stale or future"):
                admit(now)
        self.assertFalse((self.path / "protocol-clock.json").exists())
        # A late coordinator cannot extend the first member's availability, even with a fresh ample observation.
        early = self.path / "ready/w0.json"
        wallet.write_json(early, runner.readiness_notice("w0", SESSION, SOURCE, 2999), replace=True)
        expired = admission.marker(SESSION, SOURCE, PHASES, 2999, observation)
        wallet.write_json(path, expired, replace=True)
        with self.assertRaisesRegex(TimeoutError, "earliest cohort member"):
            admit()
        self.assertFalse((self.path / "protocol-clock.json").exists())
        wallet.write_json(early, runner.readiness_notice("w0", SESSION, SOURCE, 7500), replace=True)
        wallet.write_json(path, valid, replace=True)
        admit()
        self.assertEqual(runner.remaining_protocol_time(self.path, SESSION, SOURCE, clock=clock), relay.PROTOCOL_TIMEOUT)

    def test_each_hosted_process_waits_for_the_same_remote_marker_even_on_issuer(self):
        members = PHASES["register"]
        cutoff = int(time.time()) + runner.ADMISSION_TIMEOUT
        for role in members:
            root = self.path / role
            root.mkdir()
            local = root / "runs/runner-admission"
            runner.start_clock(local, "admission", runner.ADMISSION_TIMEOUT, SESSION, SOURCE)
            for sender in members:
                runner.announce_runner(local, sender, SESSION, SOURCE, cutoff)
        env = {"GITHUB_REPOSITORY": REPO, "GITHUB_RUN_ID": str(OBSERVED["run"]), "GITHUB_RUN_ATTEMPT": "1",
               "GH_TOKEN": "fixture", "CEREMONY_VALIDATORS": "4", "CEREMONY_HEAD": SOURCE,
               "CEREMONY_HOSTED_ARCHITECTURES": "1"}
        def action(role, command):
            with chdir(self.path / role), patch.dict(os.environ, dict(env, CEREMONY_ROLE=role)), \
                    patch("sys.argv", ["runner", command]):
                runner.main()
        now = int(time.time())
        provider = Provider(now, [(200, 7, rate(440, now + 1200))])
        original_wait = admission.wait_for_capacity
        def observed(*args):
            return original_wait(*args, opener=provider, clock=provider.clock, wall_clock=provider.clock, sleep=provider.sleep)
        with patch.object(admission, "wait_for_capacity", side_effect=observed):
            with self.assertRaises(SystemExit):
                action("w0", "authorize-relay")
            action("v0", "authorize-relay")
            action("v0", "authorize-relay")  # A resumed upload reuses the exact original observation.
        self.assertEqual(len(provider.calls), 1)
        marker_file = self.path / "v0/runs/runner-admission/admit/v0.json"
        payload = io.BytesIO()
        with zipfile.ZipFile(payload, "w") as archive:
            archive.writestr("v0.json", marker_file.read_bytes())
        raw = payload.getvalue()
        item = {"name": "sv-1-4-admit-v0", "id": 81, "expired": False, "size_in_bytes": len(raw),
                "digest": "sha256:" + hashlib.sha256(raw).hexdigest()}
        available = []
        class MarkerStore:
            def open(self, req, timeout):
                if "/runs/" in req.full_url:
                    assert "name=sv-1-4-admit-v0" in req.full_url
                    return io.BytesIO(json.dumps({"artifacts": available}).encode())
                assert req.full_url.endswith("/artifacts/81/zip")
                return io.BytesIO(raw)
        original_receive = relay.receive
        def receive(*args, **kwargs):
            kwargs["timeout"] = min(2, kwargs["timeout"])
            return original_receive(*args, **kwargs, opener=MarkerStore(), clock=provider.clock, sleep=provider.sleep)
        with patch.object(relay, "receive", side_effect=receive):
            for role in members:
                with self.assertRaises(TimeoutError):
                    action(role, "await-admission")
                with self.assertRaises(wallet.WalletError):
                    action(role, "register")
                self.assertFalse((self.path / role / "runs/runner-private").exists())
            available.append(item)
            for role in members:
                action(role, "await-admission")
                local = self.path / role / "runs/runner-admission"
                self.assertEqual(wallet.read_json(local / "admit/v0.json"), codec.loads(marker_file.read_bytes()))
                self.assertTrue(0 < runner.remaining_protocol_time(local, SESSION, SOURCE) <= relay.PROTOCOL_TIMEOUT)

    def test_cumulative_unsigned_budget_cannot_restart_or_be_added_to_protocol(self):
        runner.start_clock(self.path, "admission", 4500, SESSION, SOURCE, clock=lambda: 12)
        self.assertEqual(runner.start_clock(self.path, "admission", 4500, SESSION, SOURCE, clock=lambda: 4212), 300)
        with self.assertRaisesRegex(ValueError, "another admission"):
            runner.remaining_time(self.path, "admission", SESSION, "0" * 40, clock=lambda: 4212)
        with self.assertRaises(TimeoutError):
            runner.start_clock(self.path, "admission", 4500, SESSION, SOURCE, clock=lambda: 4512)
        self.assertFalse((self.path / "protocol-clock.json").exists())
