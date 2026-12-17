"""Private-state, cancellation, consent and low-space tests. No external requests."""
import argparse
import asyncio
import os
from pathlib import Path
import shutil
import sqlite3
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from launch import App,web,private


async def checks(path):
    profile = path/'state'
    private(profile)
    app = App(profile)
    app.db.execute("UPDATE prefs SET choice='paused' WHERE id=1")

    async def detached():
        with sqlite3.connect(profile/'settings.sqlite') as probe:
            assert probe.execute('SELECT choice FROM prefs').fetchone()==('off',)
    app.detach = detached
    await app.halt('off')
    with patch.object(shutil,'disk_usage',return_value=argparse.Namespace(free=1024)):
        await app.verify(False)
        assert app.error=='disk' and not app.verified and app.port is None
    before=app.since
    app.authority='127.0.0.1:1'
    class Status:
        host=app.authority
        method='POST'
        path='/api'
        content_type='application/json'
        remote='127.0.0.1'
        query_string=''
        headers={'Origin':'http://'+host,'Authorization':'Bearer '+app.key}
        async def json(self):
            return {'action':'status'}
    app.db.close()
    try:
        await app.control(Status())
        raise AssertionError('Status succeeded with closed DB')
    except sqlite3.Error:
        assert app.since==before
    stopped=[]
    async def shutdown():
        stopped.append(True)
    app.detach=shutdown
    try:
        await app.halt('off')
        raise AssertionError('Stop persistence error concealed')
    except web.HTTPInsufficientStorage:
        assert stopped and app.stop.is_set()


if __name__=='__main__':
    if not sys.flags.isolated or not __debug__ or os.getuid()==0:
        raise SystemExit('Use an ordinary account with python -I -B')
    os.umask(0o077)
    with TemporaryDirectory() as temp:
        root=Path(temp).resolve()
        asyncio.run(checks(root))
        foreign=root/'foreign'
        private(foreign)
        (foreign/'original').write_bytes(b'keep')
        for stage in ('unrelated','linked','unknown'):
            if stage=='linked':
                (foreign/'settings.sqlite').symlink_to(root/'state/settings.sqlite')
            if stage=='unknown':
                (foreign/'settings.sqlite').unlink()
                (foreign/'settings.sqlite').write_bytes(b'newer format')
            try:
                App(foreign)
                raise AssertionError('Accepted foreign directory')
            except ValueError:
                assert (foreign/'original').read_bytes()==b'keep'
        assert (foreign/'settings.sqlite').read_bytes()==b'newer format'
        assert not (foreign/'proofs').exists()
    print('PASS · durable Stop before shutdown, simulated low space, failed status heartbeat, storage failure and foreign profile refusals')
