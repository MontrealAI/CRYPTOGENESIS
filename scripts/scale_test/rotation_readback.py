"""Read the first rotation from an authenticated public TEST inventory, including failures.

No signer, network, deployment or qualification authority. A certificate and a
complete operator report are separate observations. Neither proves the duty window.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import sys
import sysconfig

from cryptogenesis import ledger, wallet, native_committee_handoff as committee
from qualification import proof_components
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exact_duty as duties
import exact_ladder as exact
import host_ladder
import ladder_index
from local_scale_evidence import RuntimeRows
import reader_recovery as registered
import timeout_evidence as timeout
from exact_ladder import require


def install(root):
    files = duties.read(root / "installed-files.json")
    base = Path(sysconfig.get_path("purelib"))
    require(len(files) == 922 and duties.fp(files) == host_ladder.INVENTORY
            and all(ladder_index.digest(base / name) == pin for name,pin in files),
            "wrong installed files")
    wheel, = root.glob("*.whl")
    require(ladder_index.digest(wheel) == host_ladder.WHEEL
            and ladder_index.digest(Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])) == host_ladder.PROVIDER
            and set(ledger.PQ_ONLY_ALGORITHMS) == duties.FAMILIES, "wrong TEST application or provider")


def observed(sample, target, roles, original):
    require(sample["height"] == target["height"] and sample["tip"] == target["tip"],
            "report for a different head")
    current = duties.workers(sample,dict(resulting=target["incoming"]),roles,original)
    return dict(ready_at_height=len(current),process_map_sha256=duties.fp(current),
                submission_to_retention_ms=sample["submission_to_retention_ms"])


def signed(parent, child, seal, motion):
    voters = timeout.inclusion(seal, child.tip)
    old = sorted(parent._state["validators"])
    new = sorted(child._state["validators"])
    require(dict(height=child.height,epoch=child._state[committee.FIELD]["selection_epoch"],
                 outgoing=old,incoming=new,tip=child.tip) == motion and
            parent.quorum == 2*len(old)//3+1 and
            all(parent.quorum <= len(set(voters[k])) == len(voters[k])
                and set(voters[k]) <= set(old) for k in ("prevote","precommit","application")),
            "different motion or ineligible votes")
    return dict(parent=parent.tip,quorum=parent.quorum,**voters)


def inspect(native, draw, n):
    motion = draw["rotations"][0]
    roles = draw["eligible"]
    h = motion["height"]
    chain = StandardNativeLedger(wallet.read_json(native/"genesis.json"))
    require(chain.committee_test and chain.chain_id == draw["chain_id"]
            and chain.genesis["native_asset"]["symbol"] == "TEST" and
            "financial_authority" not in chain.genesis, "unrelated monetary origin")
    result = dict(qualification_credit=False,expected=motion,certificate=None,
                  complete_report=None,timeout_observation=None)
    samples = iter(RuntimeRows(native/"local-runtime-samples.jsonl",n))
    original = None
    for i in range(1,h+1):
        entry = native/"seals"/f"{i:08}"
        if not entry.exists():
            require(not any(int(p.name)>i for p in (native/"seals").iterdir()),"gap in sealed prefix")
            break
        seal = proof_components.load(entry,"seal",proof_components.anchor(chain))["seal"]
        advanced = verify_certified(chain,seal)
        require(advanced.height == i, "height mismatch")
        sample = next(samples,None)
        if i == h:
            result["certificate"] = signed(chain, advanced, seal, motion)
            if sample is not None:
                require(original is not None,"missing parent runtime observation")
                result["complete_report"] = observed(sample, motion, roles, original)
        elif sample is not None:
            require(sample["height"] == i and sample["tip"] == advanced.tip,"unbound runtime sample")
            if i == h-1:
                original = duties.workers(sample,dict(resulting=motion["outgoing"]),roles,None)
        chain = advanced
    result.update(verified_through=chain.height,last_tip=chain.tip)
    # A timeout may have a separate, valid proposal-bound seal outside the
    # retained prefix. Never append it to that prefix or infer worker readiness.
    if chain.height == h-1 and (native/"adverse"/f"{h:08}"/"readback.json").is_file():
        data = timeout.replay(native,h)
        require(data["proposal"] == motion["tip"] and data["outgoing"] == motion["outgoing"]
                and data["motion_members"] == motion["incoming"],"different adverse rotation")
        result["timeout_observation"] = dict(certificate=data["certificate"],phase=data["phase"],
            reports=dict(Counter(v["phase"] for v in data["samples"].values())),
            signed_vote_records=sum(len(row["verified"]) for row in data["journals"].values()),
            incomplete=data["incomplete"])
    return result


def first_rotation(root, prev, draw):
    n = prev["n"]
    run = prev["run"]
    if n == 250:
        original = exact.recovery_basis()["adverse"]
        if run == exact.FIRST["run"]:
            require(all(prev[k] == v for k,v in exact.FIRST.items())
                    and prev["inventory_pin"] == original["inventory"]
                    and draw == "0efa285fad1f2d30cad27a07f21040c5497cc6445b30c66891c9155c4c0ad184",
                    "wrong historical failure")
        else:
            require(all(prev[k] == v for k,v in registered.BASE.items()) and draw == registered.DRAW,
                    "wrong 250 registration")
    else:
        exact.successor(n)
    require(prev["inventory_pin"] and ladder_index.index(root,prev["inventory_pin"]) == prev["inventory_pin"],
            "missing inventory")
    install(root)
    stage = root/f"stage-{n}"
    plan = duties.read(root/"host.json")
    require(ladder_index.digest(root/"host.json") == ladder_index.digest(stage/"stage-plan.json")
            == prev["host_pin"] and plan["host"]["run"] == run and
            (root/"source-tree.txt").read_text().split() == [prev["source"],prev["tree"]],
            "wrong host or producer")
    host_ladder.validate(plan,n,prev["source"],prev["tree"])
    if run != exact.FIRST["run"]:
        require(plan["schema"] == exact.SCHEMA,"wrong stage format")
    native = stage/"native"
    forecast,_ = duties.require_draw(native,exact.geometry(n),draw)
    return dict(inspect(native,forecast,n),run=run,source=prev["source"],draw_sha256=draw,
                inventory_sha256=prev["inventory_pin"],families=sorted(duties.FAMILIES))


if __name__ == "__main__":
    require(sys.flags.isolated and __debug__,"use installed isolated Python")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("public",type=Path)
    parser.add_argument("pins",type=Path,help="externally authenticated n,run,source,tree,host_pin,inventory_pin")
    parser.add_argument("--draw-sha256",required=True)
    a = parser.parse_args()
    print(json.dumps(first_rotation(a.public,duties.read(a.pins),a.draw_sha256),sort_keys=True,indent=2))
