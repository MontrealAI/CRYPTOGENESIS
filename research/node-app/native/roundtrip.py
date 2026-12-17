"""Rebuild both serving copies from cold Helia, then verify every received archive."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent/'transport')]
import replay
import source_off


def run(kit, output):
    replay.need(sys.flags.isolated and sys.dont_write_bytecode and __debug__ and os.getuid() != 0,
                'Use an unprivileged engineering account and python -I -B')
    os.umask(0o077)
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        app = root/'app'
        app.mkdir()
        env = replay.unpack(kit, app)

        def check(folder, *, rebuild=False):
            with TemporaryDirectory(dir=root) as scratch:
                replay.check_receiver(app, env, Path(scratch), folder/'history.json.xz', rebuild=rebuild)

        # Both inputs to rebuild are created in this call. trial() requires a nonexistent root.
        source_off.trial(output, reopen=lambda folder: check(folder, rebuild=True))
        # The direct receiver has already been replayed before it became a server.
        for name in ['relay-a', 'relay-b', 'swap-direct-recovery', 'swap-relay-a', 'swap-relay-b']:
            check(output/name)


if __name__ == '__main__':
    run(*[Path(p).resolve() for p in sys.argv[1:]])
