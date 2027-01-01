"""Historical #439 v3, two TLS sources, one key-free observer, no new chain."""
import argparse
from base64 import b64decode
from contextlib import ExitStack
from dataclasses import asdict, replace
from hashlib import sha256
from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
import socket
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from types import SimpleNamespace
from unittest.mock import patch

from cryptogenesis import codec, wallet_sdk
from cryptogenesis.peer_tls import certificate_pin
from qualification.peer_tls_fixture import lab_transport, OBSERVER, UNLISTED
from qualification.round_transcript import _Rules
from committee_packet_channels import ChannelPeer, publish
from committee_peer_outcome_receiver import PeerObservedCrypto
from authenticated_sync import BoundStore, ReadOnlySession, reconstruct


def require(ok, condition):
    if not ok:
        raise ValueError(condition)


def pinned(source, pin):
    raw = source.read_bytes()
    require(sha256(raw).hexdigest() == pin, 'WRONG_EVIDENCE')
    return codec.loads(raw)


def reject(function):
    try:
        function()
    except ValueError:
        return True
    raise ValueError('UNEXPECTED_ACCEPTANCE')


class Archive(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        data = self.server.data.get(self.path)
        self.send_response(200 if data else 404)
        self.send_header('Content-Length', str(len(data or b'')))
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        if data:
            self.wfile.write(data)


def packets(values):
    index, channels = publish(values)
    return {'/channels-index': index, **{'/packet/' + k: v for items in channels.values()
                                         for k, v in items.items()}}


def compare(folder, base, stack):
    bound = pinned(folder/'bound.json', '6b108b73f2a7960ae35d39f46e1a6d204536821b5f9370f0f8c0c8eb6b66f706')
    info = pinned(folder/'summary.json', 'dbe0e2389be3300bce78146b3b45a7d7daeff7d71b9e60847aa1f852833dae5d')
    origin = info['origin']
    checkpoint = dict(origin=origin, height=4, tip=info['tip'], state_root=info['final_statuses'][0]['state_root'])
    require(len(info['final_statuses']) == 4 and all(s['state_root'] == checkpoint['state_root']
            and s['height'] == 4 and s['tip'] == info['tip'] for s in info['final_statuses']), 'TARGET')
    seals = {i: codec.loads((folder/f'seal-{i}.json').read_bytes()) for i in range(1, 5)}
    reservations = {}
    for role in ('east', 'west'):
        sock = stack.enter_context(socket.socket())
        sock.bind(('127.0.0.1', 0))
        reservations[role] = sock
    transport = lab_transport(base/'tls', {k: v.getsockname()[1] for k, v in reservations.items()})
    directory = {role: {k: v for k, v in asdict(endpoint).items() if k != 'alternate_pins'}
                 for role, endpoint in transport.endpoints.items()}
    top = base/'directory'
    creds = transport.credentials[OBSERVER]
    top.write_bytes(codec.canonical(dict(format='cryptogenesis.peer-topology.v1', chain_id=origin,
                                        peers=directory, observer_pins=[certificate_pin(creds.certificate)])))
    pin = sha256(top.read_bytes()).hexdigest()
    reject(lambda: ReadOnlySession(creds, top, '0'*64, origin))
    reject(lambda: ReadOnlySession(creds, top, pin, '0'*96+':'+'0'*96))
    session = ReadOnlySession(creds, top, pin, origin)
    timeouts = seals[1]['timeouts'][0]
    east = packets(timeouts[:1])
    west = packets(timeouts[1:])
    # One mirror has only an old certificate at H2 and no H4.
    for n in (1, 2, 3):
        east['/certified/'+str(n)] = codec.canonical(seals[1 if n == 2 else n])
    for n in (2, 4):
        west['/certified/'+str(n)] = codec.canonical(seals[n])
    for name, data in (('east', east), ('west', west)):
        server = transport.server(name, reservations[name], Archive)
        server.data = data
        stack.callback(server.server_close)
        stack.callback(server.shutdown)
        Thread(target=server.serve_forever, daemon=True).start()
    endpoint = session.directory.endpoints['east']
    require(session.client.fetch(replace(endpoint, pin='0'*64), '/channels-index') is None, 'BAD_PIN')
    require(transport.client(UNLISTED).fetch(endpoint, '/channels-index') is None, 'UNLISTED_CLIENT')
    backend = PeerObservedCrypto(binary='openssl')
    store = BoundStore(base/'original', bound, crypto=backend)
    stack.callback(store.close)
    dbpath = base/'round.sqlite'
    def open_peer():
        db = sqlite3.connect(dbpath, isolation_level=None)
        stack.callback(db.close)
        body = seals[1]['native_block']['body']
        rules = _Rules.from_certified_parent(store.ledger, [body])
        local = SimpleNamespace(max_packet_count=0, max_channel_count=0, max_packet_bytes=0)
        return ChannelPeer('v1', store, db, rules, [body], None, local, None)
    peer = open_peer()
    try:
        session.poll(peer, endpoint, endpoint)
    except ValueError as exc:
        require(str(exc) == 'PINNED_ROLE_REQUIRED', 'WRONG_REFUSAL')
    else:
        raise AssertionError('UNPINNED_PATH')
    sig = b64decode(timeouts[0]['signatures']['ml-dsa-65'], validate=True)
    original = subprocess.run
    interruptions = 0
    def inject(command, *args, **kwargs):
        nonlocal interruptions
        if '-verify' in command and '-sigfile' in command and interruptions < 2:
            if Path(command[command.index('-sigfile')+1]).read_bytes() == sig:
                interruptions += 1
                raise subprocess.TimeoutExpired(command, 1)
        return original(command, *args, **kwargs)
    with patch('subprocess.run', inject):
        session.observe(peer, 'east')
        require(not peer.inbox and not session.approved and interruptions == 1, 'FIRST_INTERRUPTION')
        session.observe(peer, 'west')
        require(len(peer.inbox) == 2 and not peer.quorum('timeout', 0), 'NO_QUORUM')
        raw = east.pop('/channels-index')
        require(not session.observe(peer, 'east') and interruptions == 1, 'FAILED_READ_RETRIED')
        east['/channels-index'] = raw
        require(session.observe(peer, 'east') and interruptions == 2 and len(peer.inbox) == 2, 'SECOND_INTERRUPTION')
        require(session.observe(peer, 'east') and len(peer.inbox) == 3, 'EXACT_RETRY')
    require(peer.inbox[peer.index(timeouts[0])] == timeouts[0], 'CHANGED_PACKET')
    west.update(packets(timeouts))
    session.observe(peer, 'west')
    hits = sum(r.receiver.shared_hits for r in session.endpoints.values())
    require(hits == 1 and len(peer.inbox) == len(session.approved) == 3, 'REUSE')
    peer._pace()
    require(peer.number == 1, 'ROUND')
    peer.db.close()
    peer = open_peer()
    session.bind(peer)
    require(not session.approved and not session.endpoints and peer.number == 1, 'REOPEN')
    require(sorted(map(codec.canonical, peer.timeout_quorums[0])) == sorted(map(codec.canonical, timeouts)),
            'TIMEOUT_PROOF')
    require(all(peer.db.execute('SELECT count(*) FROM '+t).fetchone()[0] == 0
                for t in ('votes', 'peer_outbox')), 'SIGNING')
    evidence = reconstruct(session, bound, checkpoint, base/'restored')
    require([e['source'] for e in evidence] == ['east', 'west', 'east', 'west']
            and evidence[1]['skipped'] == [['east', 'not_verified']]
            and evidence[3]['skipped'] == [['east', 'unavailable']], 'FAILOVER')
    cold = BoundStore(base/'restored'/'observer', bound)
    try:
        block = cold.block(4)
        require(block == seals[4]['native_block'] and cold.ledger.tip == info['tip'] and
                cold.ledger.state_commitment() == checkpoint['state_root'], 'COLD')
        tx = block['body']['transactions'][0]
        txid = wallet_sdk.transaction_id(tx)
        receipt = wallet_sdk.certify([cold.block(i) for i in range(1, 5)], txid)
        require(receipt['block_id'] == info['tip'] and receipt['height'] == 4, 'WALLET')
        before = cold.ledger.state_commitment()
        require(cold.commit(block)['already_committed'] and cold.ledger.state_commitment() == before,
                'DUPLICATE')
        supply = sum(a['balance'] for a in cold.ledger.state['accounts'].values())
        require(supply == 10**18 and tx['body']['payload'] == dict(amount=888, fee=9, to='outcomeagent'),
                'PAYMENT')
        return dict(scope='historical #439 v3, loopback mutual TLS, one host, no signing or operation',
                    origin=origin, tip=info['tip'], height=4, interruptions=interruptions,
                    unchanged_retry=True, shared_hits=hits, journal_reopened=True, native_votes_created=0,
                    wrong_pin_refused=True, wrong_chain_refused=True, unlisted_client_refused=True,
                    observed=evidence, duplicate_idempotent=True, supply_atoms=str(supply),
                    txid=txid, amount_atoms=888, fee_atoms=9, live=False, permission=False)
    finally:
        cold.close()


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('history', type=Path)
    with TemporaryDirectory() as temp, ExitStack() as stack:
        report = compare(p.parse_args().history, Path(temp), stack)
    print(json.dumps(report, indent=2))
