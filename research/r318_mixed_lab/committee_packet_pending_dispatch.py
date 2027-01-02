"""Exact pending admission retries on explicit backend-interruption evidence.

Research component only. The caller must bind one authenticated native context
and the complete, successfully reconstructed endpoint snapshot. The caller
retains native authority and reports an explicit retryable verifier failure;
a generic cryptographic refusal is never enough to populate pending.
No timer, arbitrary retry cap, vote, signer, or wire change.
"""
from hashlib import sha256
from cryptogenesis import codec

class PendingDispatch:
    def __init__(self):
        self.context=None;self.snapshot=None;self.current={};self.pending={}
    def bind(self,context,snapshot,packets):
        # Only call after exact complete transport snapshot reconstruction.
        if context!=self.context:
            self.pending.clear();self.context=context
        raw=(codec.canonical(p) for p in packets)
        self.current={sha256(b).hexdigest():b for b in raw}
        self.snapshot=bytes(snapshot)
        self.pending={h:b for h,b in self.pending.items() if self.current.get(h)==b}
    def retain_retryable(self,context,packet,*,explicit_backend_interruption):
        if not explicit_backend_interruption or context!=self.context:return False
        b=codec.canonical(packet);h=sha256(b).hexdigest()
        if self.current.get(h)!=b:return False
        self.pending[h]=self.current[h];return True
    def retry(self,context,snapshot):
        if context!=self.context or bytes(snapshot)!=self.snapshot:return []
        return [codec.loads(b) for b in self.pending.values()]
    def resolved(self,context,packet):
        if context==self.context:
            b=codec.canonical(packet);h=sha256(b).hexdigest()
            if self.pending.get(h)==b:del self.pending[h]
