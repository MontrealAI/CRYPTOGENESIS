# A sponsor commits only the task and authenticated inputs before the work.
mission_dispatch=dispatch
def dispatch(op,*args):
    if op=='mission_spec' and isinstance(actor,Stream) and actor.ready and actor.keys is None:
        root,=args
        return dual('join-check-spec-1',dict(chain=actor.current.chain_id,root=root,tip=actor.current.tip,
            task="reconcile visitor grants, transfers and all ledger fees through the pinned tip"))
    return mission_dispatch(op,*args)
