"""Pinned HTTPS ingress rehearsal. The listener always stays on loopback."""
import argparse
import json
from pathlib import Path
import re
import ssl
from aiohttp import web
from gateway import check_origin,descriptor,gateway,sha


def configure(cert,key):
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version=ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert,key)
    return context


def pinned(client,spool,origin,room,helia=None,*,work_ui=False):
    check_origin(origin)
    if not re.fullmatch(r'[0-9a-f]{64}',room):
        raise ValueError('Fixed room digest required')
    name='work-client.json' if work_ui else 'client.json'
    manifest=json.loads((Path(__file__).parent/'evidence'/name).read_bytes())
    paths=list(client.rglob('*'))
    if (any(p.is_symlink() for p in paths)
            or {str(p.relative_to(client)):sha(p.read_bytes()) for p in paths if p.is_file()}!=manifest):
        raise ValueError('Unexpected participant build')
    app=gateway(client,spool,origin,expected_room=room)
    if helia is not None:
        from replica import add_replica
        add_replica(app,helia)
    return app


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    commands=parser.add_subparsers(dest='cmd',required=True)
    identify=commands.add_parser('identify')
    identify.add_argument('origin')
    identify.add_argument('pins',type=Path)
    start=commands.add_parser('serve')
    start.add_argument('origin')
    start.add_argument('room')
    for name in ('client','spool','cert','key'):
        start.add_argument(name,type=Path)
    start.add_argument('--port',type=int,default=8765)
    start.add_argument('--helia',type=int)
    start.add_argument('--work-ui',action='store_true')
    args=parser.parse_args()
    check_origin(args.origin)
    if args.cmd=='identify':
        print(sha(descriptor(json.loads(args.pins.read_bytes()),args.origin)))
    else:
        app=pinned(args.client,args.spool,args.origin,args.room,args.helia,work_ui=args.work_ui)
        web.run_app(app,host='127.0.0.1',port=args.port,access_log=None,
                    ssl_context=configure(args.cert,args.key))
