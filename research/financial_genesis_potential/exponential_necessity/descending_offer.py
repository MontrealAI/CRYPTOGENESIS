"""ENS-inspired VOLUNTARY prospective invitation schedule; isolated synthetic TEST only.
A cap is not a price, a bid, or financial authorization.
"""
from prospective_policy import atom_floor
from dataclasses import dataclass
@dataclass(frozen=True)
class Bid:
    id:str
    atoms:int
    lower:int      # guaranteed conservative surplus, invented TEST points
    upper:int      # optimistic bound
    cash_need:int  # separate already-settled external service funding (points)
    opt_in:bool    # opt-in to scheduled invitation, distinct from ordinary consent
    consent:bool

def direct(book, cash, balance_atoms, review, outside_complete):
    # All quotes and no-issuance alternatives compared, no invented inferred price.
    if not review or not outside_complete:return None
    if any(type(b.atoms) is not int or b.atoms<0 or b.lower>b.upper or b.cash_need<0 for b in book):raise ValueError("bad bid")
    free=[b for b in book if b.consent and b.atoms==0]
    if not free:raise ValueError("decline comparison missing")
    outside=max(b.upper for b in free)
    feasible=[b for b in book if b.consent and b.cash_need<=cash and b.atoms<=balance_atoms]
    if not feasible:return None
    winner=min(feasible,key=lambda b:(-b.lower,b.atoms,b.id))
    # A zero-issuance comparator remains allowed ordinarily; new issuance requires strict improvement.
    if winner.atoms and winner.lower<=outside:
        fundable_free=[b for b in feasible if b.atoms==0]
        return min(fundable_free,key=lambda b:(-b.lower,b.id)) if fundable_free else None
    return winner

def invitation(book, *,r0,p,h,progress_verified,optional,secured_cash,room,review,complete,override=False):
    """Return a candidate only, never execute. If scheduled invitation cannot match complete
    ordinary comparison, a fresh independently supported and expressly approved
    ordinary reapproval may permit baseline procurement. No implicit override.
    """
    baseline=direct(book,secured_cash,room,review,complete)
    if baseline is None:return ("hold",None,None)
    if not baseline.atoms:return ("ordinary-zero-issue",baseline,None)
    if not optional:return ("ordinary-nonoptional",baseline,None)
    if not progress_verified:
        return ("ordinary-reapproved",baseline,None) if override else ("no-verified-progress",None,None)
    cap=atom_floor(r0,p,h)
    if baseline.opt_in and baseline.atoms<=cap:
        return ("voluntary-invitation",baseline,cap)
    # Never substitute a lower-quality filtered bid. No automatic fallback.
    if override:return ("ordinary-reapproved",baseline,cap)
    return ("await-or-decline",None,cap)
