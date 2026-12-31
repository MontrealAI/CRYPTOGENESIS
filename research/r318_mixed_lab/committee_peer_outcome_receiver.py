"""Research peer receiver: observe native receive without changing authorization.
Only retry after a successful exact unchanged manifest observation; failed
transport and changed/absent snapshot are never treated as unchanged.
"""
from contextlib import contextmanager
from cryptogenesis import codec
from committee_framed_transport import hashof
from committee_packet_shared_cache import SharedChannelReceiver
from committee_packet_pending_dispatch import PendingDispatch
from committee_packet_structural_rejection import context_token
from committee_verifier_outcome import ObservedCrypto

class PeerObservedCrypto(ObservedCrypto):
    @contextmanager
    def observe_native(self):
        marker=[False]
        key=self._observation.set(marker)
        try:yield marker
        finally:self._observation.reset(key)

class OutcomePeerReceiver:
    def __init__(self,peer,*,enable_pending=True):
        self.enable_pending=enable_pending
        self.reset(peer)

    def reset(self,peer):
        self.peer=peer
        self.context=context_token(peer.rules)
        self.approved={}
        self.receiver=SharedChannelReceiver(self.approved)
        self.pending=PendingDispatch()
        self.records=[]

    def dispatch(self,packet):
        # The original native Peer.receive performs all authority decisions.
        # A hash alone is never admission. Exact native inbox equality is.
        backend=self.peer.rules.ledger.crypto
        if not isinstance(backend,PeerObservedCrypto):
            raise ValueError('research observation unavailable')
        with backend.observe_native() as marker:
            self.peer.receive(packet)
        try:accepted=self.peer.inbox.get(self.peer.index(packet))==packet
        except (ValueError,KeyError,TypeError):accepted=False
        raw=codec.canonical(packet);h=hashof(raw)
        if accepted:self.approved.setdefault(h,raw)
        if self.enable_pending:
            if not accepted and marker[0]:
                self.pending.retain_retryable(self.context,packet,explicit_backend_interruption=True)
            else:self.pending.resolved(self.context,packet)
        self.records.append((h,accepted,marker[0]))

    def poll(self,port):
        # A new Peer, even with an equivalent anchor, requires fresh transport
        # and native admission; never transfer pending authority across objects.
        if context_token(self.peer.rules)!=self.context:
            self.reset(self.peer)
        prior=self.receiver.last_complete;unchanged=self.receiver.unchanged_polls
        out=self.receiver.pull(port,skip_unchanged=True)
        observed_unchanged=self.receiver.unchanged_polls==unchanged+1
        complete=self.receiver.last_complete
        if complete is not None and complete!=prior:
            if self.enable_pending:self.pending.bind(self.context,complete,out)
            for packet in out:self.dispatch(packet)
        elif observed_unchanged and self.enable_pending:
            for packet in self.pending.retry(self.context,complete):self.dispatch(packet)
        # A failed or incomplete transport poll changes neither snapshot nor
        # unchanged counter. Do not redispatch on the stale snapshot.
        return observed_unchanged
