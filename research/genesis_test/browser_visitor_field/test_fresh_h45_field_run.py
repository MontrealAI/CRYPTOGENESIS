import unittest,time
from unittest.mock import Mock
from fresh_h45_field_run import field,closed_report


class Field(unittest.TestCase):
    def test_read_requires_clean_exit(self):
        for command in ('cat; exit 1','cat; echo extra','head -c 16385 /dev/zero'):
            with self.assertRaises((ValueError,BrokenPipeError)):
                closed_report(['/bin/sh','-c',command],b'{}\n',int(time.time())+5)
        self.assertEqual(closed_report(['/bin/cat'],b'{}\n',int(time.time())+5),b'{}\n')

    def test_preflight_failure_closes(self):
        timers=Mock()
        timers.s={'run':'run'}
        timers.handoff.side_effect=ValueError
        assemble=Mock()
        with self.assertRaises(ValueError):
            field(timers=timers,backups=[],backup_pin='',gates={},observed=None,expected={},
                  expected_pin='',plan={'run':'run'},claims=None,funded=None,ttl=1,
                  clock=time.time,assemble=assemble)
        timers.stop_and_reconcile.assert_called_once_with('run')
        assemble.assert_not_called()

    def test_sanitized_guest_failure(self):
        from fresh_h45_preview_delivery import REPORT_ENTRY,REMOTE
        import sys,tempfile
        compile(REMOTE,'preview','exec')
        with tempfile.NamedTemporaryFile('w',suffix='.py') as f:
            for reason,label in [('active native journal requires reconciliation, not restore','active journal'),
                                 ('private value','guest bootstrap')]:
                f.seek(0)
                f.truncate()
                f.write("try:raise ValueError("+repr(reason)+")\nexcept Exception:raise SystemExit('HOLD')\n")
                f.flush()
                with self.assertRaisesRegex(ValueError,'^Read-only report refused: '+label+'$'):
                    closed_report([sys.executable,'-ISB','-c',REPORT_ENTRY,f.name],b'{}',int(time.time())+5)
