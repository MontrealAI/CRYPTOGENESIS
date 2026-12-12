"""Recompute deterministic TEST schedules on synthetic registry commitments, with zero operators."""
from collections import Counter
from pathlib import Path
import sys

from cryptogenesis import codec, validator_registry as vr
from qualification import committee_rotation_campaign as c, federation_schedule as schedule
from qualification.validation_transcendence import require

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pool_bench import (BASE, GROUPS, SEEDS, SINGLES, SIZES, WHEEL, Screen, encode, entropy, pin,
                        verify_install, digest)

GRID = sorted(set([(n, m) for m in SIZES for n in (1, 2, 4, 8)] + GROUPS + SINGLES))


def simulate(spec, seed, slot):
    roles = spec.roles(slot)
    registry = vr.ValidatorRegistry()
    for role in roles:
        fields = {k: codec.digest("offline-fixture", [k, role]) for k in vr.MEMBER_FIELDS[1:]}
        registry = registry.add(dict(role=role, **fields))
    summary = registry.summary
    chain = codec.digest("offline-chain", [spec.pools, spec.members, slot, summary])
    policy = codec.digest("offline-policy", [4, 5, 4, 5, c.election.COVERAGE_RULE])
    previous, parent = sorted(roles[:spec.founders]), chain
    plan = dict(eligible=sorted(roles), chain_id=chain, last_epoch=spec.epochs, disjoint_required=True,
                disjoint=True, rotations=[], missing=[])
    pending, performed, proof_bytes = (), Counter(), 0
    full_epoch = None
    for epoch in range(1, spec.epochs+1):
        size = c.draw_size(epoch, spec.committee, spec.founders, spec.first_draw)
        blocked = vr.outgoing_ordinals(summary, roles, previous) if epoch == 2 else ()
        args = dict(chain_id=chain, epoch=epoch, policy=policy, parent=parent,
                    seed=entropy(seed, slot, epoch), excluded=blocked, priority=pending)
        ranks = vr.committee_ordinals(summary, size, **args)
        proofs = [registry.prove(i) for i in ranks]
        members = vr.verify_committee(summary, proofs, size=size, minimum_domains=4, **args)
        proof_bytes += len(codec.canonical(proofs))
        incoming = sorted(m["role"] for m in members)
        if epoch == 2:
            info = dict(selection_epoch=epoch, committee_size=size, registry=summary,
                        parent=parent, policy=policy, seed=args["seed"])
            plan["standby_draw"] = dict(entropy=info, excluded=list(blocked), ranks=list(ranks))
            pending = tuple(range(spec.members))
        pending = tuple(j for j in pending if j not in ranks)
        if epoch >= 3:
            performed.update(previous * 2)
            if full_epoch is None and len(performed) == spec.members:
                full_epoch = epoch
        plan["rotations"].append(dict(epoch=epoch, outgoing=previous, incoming=incoming))
        parent = codec.digest("offline-rotation", [parent, epoch, list(ranks)])
        previous = incoming
    require(schedule.check_draw(spec, slot, plan) == (spec.members, True)
            and performed.total() == spec.count and set(performed) == set(roles), "incomplete draw")
    return dict(slot=slot, schedule_sha256=pin(plan), duties=performed.total(), covered=len(performed),
                first_full_duty_epoch=full_epoch, min_duties=min(performed.values()),
                max_duties=max(performed.values()), encoded_rank_proof_bytes=proof_bytes)


def screen():
    for n, m in GRID:
        for seed in SEEDS:
            spec = Screen(n, m, 160)
            rows = [simulate(spec, seed, slot) for slot in range(n)]
            yield dict(pools=n, members=m, seed=seed, duty_heights=316, slots=rows, rankable=False)


if __name__ == "__main__":
    import os
    wheel, target = map(Path, sys.argv[1:])
    verify_install(wheel, Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"]))
    with target.open("xb") as out:
        out.write(encode(dict(scope="synthetic TEST schedules", operator_starts=0, live_credit=0,
                              base=BASE, wheel=WHEEL, source=digest(__file__), grid=GRID, seeds=SEEDS)) + b"\n")
        for row in screen():
            out.write(encode(row)+b"\n")
            out.flush()
