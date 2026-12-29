"""Check a proposed eligibility rule against isolated policies. No block is proposed."""
from dataclasses import replace
from cryptogenesis import codec, ledger as L, reserve_mandates as rm
from review import Context, assess, require


def exercise(chain, body, payment, policies, sign):
    st = chain.state
    accounts = st["accounts"]
    conditions = {}
    party = "ecosystem"
    current = st["founder_authority"][rm.FIELD][party]
    purpose = current["terms"]["purpose"]
    reviewers = {n: policies[n] for n in ("review1", "review2", "review3", "review4")}
    # These are hypothetical predecessor inputs, separate from the native
    # execution measured above. In particular the native chain already has G.
    draft = Context(chain.chain_id, chain.tip, chain.height + 1, 0, "unadopted-review",
                    codec.digest("disposable-instrument", ["parity", chain.chain_id]),
                    "B", False, True, 20, frozenset({("class-C-mandate", party, purpose),
                    ("mandated-debit", party, purpose)}), 300, policies["holder"], reviewers, {},
                    {"operator": policies["affected"]}, tuple(st["retired_families"]))
    ordinary = replace(draft, mode="G", retired=True, epoch=1, governors=st["governors"])

    def approve(ctx, action):
        members = {"consent/operator": "affected", "custody": party}
        if ctx.mode == "B":
            members["B"] = "holder"
        else:
            members.update({"G/" + n: n for n in sorted(ctx.governors)[:3]})
        if action == body:
            members["F"] = "holder"
            members.update({"R/" + n: n for n in list(reviewers)[:3]})
        return {name: sign(user, ctx.message(name, action)) for name, user in members.items()}

    def test(name, ctx, action, signed, error=None):
        try:
            result = assess(chain, ctx, action, current, st, signed)
        except L.LedgerError as exc:
            require(error is not None and error in str(exc), name + " " + str(exc))
            conditions[name] = "REFUSE"
            return
        require(error is None and result["governor_votes"] == (3 if ctx.mode == "G" else 0)
                and result["permissions"] == [] and result["exposure_atoms"] ==
                (300 if action == body else 59), "wrong scope " + name)
        conditions[name] = "COMPONENT_ONLY"

    def omit(sigs, *names):
        return {k: v for k, v in sigs.items() if k not in names}

    for ctx in (draft, ordinary):
        sigs, debit = approve(ctx, body), approve(ctx, payment)
        label = ctx.mode + " "
        test(label + "class C", ctx, body, sigs)
        test(label + "debit", ctx, payment, debit)
        test(label + "no custody", ctx, payment, omit(debit, "custody"), "capacity")
        test(label + "no F", ctx, body, omit(sigs, "F"), "capacity")
        test(label + "no affected consent", ctx, body, omit(sigs, "consent/operator"), "capacity")
        test(label + "insufficient review", ctx, body, omit(sigs, "R/review2"), "R quorum")
        test(label + "holder only", ctx, body, {"F": sigs["F"]}, "quorum")
        test(label + "agent as custodian", ctx, payment,
             {**debit, "custody": sign("agent", ctx.message("custody", payment))}, "signature")
        test(label + "wrong predecessor", replace(ctx, epoch=22), payment, debit, "signature")
        test(label + "reviewer conflict", replace(ctx, reviewers={**ctx.reviewers, "review1": policies["holder"]}),
             body, sigs, "key reuse")
        test(label + "authority unavailable", replace(ctx, active=False), payment, debit, "unavailable")
    sigs = approve(draft, body)
    test("F cannot imply B", draft, body, omit(sigs, "B"), "capacity")
    test("F message in B slot", draft, body, {**sigs, "B": sigs["F"]}, "signature")
    test("expired B", replace(draft, until=draft.height-1), body, sigs, "unavailable")
    test("insufficient aggregate budget", replace(draft, remaining=58), payment,
         approve(draft, payment), "budget")
    test("scope removed", replace(draft, scope=frozenset()), body, sigs, "scope")
    test("retired B", replace(draft, retired=True), body, sigs, "retired")
    test("quorum loss cannot revive B", replace(ordinary, governors={}), body, sigs, "G quorum")
    test("simultaneous office and G absence", ordinary, body, {}, "G quorum")
    test("B cannot amend", draft, {**body, "kind": "amend"}, sigs, "not a reserve debit")
    test("B cannot spend personal allocation", draft, {**payment, "actor": "founder"}, sigs,
         "not a reserve debit")
    test("wrong domain", draft, {**payment, "chain_id": "foreign"}, sigs, "wrong asset")
    require(st == chain.state and accounts == chain.state["accounts"], "component mutated state")
    return conditions
