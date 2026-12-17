"""Start the single private admission point inside the released loopback boundary."""
import sys
from pathlib import Path
from aiohttp import web
import relay

kit, spool, run = map(Path, sys.argv[1:])
live = kit/'repo/research/genesis_test/join/native/multiuser/live'
sys.path[:0] = [str(live), str(live/'continuous'), str(kit/'repo')]
from gateway import gateway, sha
from ingress import configure

room = (spool/'room').read_text().strip()
root = Path(__file__).resolve().parent
app = gateway(root/'web', spool, relay.ORIGIN, expected_room=room)
relay.install(app, spool, room, {})


@web.middleware
async def directory(req, handler):
    if req.method == 'GET' and req.path in ('/trust.json', '/routes.json'):
        return web.Response(body=(run/req.path[1:]).read_bytes(), content_type='application/json')
    return await handler(req)


app.middlewares.insert(1, directory)
web.run_app(app, host='127.0.0.1', port=8765, access_log=None,
            ssl_context=configure(spool/'tls/test.pem', spool/'tls/test.key'))
