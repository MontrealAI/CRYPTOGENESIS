"""Signer-free preflight for exact native structural rejection; research only.

Do not memoize generic native cryptographic false: the existing backend returns
False for transient CryptoError/OSError too. Do not apply this to application
votes: their different native validation path is deliberately out of scope.
No packet fetch skipping, authorization, native state/votes, or protocol edits.
"""
from hashlib import sha256
from cryptogenesis import codec
from qualification.distributed_peer import FIELDS, ROUND_LIMIT, check_packet

class NeedsCrypto(Exception):
    """Reached the unchanged native authorization boundary."""

class StructuralRules:
    def __init__(self,rules):
        self.original=rules
        self.state=rules.state
        self.anchor=rules.anchor
        self.ledger=rules.ledger
        self.proposals=rules.proposals
        self.round_limit=getattr(rules,'round_limit',ROUND_LIMIT)
    def body(self,*a):
        return self.original.body(*a)
    def authorize_packet(self,*a):
        raise NeedsCrypto()

def context_token(rules):
    # Local process only, not a cross-version durable cache.
    return sha256(codec.canonical(dict(anchor=rules.anchor,proposals=list(rules.proposals),round_limit=getattr(rules,'round_limit',ROUND_LIMIT),fields={k:sorted(v) for k,v in sorted(FIELDS.items())}))).hexdigest()

def structural_result(rules,packet):
    if type(packet) is not dict or packet.get('kind')=='application':
        return 'unknown-native-path'
    try:
        check_packet(StructuralRules(rules),packet)
    except NeedsCrypto:
        return 'requires-native-cryptography'
    except (ValueError,TypeError,KeyError):
        return 'structurally-refused'
    return 'unknown-native-path'

class SnapshotStructuralMemo:
    """Exact structural refusals only; never persist or cross context.

    Stores metadata for actual previously observed full endpoint snapshots.
    Only retains currently referenced digests (no artificial count/time cap).
    The memo is not integrated into transport fetching, and a hit does not
    allow native approval of anything.
    """
    def __init__(self):
        self.context=None;self.entries={}
    def _context(self,rules):
        now=context_token(rules)
        if now!=self.context:self.context=now;self.entries.clear()
    def remember(self,rules,packet):
        self._context(rules)
        if structural_result(rules,packet)!='structurally-refused':return False
        raw=codec.canonical(packet)
        self.entries[sha256(raw).hexdigest()]=len(raw)
        return True
    def exact_hit(self,rules,packet):
        self._context(rules);raw=codec.canonical(packet)
        return self.entries.get(sha256(raw).hexdigest())==len(raw)
    def retain_current(self,rules,packets):
        self._context(rules)
        live={sha256(codec.canonical(p)).hexdigest() for p in packets}
        self.entries={h:n for h,n in self.entries.items() if h in live}
