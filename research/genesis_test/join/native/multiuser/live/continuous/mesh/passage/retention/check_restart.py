"""Only disposable, private AF_UNIX runtimes and public closed h11 proof bytes."""
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from check_socket import cid, prepare, raw, request
from standalone import reserve


def refused(directory, store):
    try:
        fd = reserve(directory,store)
    except (OSError,ValueError):
        return
    os.close(fd)
    raise AssertionError('Unsafe runtime accepted')


def check(folder, fixture):
    store,source,run = [folder/n for n in ('store','source','runtime')]
    for d in (store,source,run):
        d.mkdir(mode=0o700)
    sock = run/'proof.sock'
    target = folder/'target'
    t,sizes,_,receipt = prepare(fixture,source)
    target.write_bytes(t)
    pin = sha256(b'h11 private test marker').hexdigest()
    (source/'beacon.json').write_bytes(raw(dict(target=json.loads(t),binding=pin)))
    opts = [store,str(sum(sizes.values())),target,sha256(t).hexdigest()]
    base = ['node',HERE/'operator.mjs']
    cmd = [sys.executable,'-I','-B',HERE/'standalone.py']
    subprocess.run(base+['copy',*opts,source],check=True,stdout=subprocess.DEVNULL)
    refused(store,store)
    run.chmod(0o755)
    refused(run,store)
    run.chmod(0o700)
    sock.write_bytes(b'retain')
    refused(run,store)
    assert sock.read_bytes() == b'retain'
    sock.unlink()
    sock.symlink_to(target)
    refused(run,store)
    assert sock.is_symlink() and target.read_bytes() == t
    sock.unlink()
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as live:
        live.bind(str(sock))
        live.listen()
        before = sock.lstat()
        refused(run,store)
        assert os.path.samestat(before,sock.lstat())
    sock.unlink()

    def read():
        data,_,_ = request(sock,'/ipfs/'+receipt)
        assert cid(data) == receipt

    def start(args,crash):
        with subprocess.Popen(cmd+args,stdout=subprocess.DEVNULL) as service:
            try:
                deadline = time.monotonic()+35
                while True:
                    assert service.poll() is None and time.monotonic() < deadline
                    try:
                        read()
                        break
                    except (FileNotFoundError,ConnectionRefusedError):
                        time.sleep(.05)
                assert stat.S_ISSOCK(sock.lstat().st_mode)
                fd = os.open(run,os.O_RDONLY | os.O_DIRECTORY)
                try:
                    try:
                        fcntl.flock(fd,fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        pass
                    else:
                        raise AssertionError('Lock lost at exec')
                finally:
                    os.close(fd)
                before = sock.lstat()
                refused(run,store)
                assert os.path.samestat(before,sock.lstat())
                read()
            finally:
                if crash:
                    service.kill()
                else:
                    service.terminate()
                try:
                    result = service.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    service.kill()
                    service.wait()
                    raise
        assert result == (-9 if crash else 0) and sock.exists() == crash

    for args in (['serve',*opts,run],['watch',*opts,source,pin,run]):
        start(args,True)
        start(args,False)
        print(args[0], 'recovered the original receipt after abrupt exit. Private Unix socket only.')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    os.umask(0o077)
    with TemporaryDirectory() as temp:
        check(Path(temp).resolve(),Path(sys.argv[1]))
