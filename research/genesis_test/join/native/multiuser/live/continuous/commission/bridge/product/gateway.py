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


async def start_gateway(*, profile, state, approved_digest, expected, interval,
                        sock, tls, ready, withdraw):
    """Run on the operator's dedicated pre-bound socket for one approved trial."""
    import socket
    import ssl
    from aiohttp import web
    from roles import read_profile
    from wifi_origin import private
    from preserve_reader import window
    config, digest = await asyncio.to_thread(read_profile, ROOT/'roles.json')
    settings = config['gateway']
    if digest != approved_digest or settings is None:
        raise ValueError('No matching gateway approval')
    address, port = sock.getsockname()[:2]
    if (private(address) != private(settings['local']) or port != 443
            or sock.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN)
            or sock.type != socket.SOCK_STREAM
            or tls.protocol != ssl.PROTOCOL_TLS_SERVER
            or tls.minimum_version < ssl.TLSVersion.TLSv1_2):
        raise ValueError('Wrong dedicated TLS host')
    runner = None

    async def attach(app):
        nonlocal runner
        runner = web.AppRunner(app, access_log=None, shutdown_timeout=1,
                               keepalive_timeout=5, handler_cancellation=True)
        await runner.setup()
        host = settings['authority']
        if not window.allowed(state, host, 'https://'+host):
            raise ValueError('Inactive trial')
        await web.SockSite(runner, sock, ssl_context=tls).start()
        ready.set()

    async def close():
        try:
            if runner is not None:
                await runner.cleanup()
        finally:
            await withdraw()

    try:
        await supervise_gateway(profile=profile, state=state, expected=expected,
                                interval=interval, attach=attach, withdraw=close, **settings)
    finally:
        sock.close()


def stop_gateway(state):
    """Persist revocation. The supervisor observes this even on an idle host."""
    from preserve_reader import window
    window.stop(state)
