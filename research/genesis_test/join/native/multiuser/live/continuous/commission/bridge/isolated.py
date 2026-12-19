"""Run the packaged three-seat path only on a networkless, fresh TEST worker."""
import asyncio
import os
from pathlib import Path
import sys

if __name__ == '__main__':
    os.umask(0o077)
    paths = list(map(Path, sys.argv[1:]))
    if (len(paths) != 4 or not sys.flags.isolated or not sys.dont_write_bytecode or
            not __debug__ or os.geteuid() == 0 or os.listdir('/sys/class/net') != ['lo'] or
            not Path('/.dockerenv').exists() or any(p.resolve() != p for p in paths) or
            paths[-1].exists() or any(Path(p).exists() for p in
                ('/var/lib/join-test', '/var/lib/join-room', '/opt/join-test'))):
        raise SystemExit('Disposable private container required')
    here = Path(__file__).resolve().parent
    sys.path[:0] = [str(here), str(here.parent/'continuation')]
    from local_return import LocalLoop
    from trial33 import main
    with asyncio.Runner(loop_factory=LocalLoop) as runner:
        runner.run(main(*paths, sustained=True))
