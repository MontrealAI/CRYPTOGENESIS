"""Confirm a second lab cannot take the first lab's slot or leave a stale lock."""
import subprocess, sys, tempfile, os
from lab_lock import lab_slot

with tempfile.TemporaryDirectory() as location:
    tempfile.tempdir=location
    env={**os.environ,'TMPDIR':location}
    cmd=[sys.executable,'-B','-c','from lab_lock import lab_slot\nwith lab_slot():print("admitted")']
    with lab_slot():
        trial=subprocess.run(cmd,capture_output=True,text=True,env=env)
        if not trial.returncode or 'Another local fixture' not in trial.stderr:
            raise AssertionError('Concurrent run admission')
    if subprocess.check_output(cmd,text=True,env=env).strip()!='admitted':
        raise AssertionError('Stale lock')
print('Refused overlap and admitted next run')
