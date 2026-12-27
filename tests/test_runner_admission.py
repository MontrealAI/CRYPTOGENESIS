import datetime as dt
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from contextlib import chdir
from unittest.mock import patch
import zipfile

from cryptogenesis import codec, wallet
from qualification import artifact_relay as relay, relay_admission as capacity, runner_ceremony as runner


INCIDENT = Path(__file__).resolve().parents[1] / "evidence" / "hosted-ceremony-47027699320"
RECORD = json.loads((INCIDENT / "observation.json").read_text())
PHASES = runner.phase_roles(4)
ROLES = PHASES["register"]
SESSION = "47027699320-1-4"
SOURCE = RECORD["source"]


def utc(stamp):
    return dt.datetime.fromisoformat(stamp).timestamp()


class RecordedSchedule:
    """Replay the observed upload offsets on a virtual clock against the real receiver."""

    def __init__(self):
        self.now = 0
        self.phase = "register"
        self.duplicate = False
        self.conflict = False
        origin = min(utc(row["upload_complete_utc"]) for row in RECORD["roles"])
        self.arrivals = {row["role"]: utc(row["upload_complete_utc"]) - origin for row in RECORD["roles"]}
        self.archives = {}
        for row in RECORD["roles"]:
            role = row["role"]
            self.archives["register", role] = (INCIDENT / row["artifact"]).read_bytes()
            out = io.BytesIO()
            with zipfile.ZipFile(out, "w") as archive:
                notice = runner.readiness_notice(role, SESSION, SOURCE, runner.ADMISSION_TIMEOUT)
                archive.writestr(role + ".json", codec.canonical(notice) + b"\n")
            self.archives["ready", role] = out.getvalue()

    def clock(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds

    def open(self, request, timeout):
        if "/runs/" not in request.full_url:
            index = int(request.full_url.rsplit("/", 2)[-2])
            return io.BytesIO(self.archives[self.phase, ROLES[index - 1]])
        items = []
        for index, role in enumerate(ROLES, start=1):
            data = self.archives[self.phase, role]
            item = {"name": f"sv-1-4-{self.phase}-{role}", "id": index, "expired": False,
                    "size_in_bytes": len(data), "digest": "sha256:" + hashlib.sha256(data).hexdigest()}
            # Another attempt's complete roster is available before this one.
            items.append(dict(item, name=f"sv-2-4-{self.phase}-{role}"))
            if self.now >= self.arrivals[role]:
                items.append(item)
                if self.duplicate:
                    items.append(dict(item, id=index + 100 if self.conflict else index))
        return io.BytesIO(json.dumps({"artifacts": items}).encode())

    def receive(self, directory, **options):
        relay.receive("MontrealAI/CRYPTOGENESIS", RECORD["run"], 1, 4, self.phase, ROLES, directory, "test",
                      opener=self, clock=self.clock, sleep=self.advance, **options)


class RunnerAdmissionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.exchange = self.root / "exchange"
        self.admission = self.root / "runner-admission"

    def prepare_marker(self, directory, phases, session, *, wall_clock):
        now = int(wall_clock())
        observed = {"resource": "core", "inventory": len(phases["register"]), "limit": 5000, "remaining": 4100,
                    "reset": now + 3600, "observed": now}
        cutoff = runner.verify_ready_cohort(directory, phases["register"], session, SOURCE)
        wallet.write_json(directory / "admit" / "v0.json", capacity.marker(session, SOURCE, phases, cutoff, observed))

    def test_recorded_57_minute_skew_is_admitted_before_registration_clock_starts(self):
        schedule = RecordedSchedule()
        with self.assertRaises(TimeoutError) as original:
            schedule.receive(self.exchange / "old")
        proposer = next(row for row in RECORD["roles"] if row["role"] == "v0")
        self.assertEqual(str(original.exception), f"artifact relay deadline; missing verified messages: {proposer['missing']}")
        self.assertEqual(schedule.now, relay.REGISTRATION_TIMEOUT)
        # The revised workflow uses the same arrival offsets to publish readiness first.
        schedule.now, schedule.phase, schedule.duplicate = 0, "ready", True
        schedule.receive(self.admission / "ready", timeout=runner.ADMISSION_TIMEOUT, poll_interval=60,
                         wall_clock=schedule.clock,
                         ready_cutoff=lambda role, notice: runner.verify_ready_notice(role, notice, SESSION, SOURCE))
        self.assertGreaterEqual(schedule.now, max(schedule.arrivals.values()))
        runner.start_clock(self.admission, "admission", runner.ADMISSION_TIMEOUT, SESSION, SOURCE, clock=lambda: 0)
        self.prepare_marker(self.admission, PHASES, SESSION, wall_clock=schedule.clock)
        runner.admit_runners(self.admission, PHASES, SESSION, SOURCE, clock=schedule.clock, wall_clock=schedule.clock)
        self.assertEqual(runner.remaining_protocol_time(self.admission, SESSION, SOURCE, clock=schedule.clock),
                         relay.PROTOCOL_TIMEOUT)
        schedule.phase = "register"
        schedule.arrivals = {role: schedule.now + 20 for role in ROLES}
        schedule.receive(self.exchange / "register")
        self.assertEqual(set(self.real_ceremony().public_registrations()), set(ROLES))
        for row in RECORD["roles"]:
            raw = schedule.archives["register", row["role"]]
            self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), (row["archive_bytes"], row["sha256"]))

    def real_ceremony(self):
        return runner.Ceremony("v0", self.root / "private", self.exchange, SESSION, 4, hosted_architectures=True)

    def test_wrong_registration_possession_proof_still_fails(self):
        schedule = RecordedSchedule()
        schedule.now = max(schedule.arrivals.values()) + 1
        schedule.receive(self.exchange / "register")
        first = self.exchange / "register" / "v0.json"
        record = wallet.read_json(first)
        record["possession"] = wallet.read_json(self.exchange / "register" / "v1.json")["possession"]
        wallet.write_json(first, record, replace=True)
        with self.assertRaisesRegex(ValueError, "invalid ceremony possession proof"):
            self.real_ceremony().public_registrations()

    def test_incomplete_or_conflicting_admission_never_starts_signed_clock(self):
        schedule = RecordedSchedule()
        schedule.phase = "ready"
        schedule.arrivals["w2"] = runner.ADMISSION_TIMEOUT + 1
        with self.assertRaisesRegex(TimeoutError, "ready-w2"):
            schedule.receive(self.admission / "ready", timeout=runner.ADMISSION_TIMEOUT, poll_interval=60)
        self.assertFalse((self.admission / "protocol-clock.json").exists())
        schedule.duplicate = schedule.conflict = True
        with self.assertRaisesRegex(ValueError, "conflicting immutable"):
            schedule.receive(self.admission / "ready")
        with self.assertRaises(wallet.WalletError):
            runner.admit_runners(self.admission, PHASES, SESSION, SOURCE)

    def test_expired_notice_stops_a_partial_cohort_before_the_next_download_or_sleep(self):
        schedule = RecordedSchedule()
        schedule.phase = "ready"
        schedule.now = runner.ADMISSION_TIMEOUT
        schedule.arrivals["w2"] = schedule.now + 100
        with patch.object(schedule, "open", wraps=schedule.open) as request, \
                self.assertRaisesRegex(TimeoutError, "unsigned admission budget expired.*v0"):
            schedule.receive(self.admission / "ready", timeout=runner.ADMISSION_TIMEOUT, poll_interval=60,
                             wall_clock=schedule.clock,
                             ready_cutoff=lambda role, notice: runner.verify_ready_notice(role, notice, SESSION, SOURCE))
        self.assertEqual(request.call_count, 2)  # One listing and the first verified notice.
        self.assertEqual(schedule.now, runner.ADMISSION_TIMEOUT)
        self.assertFalse((self.admission / "protocol-clock.json").exists())

    def test_restarted_ten_role_wait_cannot_sign_after_a_partial_notice_expires(self):
        session = "123-2-7"
        env = {"CEREMONY_ROLE": "v0", "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2",
               "CEREMONY_VALIDATORS": "7", "CEREMONY_HEAD": SOURCE, "CEREMONY_HOSTED_ARCHITECTURES": "1",
               "GITHUB_REPOSITORY": "MontrealAI/CRYPTOGENESIS", "GH_TOKEN": "test"}
        with chdir(self.root), patch.dict(os.environ, env), patch.object(relay, "build_opener") as opener:
            directory = Path("runs/runner-admission")
            runner.start_clock(directory, "admission", runner.ADMISSION_TIMEOUT, session, SOURCE)
            runner.announce_runner(directory, "w2", session, SOURCE, int(runner.time.time()) - 1)
            with patch("sys.argv", ["runner", "await-ready"]), \
                    self.assertRaisesRegex(TimeoutError, "unsigned admission budget expired.*w2"):
                runner.main()
            opener.return_value.open.assert_not_called()
            with patch("sys.argv", ["runner", "register"]), self.assertRaises(wallet.WalletError):
                runner.main()
            self.assertFalse((directory / "protocol-clock.json").exists())
            self.assertFalse(Path("runs/runner-private").exists())

    def test_ten_role_wait_ends_at_first_cutoff_with_three_runners_still_missing(self):
        schedule = RecordedSchedule()
        session = "123-2-7"
        roles = runner.phase_roles(7)["register"]
        missing = {"v0", "v5", "w1"}
        rows, payloads = [], {}
        for i, role in enumerate(roles, 1):
            if role in missing:
                continue
            # w2 started first. Its cutoff is inside the next polling period.
            cutoff = 1017 if role == "w2" else 5500
            notice = runner.readiness_notice(role, session, SOURCE, cutoff)
            out = io.BytesIO()
            with zipfile.ZipFile(out, "w") as archive:
                archive.writestr(role + ".json", codec.canonical(notice) + b"\n")
            data = payloads[str(i)] = out.getvalue()
            rows.append({"name": f"sv-2-7-ready-{role}", "id": i, "expired": False,
                         "size_in_bytes": len(data), "digest": "sha256:" + hashlib.sha256(data).hexdigest()})

        def respond(request, timeout):
            if "/runs/" in request.full_url:
                return io.BytesIO(json.dumps({"artifacts": rows}).encode())
            return io.BytesIO(payloads[request.full_url.rsplit("/", 2)[-2]])

        with patch.object(schedule, "open", side_effect=respond) as request, \
                self.assertRaisesRegex(TimeoutError, "expired.*ready-v0.*ready-v5.*ready-w1"):
            relay.receive("owner/repo", 123, 2, 7, "ready", roles, self.admission / "ready", "test",
                          opener=schedule, timeout=runner.ADMISSION_TIMEOUT, poll_interval=60,
                          clock=schedule.clock, wall_clock=lambda: 1000 + schedule.now, sleep=schedule.advance,
                          ready_cutoff=lambda role, notice: runner.verify_ready_notice(role, notice, session, SOURCE))
        self.assertEqual(schedule.now, 17)
        self.assertEqual(request.call_count, 8)
        self.assertFalse((self.admission / "protocol-clock.json").exists())

    def test_interrupted_admission_preserves_deadline_checks_source_and_attempt(self):
        cutoff = int(runner.time.time()) + runner.ADMISSION_TIMEOUT
        for role in ROLES:
            runner.announce_runner(self.admission, role, SESSION, SOURCE, cutoff)
        runner.announce_runner(self.admission, "v0", SESSION, SOURCE, cutoff)
        for session, source in [("47027699320-2-4", SOURCE), (SESSION, "0" * 40)]:
            with self.subTest(session=session, source=source), self.assertRaisesRegex(ValueError, "readiness"):
                runner.admit_runners(self.admission, PHASES, session, source)
        runner.start_clock(self.admission, "admission", runner.ADMISSION_TIMEOUT, SESSION, SOURCE, clock=lambda: 0)
        self.prepare_marker(self.admission, PHASES, SESSION, wall_clock=runner.time.time)
        runner.admit_runners(self.admission, PHASES, SESSION, SOURCE, clock=lambda: 10)
        runner.admit_runners(self.admission, PHASES, SESSION, SOURCE, clock=lambda: 1500)
        self.assertEqual(runner.remaining_protocol_time(self.admission, SESSION, SOURCE, clock=lambda: 1500), 10)
        with self.assertRaisesRegex(TimeoutError, "budget expired"):
            runner.admit_runners(self.admission, PHASES, SESSION, SOURCE, clock=lambda: 1510)
        with self.assertRaisesRegex(ValueError, "another admission"):
            runner.remaining_protocol_time(self.admission, SESSION, "0" * 40, clock=lambda: 15)

    def test_hosted_entry_point_cannot_generate_keys_before_admission(self):
        env = {"CEREMONY_ROLE": "v0", "GITHUB_RUN_ID": str(RECORD["run"]), "GITHUB_RUN_ATTEMPT": "1",
               "CEREMONY_VALIDATORS": "4", "CEREMONY_HEAD": SOURCE, "CEREMONY_HOSTED_ARCHITECTURES": "1"}
        with chdir(self.root), patch.dict(os.environ, env), patch("sys.argv", ["runner", "ready"]):
            runner.main()
            self.assertEqual(wallet.read_json(Path("runs/runner-admission/ready/v0.json")),
                             runner.readiness_notice("v0", SESSION, SOURCE, wallet.read_json(
                                 Path("runs/runner-admission/admission-clock.json"))["utc_end"]))
            with patch("sys.argv", ["runner", "register"]), self.assertRaises(wallet.WalletError):
                runner.main()
            self.assertFalse(Path("runs/runner-private").exists())

    def test_seven_validator_entry_point_requires_all_ten_and_caps_late_receive(self):
        session = "123-2-7"
        env = {"CEREMONY_ROLE": "v0", "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2",
               "CEREMONY_VALIDATORS": "7", "CEREMONY_HEAD": SOURCE, "CEREMONY_HOSTED_ARCHITECTURES": "1",
               "GITHUB_REPOSITORY": "MontrealAI/CRYPTOGENESIS", "GH_TOKEN": "test"}
        with chdir(self.root), patch.dict(os.environ, env), patch.object(relay, "receive") as receive:
            directory = Path("runs/runner-admission")
            phases = runner.phase_roles(7)
            roles = phases["register"]
            runner.start_clock(directory, "admission", runner.ADMISSION_TIMEOUT, session, SOURCE)
            cutoff = wallet.read_json(directory / "admission-clock.json")["utc_end"]
            for role in roles[:-1]:
                runner.announce_runner(directory, role, session, SOURCE, cutoff)
            with patch("sys.argv", ["runner", "await-ready"]):
                with self.assertRaises(wallet.WalletError):
                    runner.main()
                runner.announce_runner(directory, "w2", session, SOURCE, cutoff)
                runner.main()
            self.assertEqual(receive.call_args.args, ("MontrealAI/CRYPTOGENESIS", 123, 2, 7, "ready", roles,
                                                     directory / "ready", "test"))
            self.assertTrue(0 < receive.call_args.kwargs["timeout"] <= runner.ADMISSION_TIMEOUT)
            self.assertEqual(receive.call_args.kwargs["poll_interval"], 60)
            check = receive.call_args.kwargs["ready_cutoff"]
            notice = runner.readiness_notice("w2", session, SOURCE, cutoff)
            self.assertEqual(check("w2", notice), cutoff)
            for change in ({"source": "0" * 40}, {"session": "123-1-7"}, {"role": "w1"},
                           {"admission_until": True}, {"other": 1}):
                with self.subTest(change=change), self.assertRaisesRegex(ValueError, "readiness"):
                    check("w2", dict(notice, **change))
            self.assertFalse((directory / "protocol-clock.json").exists())
            with patch("sys.argv", ["runner", "await-admission"]):
                with self.assertRaises(wallet.WalletError):
                    runner.main()
                self.prepare_marker(directory, phases, session, wall_clock=runner.time.time)
                runner.main()
            self.assertEqual(receive.call_args.args[4:6], ("admit", ("v0",)))
            with patch("sys.argv", ["runner", "receive-artifacts", "--phase", "vote-initial"]), \
                    patch.object(runner, "remaining_protocol_time", return_value=17):
                runner.main()
            self.assertEqual(receive.call_args.kwargs, {
                "timeout": 17, "cooldown_file": directory / f"provider-cooldown-{session}",
            })
