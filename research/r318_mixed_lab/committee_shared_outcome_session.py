"""One native Peer object owns shared admitted bytes; each endpoint owns retry state.

Research adapter, never transfers votes or authority across peer replacements or
authenticated contexts. No pruning of admitted bytes within this native height.
"""
from committee_peer_outcome_receiver import OutcomePeerReceiver
from committee_packet_shared_cache import SharedChannelReceiver
from committee_packet_cache_reclaim import compact_authorized_pool,retained_bytes
from committee_packet_structural_rejection import context_token

class SharedOutcomeSession:
    def __init__(self,*,share=True):
        self.share=share
        self.peer=None
        self.context=None
        self.approved={}
        self.endpoints={}
        self.generations=0
        self.interned=0

    def bind(self,peer):
        token=context_token(peer.rules)
        if peer is not self.peer or token!=self.context:
            # Discard all endpoint snapshots, pending data and approved bytes
            # atomically as one local session transition, even for same anchor.
            self.peer=peer;self.context=token
            self.approved={};self.endpoints={}
            self.generations+=1

    def poll(self,peer,endpoint,port):
        self.bind(peer)
        r=self.endpoints.get(endpoint)
        if r is None:
            r=OutcomePeerReceiver(peer)
            if self.share:
                r.approved=self.approved
                r.receiver=SharedChannelReceiver(self.approved)
            self.endpoints[endpoint]=r
        unchanged=r.poll(port)
        if self.share:
            self.interned+=compact_authorized_pool(self.approved,
                [v.receiver for v in self.endpoints.values()],
                reclaim_unreferenced=False)
        return unchanged

    def raw_bytes(self):
        # Exact byte-array identity accounting only, not Python RSS.
        if self.share:
            return retained_bytes(self.approved,[v.receiver for v in self.endpoints.values()])['unique_raw_bytes']
        return sum(retained_bytes(r.approved,[r.receiver])['unique_raw_bytes']
                   for r in self.endpoints.values())
