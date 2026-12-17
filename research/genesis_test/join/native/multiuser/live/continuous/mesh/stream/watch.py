"""Operator-controlled historical observer. No network write or signing process."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

p = argparse.ArgumentParser()
for field in ('reader', 'store', 'source', 'pins', 'pin', 'target', 'expected_file'):
    p.add_argument(field)
p.add_argument('--receipt')
a = p.parse_args()
stop = False


def halt(*_):
    global stop
    stop = True


signal.signal(signal.SIGINT, halt)
signal.signal(signal.SIGTERM, halt)
# A second watcher may never start on the same directory.
lock_path = Path(a.store)
info = lock_path.lstat()
if (not lock_path.is_dir() or lock_path.is_symlink() or info.st_uid != os.getuid() or info.st_mode & 0o077):
    raise ValueError('Private store required')
lock = os.open(lock_path/'observer.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
done = None
while not stop:
    try:
        with open(a.expected_file, 'rb') as f:
            pin = f.read(128).strip().decode('ascii')
        if pin != done:
            command = [sys.executable, '-P', a.reader, a.store, a.source, a.pins, a.pin, a.target, pin]
            if a.receipt:
                command.extend(['--receipt', a.receipt])
            child = subprocess.Popen(command)
            while child.poll() is None:
                if stop:
                    child.terminate()
                    child.wait()
                    break
                time.sleep(.2)
            if child.returncode == 0:
                done = pin
                print(json.dumps(dict(status='retained', expected=pin)), flush=True)
            elif not stop:
                raise ValueError('Replay refused')
    except (OSError, ValueError):
        print(json.dumps(dict(status='paused', historical_only=True)), flush=True)
    for _ in range(20):
        if stop:
            break
        time.sleep(.25)
print(json.dumps(dict(status='stopped')), flush=True)
