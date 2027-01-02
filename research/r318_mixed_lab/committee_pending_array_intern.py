"""Exact reference interning of complete snapshot and pending retry raw arrays.

No admission, eviction, rejection memo or wire change. Current snapshots
contain transport bytes (including native-refused objects), not authority.
Only reuse an equal immutable byte object in the very same complete
endpoint snapshot; only existing native-admitted bytes enter the shared pool.
"""
from committee_framed_transport import need
from committee_shared_outcome_session import SharedOutcomeSession

def retained_session_arrays(session):
    arrays=[]
    for r in session.endpoints.values():
        arrays.extend(r.approved.values())
        for c in r.receiver.channels.values():arrays.extend(c.raw.values())
        arrays.extend(r.pending.current.values())
        arrays.extend(r.pending.pending.values())
        if r.pending.snapshot is not None:arrays.append(r.pending.snapshot)
        if r.receiver.last_complete is not None:arrays.append(r.receiver.last_complete)
    unique={id(b):b for b in arrays}
    return dict(references=len(arrays),unique_arrays=len(unique),
                bytes=sum(map(len,unique.values())))

def intern_pending(r):
    pending=r.pending
    # A complete, context-bound snapshot is the only authority for retry
    # retention; absent or failed observations do not synthesize a snapshot.
    if pending.snapshot is None:return 0
    need(pending.context==r.context and pending.snapshot==r.receiver.last_complete,
         'PENDING_SNAPSHOT_CONTEXT')
    current={}
    for c in r.receiver.channels.values():
        for h,b in c.raw.items():
            need(h not in current or current[h]==b,'CONFLICTING_TRANSPORT_BYTES')
            current[h]=b
    need(set(current)==set(pending.current),'CURRENT_MEMBERSHIP_CHANGED')
    need(all(current[h]==b for h,b in pending.current.items()),'CURRENT_BYTES_CHANGED')
    need(all(current.get(h)==b for h,b in pending.pending.items()),'PENDING_BYTES_CHANGED')
    replacements=sum(b is not current[h] for h,b in pending.current.items())
    replacements+=sum(b is not current[h] for h,b in pending.pending.items())
    # The mappings contain exact same members/bytes after interning.
    pending.current={h:current[h] for h in pending.current}
    pending.pending={h:pending.current[h] for h in pending.pending}
    return replacements

class PendingInternSession(SharedOutcomeSession):
    def __init__(self,*,intern=True):
        super().__init__(share=True)
        self.intern_pending_arrays=intern
        self.pending_replacements=0;self.peak_raw_bytes=0
        self.observations=[]
    def bind(self,peer):
        before=self.generations
        super().bind(peer)
        if self.generations!=before:
            self.pending_replacements=0;self.peak_raw_bytes=0;self.observations=[]
    def poll(self,peer,endpoint,port):
        unchanged=super().poll(peer,endpoint,port)
        if self.intern_pending_arrays:
            for r in self.endpoints.values():self.pending_replacements+=intern_pending(r)
        measure=retained_session_arrays(self)
        self.peak_raw_bytes=max(self.peak_raw_bytes,measure['bytes'])
        self.observations.append(dict(endpoint=endpoint,unchanged=unchanged,
            retained=measure))
        return unchanged
