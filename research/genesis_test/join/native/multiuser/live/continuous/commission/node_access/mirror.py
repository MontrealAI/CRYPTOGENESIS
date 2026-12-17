"""Single flight, content-addressed access to one private Helia process."""
import asyncio
import base64
from hashlib import sha256
import json
from pathlib import Path


class Mirror:
    def __init__(self, process, root, app, first):
        self.root, self.app, self.first = root, app, first
        self.process = process
        self.lock = asyncio.Lock()
        self.reads = 0

    @classmethod
    async def open(cls, root, app, first):
        process = await asyncio.create_subprocess_exec(
            'node', Path(__file__).with_suffix('.mjs'), app, root/'helia', root/'verified', first,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
        return cls(process, root, app, first)

    async def cold_restart(self, expected):
        # Only on a stopped proof listener. Supply an external verified floor,
        # and give the new process no source path or ingestion operation.
        async with self.lock:
            await self.close()
            self.process = await asyncio.create_subprocess_exec(
                'node', Path(__file__).with_suffix('.mjs'), self.app, self.root/'helia',
                '-', self.first, json.dumps(expected),
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
        if await self.read('audit') != expected:
            raise ValueError('Cold audit failed')

    async def read(self, key):
        p = self.process
        async with self.lock:
            try:
                async with asyncio.timeout(12):
                    p.stdin.write(key.encode('ascii')+b'\n')
                    await p.stdin.drain()
                    n = int.from_bytes(await p.stdout.readexactly(4))
                    if n > 1048576:
                        raise ValueError('Size')
                    data = await p.stdout.readexactly(n)
            except BaseException:
                if p.returncode is None:
                    p.kill()
                raise
        if not data:
            raise ValueError('Unavailable proof')
        if key == 'audit':
            return json.loads(data)
        digest = base64.b32encode(bytes([1, 85, 18, 32])+sha256(data).digest()).decode().lower().rstrip('=')
        if 'b'+digest != key:
            raise ValueError('Wrong proof')
        self.reads += 1
        return data

    async def close(self):
        self.process.stdin.close()
        try:
            await asyncio.wait_for(self.process.wait(), 15)
        except TimeoutError:
            self.process.kill()
            await self.process.wait()
        if self.process.returncode:
            raise RuntimeError('Helia stopped unexpectedly')
