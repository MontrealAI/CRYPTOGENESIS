"""Offline lifecycle test. No network access or TLS material."""
import asyncio
from pathlib import Path
import ssl
import socket
import sys
from unittest.mock import AsyncMock, Mock, patch
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gateway


async def run():
    from preserve_reader import window
    config = {'gateway': dict(local='10.0.0.1', witnesses=['10.0.0.2'], authority='node.invalid')}
    sock = Mock(type=socket.SOCK_STREAM)
    sock.getsockname.return_value = ('10.0.0.1',443)
    sock.getsockopt.return_value = 0
    ready, withdraw = asyncio.Event(), AsyncMock()
    staged = Mock(start=AsyncMock())
    runner = Mock(setup=AsyncMock(), cleanup=AsyncMock())
    async def supervise(**kw):
        await kw['attach'](Mock())
        await kw['withdraw']()
    async def start(pin):
        await gateway.start_gateway(profile=None, state=None, approved_digest=pin,
            expected={}, interval=None, sock=sock, tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER),
            ready=ready, withdraw=withdraw)
    with patch('roles.read_profile', return_value=(config,'correct')), \
            patch.object(gateway,'supervise_gateway',supervise), \
            patch.object(window,'allowed',return_value=True), \
            patch('aiohttp.web.AppRunner',return_value=runner), \
            patch('aiohttp.web.SockSite',return_value=staged):
        try:
            await start('wrong')
        except ValueError:
            assert not ready.is_set()
            staged.start.assert_not_called()
        else:
            raise AssertionError()
        await start('correct')
        assert ready.is_set()
        staged.start.assert_awaited_once()
        runner.cleanup.assert_awaited_once()
        withdraw.assert_awaited_once()
        sock.close.assert_called_once()
        print('PASS digest refusal, mocked gateway mount and withdrawal')


if __name__ == '__main__':
    asyncio.run(run())
