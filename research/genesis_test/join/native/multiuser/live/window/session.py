"""Use the existing controller with a one-shot pointer only for the viewing room."""
import argparse
import asyncio
import sys
from pathlib import Path
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import host


class Window(host.Link):
    async def start(self, pins, minutes):
        self.until = int((time.time()+60*minutes)*1000)
        data = dict(pins=pins, expiry=self.until, source='e555d866a85fbebf918fcf0761ec62bbf0dba388',
                    launch='pq-only-valueless-v1', rounds='standard-dual-pq-rounds-v2',
                    providers=[self.url], relays=[self.url], direct=False, ice=[],
                    purpose='pilot' if self.pilot else 'view')
        self.room = host.sha(host.raw(data))
        self.entries, self.history = [], {}
        await self.post('session', data)
        return self.url+'/#room/'+self.room

    async def tick(self, n=4, pending=None, closed=False):
        proof = self.folder/'retry.json'
        retry = host.json.loads(proof.read_bytes())['id'] if proof.exists() else None
        until = min(self.until, self.checkpoint_expiry, int(time.time()*1000)+1800000)
        await self.post('tick', dict(until=until, entries=self.entries, pending=pending,
                                     online=n, closed=closed, retry=retry))

    async def publish(self, record, label, out):
        await super().publish(record, label, out)
        if label == 'bootstrap' and not self.pilot:
            await self.post('standby', {})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ['kit', 'out', 'key']:
        parser.add_argument(name, type=Path)
    parser.add_argument('url')
    parser.add_argument('--preflight', action='store_true')
    args = parser.parse_args()
    if not args.url.startswith('https://') or args.url.endswith('/'):
        parser.error('HTTPS origin required')
    args.minutes, args.window, args.standby = 55, 20, False
    Window.pilot, Window.folder = args.preflight, args.out
    host.Link = Window
    asyncio.run(host.run(args))
