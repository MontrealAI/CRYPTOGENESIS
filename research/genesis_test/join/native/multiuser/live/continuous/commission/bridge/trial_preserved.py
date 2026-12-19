"""Run the original browser checks on recovered blocks alone. No listener."""
import asyncio
import os
from pathlib import Path
import sys
import tempfile
sys.path.insert(0, str(Path(__file__).resolve().parent))
from preserve_reader import PreservedReader
from trial_one_origin import run

if __name__ == '__main__':
    if not __debug__ or os.geteuid() == 0 or not sys.flags.isolated:
        sys.exit('Run unprivileged with python -IB')
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as directory:
        asyncio.run(run(Path(sys.argv[1]), Path(sys.argv[2]), Path(directory), PreservedReader))
