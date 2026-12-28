"""Local, read-only, future-only subscription transport for the serial TEST lab."""
from contextlib import contextmanager
from secrets import token_urlsafe
from threading import Event, Thread

from websockets.exceptions import ConnectionClosed
from websockets.sync.server import serve

from cryptogenesis.codec import canonical, loads
from sovereign_compute import prague_rpc as rpc


@contextmanager
def subscriptions(index):
    route = '/' + token_urlsafe(24)
    stop = Event()

    def handle(ws):
        if ws.request.path != route:
            ws.close(1008)
            return
        active = {}
        counter = 0

        def send(message):
            ws.send(canonical(message).decode('ascii'))

        try:
            while not stop.is_set():
                # published advances only after all receipt, event and block data are indexed.
                height = index.published
                for key, (criteria, cursor) in list(active.items()):
                    for h in range(cursor, height+1):
                        if criteria is None:
                            results = [index.blocks[h]]
                        else:
                            results = index.events.get_logs([dict(criteria, blockHash=index.blocks[h]['hash'])], h)
                        for result in results:
                            send(dict(jsonrpc='2.0', method='eth_subscription',
                                      params=dict(subscription=key, result=result)))
                    active[key] = criteria, height+1
                try:
                    raw = ws.recv(timeout=0.1)
                except TimeoutError:
                    continue
                rid = None
                try:
                    req = loads(raw)
                    if (type(req) is not dict or set(req) != {'jsonrpc','method','params','id'}
                            or req['jsonrpc'] != '2.0' or type(req['id']) not in (int,str)
                            or type(req['params']) is not list):
                        raise rpc.RpcError(-32600, 'Invalid request')
                    rid, params = req['id'], req['params']
                    if req['method'] == 'eth_unsubscribe':
                        if len(params) != 1 or type(params[0]) is not str:
                            raise rpc.RpcError(-32602, 'Specify one subscription')
                        value = active.pop(params[0], None) is not None
                    elif req['method'] == 'eth_subscribe':
                        if len(active) >= 16:
                            raise rpc.RpcError(-32005, 'Subscription limit reached')
                        if params == ['newHeads']:
                            criteria = None
                        elif len(params) in (1,2) and params[0] == 'logs':
                            criteria = params[1] if len(params) == 2 else {}
                            if type(criteria) is not dict or set(criteria) - {'address','topics'}:
                                raise rpc.RpcError(-32602, 'Only address and topics are supported')
                            index.events.get_logs([criteria], index.published)
                        else:
                            raise rpc.RpcError(-32602, 'Choose newHeads or logs')
                        counter += 1
                        value = hex(counter)
                        active[value] = criteria, index.published+1
                    else:
                        raise rpc.RpcError(-32601, 'Subscriptions only')
                    send(dict(jsonrpc='2.0', id=rid, result=value))
                except rpc.RpcError as exc:
                    send(rpc.error_response(rid, exc))
                except ValueError:
                    send(rpc.error_response(None, rpc.RpcError(-32700, 'Parse error')))
        except ConnectionClosed:
            pass

    with serve(handle, '127.0.0.1', 0, origins=[None], compression=None, max_size=rpc.MAX_REQUEST,
               close_timeout=1) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f'ws://127.0.0.1:{server.socket.getsockname()[1]}{route}'
        finally:
            stop.set()
            server.shutdown()
            thread.join()
