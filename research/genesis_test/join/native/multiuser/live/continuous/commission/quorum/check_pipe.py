"""Read the original registry history via the private input pipe and installed export index."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent/'archive_trial')]
from installed import bind
from check import registry, EARLY, LAST, QUOTA
from release import check, sha


def main(app, archive):
    os.umask(0o077)
    bind(app)
    from publisher import raw
    from forward import rows as parse
    pins, profile, rows = registry(archive)
    def packet(row):
        return raw({k:json.loads(v) for k,v in row.items()})+b'\n'
    frames = [packet(r) for r in rows]
    for bad in (frames[0][:-1], b' '+frames[0], b'{}\n', b'a'*(4<<20)):
        try:
            next(parse(io.BytesIO(bad)))
        except ValueError:
            continue
        raise ValueError('Framing')
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        store = root/'store'
        store.mkdir(mode=0o700)
        (root/'profile').write_bytes(profile)
        (root/'pins').write_bytes(raw(pins))
        cmd = [sys.executable,'-I','-B',HERE/'forward.py',app,store,root/'pins',root/'profile',
               sha(raw(pins)),'--quota',str(QUOTA)]
        def run(content, extra=(), success=True):
            p = subprocess.run(cmd+list(extra),input=content,capture_output=True,timeout=120)
            check((p.returncode == 0) == success, 'Unexpected result')
            if not success:
                check(not p.stdout, 'Unexpected output during blocked start')
            return p.stdout.splitlines(keepends=True)
        a = run(b''.join(frames[:14]))
        check(len(a) == 14, 'Short initial publication')
        floor = raw(json.loads(a[-1])['target'])
        (root/'floor').write_bytes(floor)
        run(b'',success=False)
        run(b'',['--floor',root/'floor','0'*64],False)
        b = run(b''.join(frames[14:]),['--floor',root/'floor',sha(floor)])
        check(len(b) == 6 and raw(json.loads(b[0])['target']) == floor
              and json.loads(b[-1])['target']['root'] == LAST, 'Recovery or final head')
        # Use one copy of the restart event for a single continuing consumer.
        subprocess.run(['node',HERE/'check_index.mjs',app,store,EARLY],
                       input=b''.join(a+b[1:]),check=True,timeout=45)
        print('PASS private pipe, four framing refusals, two missing/wrong floor refusals, 14 -> 19')


if __name__ == '__main__':
    main(*[Path(x).resolve() for x in sys.argv[1:]])
