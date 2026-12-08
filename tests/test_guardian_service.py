"""Exercise dedicated TEST unit installation and recovery boundaries."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis import guardian_service as service


class GuardianServiceTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.config = Path(directory.name)
        env = patch.dict("os.environ", XDG_CONFIG_HOME=str(self.config))
        self.addCleanup(env.stop)
        env.start()
        self.profile = service.Service(self.config / "profile %$.json", "a" * 64, "guardian-01", "test")

    def info(self, *, active="inactive", dropin="", enabled="disabled"):
        return (f"LoadState=loaded\nFragmentPath={self.profile.unit}\nDropInPaths={dropin}\n"
                f"ActiveState={active}\nUnitFileState={enabled}\nMemoryCurrent=16384\n")

    def test_unit_contains_static_python_target_with_literal_paths(self):
        unit = self.profile.config(python="/opt/python environments/validator/python").decode()
        self.assertIn('Type=notify\nNotifyAccess=main', unit)
        self.assertIn('ExecStart=:"/opt/python environments/validator/python"', unit)
        self.assertIn('profile %%', unit)
        self.assertIn('NoNewPrivileges=yes', unit)
        self.assertIn("run", unit)
        with self.assertRaises(ValueError):
            service.unit_argument("local\nnew-unit-setting")

    def test_retries_identical_unit_without_replacing_its_content(self):
        launch = []
        initial = iter(["LoadState=not-found\n", self.info(), self.info(active="active", enabled="enabled")])

        def manager(command, *args, **kwargs):
            launch.append(command)
            return next(initial) if command == "show" else ""

        with patch.object(service, "control", side_effect=manager):
            result = service.install_and_start(self.profile)
        self.assertEqual(launch, ["show", "daemon-reload", "show", "start", "enable", "show"])
        self.assertTrue(result["enabled"])
        content = self.profile.unit.read_bytes()
        self.assertEqual(content, self.profile.config())
        inode = self.profile.unit.stat().st_ino
        with patch.object(service, "control", side_effect=lambda command, *args, **kwargs:
                          self.info(active="active", enabled="enabled") if command == "show" else ""):
            service.install_and_start(self.profile)
        self.assertEqual(self.profile.unit.stat().st_ino, inode)

    def test_detects_an_override_before_any_native_service_action(self):
        with patch.object(service, "control", return_value=self.info(dropin="/unexpected/override.conf")) as manager:
            with self.assertRaisesRegex(ValueError, "override owns"):
                service.restart(self.profile)
            self.assertEqual(manager.call_count, 1)

    def test_conflicting_existing_blob_is_preserved(self):
        self.profile.unit.parent.mkdir(parents=True)
        self.profile.unit.write_bytes(b"unrelated")
        with patch.object(service, "control", return_value="LoadState=not-found\n") as manager:
            with self.assertRaisesRegex(ValueError, "different content"):
                service.install_and_start(self.profile)
            self.assertEqual(manager.call_count, 1)
        self.assertEqual(self.profile.unit.read_bytes(), b"unrelated")

    def test_wrong_profile_digest_fails_before_any_operator_io(self):
        self.profile.profile.write_text('{"schema":"untrusted"}')
        with self.assertRaisesRegex(ValueError, "independently retained"):
            service.checked(self.profile.profile, self.profile.pin)
