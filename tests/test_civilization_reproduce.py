"""Check that ZIP decoding authenticates the external anchor before admitting evidence."""
from hashlib import sha256
from pathlib import Path
import signal
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import call, patch
from zipfile import ZipFile

from qualification.civilization_evaluation import runner
from qualification.civilization_reproduce import open_public_inputs


class PublicReadbackTests(unittest.TestCase):
    def test_wrong_pin_substitution_and_budget(self):
        with tempfile.TemporaryDirectory() as name:
            archive = Path(name) / 'public.zip'
            data = b'{"generation":1}\n'
            expected = sha256(data).hexdigest()
            with ZipFile(archive, 'w') as z:
                z.writestr('pins.json', data)
                z.writestr('proofs/original', b'original')
            with open_public_inputs(archive, expected, 1024) as folder:
                self.assertEqual((folder / 'proofs/original').read_bytes(), b'original')
            for pin, budget in [('0' * 64, 1024), (expected, 5)]:
                with self.assertRaises(ValueError), open_public_inputs(archive, pin, budget):
                    self.fail('admitted altered evidence or budget')

    def test_member_path_must_remain_inside_packet(self):
        with tempfile.TemporaryDirectory() as name:
            archive = Path(name) / 'public.zip'
            with ZipFile(archive, 'w') as z:
                z.writestr('pins.json', b'original')
                z.writestr('../file', b'wrong')
            with self.assertRaises(ValueError), open_public_inputs(archive, sha256(b'original').hexdigest(), 1024):
                self.fail('path escaped the archive')


class SolverOutputTests(unittest.TestCase):
    def test_solver_namespace_and_timeout_reaping(self):
        with tempfile.TemporaryDirectory() as name:
            area = Path(name)
            solver = area / 'ordinary.py'
            solver.write_bytes(b'# neutral input\n')
            command, _, _, _ = runner.isolated_command(area, solver)
            self.assertTrue({'--pid', '--fork', '--kill-child'} <= set(command[:command.index('--')]))

        launcher, namespace_init = 41, 42
        exit_status = (launcher, 137 << 8, object())
        stopped = SimpleNamespace(si_code=runner.os.CLD_STOPPED)
        with (
            patch.object(runner.os, 'kill') as kill,
            patch.object(runner.os, 'killpg') as kill_group,
            patch.object(runner.os, 'waitid', return_value=stopped),
            patch.object(Path, 'iterdir', return_value=iter([Path(f'/proc/{namespace_init}')])),
            patch.object(Path, 'read_text', return_value=f'PPid:\t{launcher}\n'),
            patch.object(runner.os, 'wait4', return_value=exit_status) as wait,
        ):
            self.assertEqual(runner.terminate_namespace(launcher), exit_status)
            self.assertEqual(kill.call_args_list, [call(launcher, signal.SIGSTOP),
                                                   call(namespace_init, signal.SIGKILL),
                                                   call(launcher, signal.SIGCONT)])
            kill_group.assert_not_called()
            wait.assert_called_once_with(launcher, 0)

    def test_malformed_zero_exit_preserves_measured_execution(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            solver = folder / 'solution.py'
            solver.write_bytes(b'# neutral input\n')
            input_dir, output = folder / 'input', folder / 'output'
            input_dir.mkdir()
            output.mkdir()
            plan_path = output / 'plan.json'
            usage = SimpleNamespace(ru_utime=0.01, ru_stime=0.02, ru_maxrss=4)
            command = (['solver'], {}, input_dir, output)
            process = SimpleNamespace(pid=1, returncode=None)
            with (
                patch.object(runner, 'isolated_command', return_value=command),
                patch.object(runner.subprocess, 'Popen', return_value=process),
                patch.object(runner.os, 'wait4', return_value=(1, 0, usage)),
            ):
                for malformed in (b'{', b'{"request":1,"request":2}', b'{"value":1e999}', b'[]'):
                    with self.subTest(candidate=malformed):
                        plan_path.write_bytes(malformed)
                        plan, stats = runner.run(solver, {})
                        self.assertIsNone(plan)
                        self.assertEqual(stats['exit_code'], 0)
                        self.assertEqual(stats['cpu_ns'], 30_000_000)
                        self.assertEqual(stats['peak_rss_bytes'], 4096)
                        self.assertIn('total_observed_ns', stats)
                        self.assertIn('invalid solver output', stats['error'])
                healthy = b'{"status":"complete","requests":[]}'
                plan_path.write_bytes(healthy)
                plan, stats = runner.run(solver, {})
                self.assertEqual(plan, {'status': 'complete', 'requests': []})
                self.assertNotIn('error', stats)

    def test_plan_requires_a_bounded_regular_file(self):
        with tempfile.TemporaryDirectory() as name:
            output = Path(name)
            path = output / 'plan.json'
            neutral = output / 'neutral.json'
            neutral.write_bytes(b'{}')
            path.symlink_to(neutral)
            with self.assertRaises(OSError):
                runner.read_plan(output)
            path.unlink()
            path.mkdir()
            with self.assertRaisesRegex(ValueError, 'regular file'):
                runner.read_plan(output)
            path.rmdir()
            path.write_bytes(b'{"valid":true}')
            with patch.object(runner, 'MAX_PLAN_BYTES', 2):
                with self.assertRaisesRegex(ValueError, 'byte limit'):
                    runner.read_plan(output)
