"""Read-only R3.18 observer transport. Requires the exact #439 research runtime.

A caller supplies an authenticated topology and a separately authenticated
chain checkpoint. No endpoint chooses the trusted target, roster or origins.
"""
from hashlib import sha256
from pathlib import Path

from cryptogenesis import codec
from cryptogenesis.peer_tls import PeerClient, read_topology
from qualification.chained_peer import verify_seal
from committee_packet_delta import digest
from committee_packet_shared_cache import SharedChannelReceiver
from committee_peer_outcome_receiver import OutcomePeerReceiver
from committee_shared_outcome_session import SharedOutcomeSession
from transport_lab import BoundStore


class SecureChannel(SharedChannelReceiver):
    """Carry the exact #439 manifests over native pinned mTLS.

    The native HTTP path grammar does not accept comma-separated lists.
    Fetch each missing digest separately. The delta decoder still checks
    each digest and length and commits only a complete snapshot.
    """
    def __init__(self, pool, client):
        super().__init__(pool)
        self.client = client

    def pull(self, endpoint, *, skip_unchanged=False):
        def get(path):
            self.requests += 1
            self.request_target_bytes += len(path)
            value = self.client.fetch(endpoint, path)
            if value is None:
                raise ValueError('TRANSPORT_UNAVAILABLE')
            raw = codec.canonical(value)
            self.body_bytes += len(raw)
            return raw

        def group(path, expected):
            prefix, sep, suffix = path.partition('/packet-delta/')
            ids = suffix.split(',')
            if not sep or not prefix.startswith('/channels/') or not all(map(digest, ids)):
                raise ValueError('BAD_TARGET')
            raw = b'[' + b','.join(get('/packet/' + key) for key in ids) + b']'
            if len(raw) != expected:
                raise ValueError('INCOMPLETE')
            return raw

        try:
            raw = get('/channels-index')
            if skip_unchanged and raw == self.last_complete:
                self.unchanged_polls += 1
                return []
            packets = self.read(raw, group)
            self.last_complete = raw
            return packets
        except (ValueError, KeyError, TypeError):
            return []


class ReadOnlySession(SharedOutcomeSession):
    """One session per independently authenticated topology generation."""
    def __init__(self, credentials, topology_file, topology_pin, origin):
        super().__init__()
        self.origin = origin
        self.directory = read_topology(Path(topology_file), topology_pin, origin)
        self.client = PeerClient(credentials)

    def poll(self, peer, endpoint, port):
        # The parent also supports a lab-only plaintext transport. Never
        # make it an alternate public route through this adapter.
        raise ValueError('PINNED_ROLE_REQUIRED')

    def observe(self, peer, role):
        if peer.store.validator is not None or peer.keys is not None:
            raise ValueError('OBSERVER_ONLY')
        if peer.rules.anchor['chain_id'] != self.origin:
            raise ValueError('WRONG_ORIGIN')
        endpoint = self.directory.endpoints[role]
        self.bind(peer)
        if endpoint not in self.endpoints:
            receiver = OutcomePeerReceiver(peer)
            receiver.approved = self.approved
            receiver.receiver = SecureChannel(self.approved, self.client)
            self.endpoints[endpoint] = receiver
        return super().poll(peer, endpoint, endpoint)


def reconstruct(session, bound, checkpoint, destination):
    """Cold reconstruction only. The caller owns a new private staging path.

    Stop with partial evidence on disagreement. Never publish the staged
    store as verified until the final exact tip and state root both match.
    No handler, discovery announcement, transaction or wallet is started.
    """
    if (set(checkpoint) != {'origin', 'height', 'tip', 'state_root'} or
            checkpoint['origin'] != session.origin or bound['origin'] != session.origin or
            type(checkpoint['height']) is not int or checkpoint['height'] <= 0):
        raise ValueError('BAD_TARGET')
    destination = Path(destination)
    destination.mkdir(mode=0o700, exist_ok=False)
    store = BoundStore(destination / 'observer', bound)
    evidence = []
    try:
        if store.validator is not None or store.keys is not None:
            raise ValueError('NOT_AN_OBSERVER')
        for height in range(1, checkpoint['height'] + 1):
            misses = []
            for role, endpoint in session.directory.endpoints.items():
                seal = session.client.fetch(endpoint, '/certified/' + str(height))
                if type(seal) is not dict:
                    misses.append([role, 'unavailable'])
                    continue
                try:
                    verified = verify_seal(store.ledger, seal)
                except (KeyError, TypeError, ValueError):
                    misses.append([role, 'not_verified'])
                    continue
                if verified.height != height:
                    raise ValueError('UNEXPECTED_HEIGHT')
                raw = codec.canonical(seal)
                with (destination / f'seal-{height}.json').open('xb') as out:
                    out.write(raw)
                store.commit(seal['native_block'])
                if (store.ledger.tip != verified.tip or
                        store.ledger.state_commitment() != verified.state_commitment()):
                    raise ValueError('STORE_DIVERGENCE')
                evidence.append(dict(height=height, source=role, skipped=misses,
                                     seal_sha256=sha256(raw).hexdigest()))
                break
            else:
                raise ValueError('NO_VERIFIED_SUCCESSOR')
        ledger = store.ledger
        if (ledger.tip != checkpoint['tip'] or ledger.state_commitment() != checkpoint['state_root']
                or ledger.height != checkpoint['height'] or ledger.chain_id != session.origin):
            raise ValueError('CHECKPOINT_CONFLICT')
        return evidence
    finally:
        store.close()
