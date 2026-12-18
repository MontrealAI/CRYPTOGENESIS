"""Private operator API. Read-only HTTPS role using the same local Helia store."""
import asyncio
import fcntl
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/'bridge'))
from preserve_reader import PreservedReader
from wifi_origin import supervise


def create_gateway(profile, state, authority):
    """Read the pins under the desktop lock. No socket or new trial database."""
    if (profile.resolve() != profile or profile.stat().st_uid != os.getuid()
            or profile.stat().st_mode & 0o077 or os.geteuid() == 0):
        raise ValueError('Private profile required')
    store = profile/'helia'
    if store.is_symlink() or not store.is_dir():
        raise ValueError('Preserve first')
    fd = os.open(profile, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with tempfile.TemporaryDirectory(dir=profile) as tmp:
            data = Path(tmp)/'readback'
            subprocess.run([ROOT/'node', ROOT/'preserve-reader.mjs', 'recover', store, data],
                           cwd=ROOT, env={'HOME': str(profile), 'LANG': 'C.UTF-8'},
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           check=True, timeout=120)
            return PreservedReader(data, state, authority)
    finally:
        os.close(fd)


async def supervise_gateway(*, profile, state, authority, expected, local, witnesses,
                            interval, attach, withdraw):
    """Use #252 admission, external approval pins, durable meter and withdrawal."""
    reader = await asyncio.to_thread(create_gateway, profile, state, authority)
    await supervise(reader, expected, local, witnesses, interval, attach, withdraw)
