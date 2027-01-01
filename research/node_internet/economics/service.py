"""Finite accounting example. Trust decisions are inputs, never authorizations."""
from dataclasses import dataclass


def amount(x):
    if type(x) is not int or x < 0:
        raise ValueError("expected nonnegative integer")
    return x


@dataclass(frozen=True)
class Duty:
    archive: str
    receipt: str
    epoch: int
    copy: int
    fee: int
    appeal: int
    restoration: int

    @property
    def key(self):
        # An extra receipt on the same archive doesn't establish a new copy.
        return self.archive, self.epoch, self.copy


class Coverage:
    """A preapproved plan for independent archive retrieval. No payout function."""

    def __init__(self, budget, duties):
        self.opening = self.free = amount(budget)
        self.plan, self.active, self.earned = {}, set(), {}
        self.evidence, self.domains, self.operators = set(), set(), set()
        for d in duties:
            if (d.key in self.plan or not all(type(s) is str and s for s in (d.archive, d.receipt))
                    or not amount(d.fee) or not amount(d.appeal) or not amount(d.restoration)):
                raise ValueError("duplicate or unpriced")
            amount(d.epoch)
            amount(d.copy)
            self.plan[d.key] = d

    def reserve(self, key):
        if key not in self.plan or key in self.active:
            return "not_new"
        d = self.plan[key]
        need = d.fee + d.appeal + d.restoration
        if self.free < need:
            return "underfunded"
        self.free -= need
        self.active.add(key)
        return "reserved"

    def examine(self, key, receipt, challenge, operator, domain, reviewer, validated):
        """All labels canonicalized upstream. One independent receipt per accepted copy."""
        if key not in self.active or key in self.earned:
            return "no_open_duty"
        d = self.plan[key]
        if not all(type(s) is str and s for s in (challenge, operator, domain, reviewer)):
            return "unresolved"
        if validated is not True or receipt != d.receipt or reviewer == operator:
            return "unresolved"
        scope = (d.archive, d.epoch)
        if (challenge in self.evidence or (scope, domain) in self.domains
                or (scope, operator) in self.operators):
            return "reused_evidence_or_control"
        self.evidence.add(challenge)
        self.domains.add((scope, domain))
        self.operators.add((scope, operator))
        self.earned[key] = operator
        return "earned"

    def statement(self):
        ret = dict(free=self.free, earned=sum(self.plan[k].fee for k in self.earned),
                   unresolved=sum(self.plan[k].fee for k in self.active-self.earned.keys()),
                   appeal=sum(self.plan[k].appeal for k in self.active),
                   restoration=sum(self.plan[k].restoration for k in self.active))
        if sum(ret.values()) != self.opening:
            raise ArithmeticError("unbalanced")
        return dict(balances=ret, needed_copies=len(self.plan),
                    reserved=len(self.active), verified=len(self.earned))


def example():
    duties = [Duty("object", "receipt", epoch, slot, 10, 3, 7)
              for epoch, slot in [(1, 1), (1, 2), (1, 3), (2, 1)]]
    c = Coverage(70, duties)
    k = [d.key for d in duties]
    decisions = [c.reserve(key) for key in k]
    for index, receipt, challenge, operator, host, valid in [
            (0, "receipt", "a", "A", "north", True),
            (0, "receipt", "b", "alias", "east", True),
            (1, "receipt", "a", "B", "south", True),
            (1, "receipt", "c", "B", "north", True),
            (1, "receipt", "d", "B", "south", True),
            (2, "new", "e", "C", "west", True),
            (2, "receipt", "f", "C", "west", None)]:
        decisions.append(c.examine(k[index], receipt, challenge, operator, host, "R", valid))
    return dict(opening=c.opening, decisions=decisions, **c.statement())
