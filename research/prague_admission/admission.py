"""Optional developer TEST adapter. A response to a GET is never finality."""
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet import write_json
from time import monotonic, sleep
from urllib.parse import urlsplit


class Readback:
    """Keep the original local gateway and admit one already signed envelope at most once."""

    def __init__(self, gateway, ledger, folder, *, drop_reply=False):
        parsed = urlsplit(gateway.origin)
        if (parsed.scheme != 'http' or parsed.netloc != f'127.0.0.1:{parsed.port}'
                or not parsed.port or parsed.path or parsed.query or parsed.fragment):
            raise ValueError('use the existing disposable loopback gateway')
        self.gateway, self.ledger = gateway, ledger
        self.origin = gateway.origin
        self.folder = folder
        self.folder.mkdir(mode=0o700)  # never attach to a previous run
        self.drop_reply = drop_reply
        self.events = []
        self.pending = None

    def receipt(self, identity):
        return self.gateway.receipt(identity)

    def submit(self, envelope):
        identity = transaction_id(envelope)
        if self.pending is not None or any(e['id'] == identity for e in self.events):
            raise ValueError('reconcile existing envelope before proceeding')
        chain = self.ledger()
        before = (chain.chain_id, chain.height, chain.tip)
        self.pending = identity
        body = envelope['body']
        attempt = dict(id=identity, chain_id=before[0], height=before[1], tip=before[2],
                       actor=body['actor'], nonce=body['nonce'])
        position = str(len(self.events))
        write_json(self.folder / (position + '.before.json'), attempt)
        event = dict(id=identity, lookups=0, forced_drop=False, admission='unknown')
        self.events.append(event)
        try:
            row = self.gateway.submit(envelope)
            if self.drop_reply:
                event['forced_drop'] = True
                self.drop_reply = False
                raise OSError('local lost-response rehearsal')
        except (ValueError, OSError):
            # No second POST, signature, relay, retry of a business operation or fee change.
            deadline = monotonic() + 30
            while True:
                event['lookups'] += 1
                try:
                    row = self.receipt(identity)
                    break
                except (ValueError, OSError):
                    if monotonic() >= deadline or event['lookups'] >= 6:
                        raise ValueError('admission unknown, retain the signed ID') from None
                    sleep(min(2, 0.25 * 2 ** event['lookups']))
        after = self.ledger()
        if (before != (after.chain_id, after.height, after.tip)
                or type(row) is not dict
                or row != dict(id=identity, state='queued', admitted_height=before[1],
                               included_height=None, included_block=None)
                or type(row['admitted_height']) is not int):
            raise ValueError('admission unknown, check retained history')
        event['admission'] = 'queued'
        write_json(self.folder / (position + '.queued.json'), event)
        self.pending = None
        return row
