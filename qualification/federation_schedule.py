"""Full native TEST previews. Each process owns only one pool's disposable keys.

Only public genesis, membership and election records leave each process.
No preview starts operators, signs votes, certifies history or authorizes a run.
"""
from argparse import ArgumentParser
from dataclasses import dataclass, asdict
from hashlib import sha256
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from cryptogenesis import ledger, native_federation as federation, validator_registry, wallet
from . import committee_rotation_campaign as c
from .validation_transcendence import require
from . import federation_rehearsal as rehearsal

LADDER = (2, 4, 8, 10)


@dataclass(frozen=True)
class Profile:
    pools: int
    members: int = 100
    founders: int = 4
    first_draw: int = 5
    committee: int = 5
    epochs: int = 160

    def __post_init__(self):
        require(all(type(v) is int for v in asdict(self).values()), "integer profile required")
        require(self.pools in LADDER and self.members >= 7 and self.epochs >= 3, "invalid federation profile")
        require(self.founders in (ledger.VALIDATORS, 7) and self.founders < self.first_draw
                <= ledger.SOV_DYNAMIC_ROSTER_LIMIT and self.founders + self.first_draw <= self.members,
                "the disjoint handoff must fit the governed pool")
        c.configured_duty_size(self.members, self.committee, self.epochs)

    @property
    def count(self):
        return 2 * (self.founders + (self.epochs - 3) * self.committee)

    def roles(self, slot):
        require(type(slot) is int and 0 <= slot < self.pools, "unknown allocation slot")
        return tuple(f"p{slot}-s{n}" for n in range(self.members))


def sign(chain, keys, kind, payload):
    body = chain.transaction(kind, "alice", payload)
    return ledger.envelope(body, wallet.sign_message(chain.crypto, keys["alice"], ledger.tx_message(body)))


def outputs(slot, size):
    return [{"to": (slot + 1) % size, "recipient": "alice", "amount": value} for value in (17, 3)]


def reservation(chain, keys):
    routes = outputs(federation.slot(chain), chain.genesis[federation.FIELD]["registry"]["domains"])
    return sign(chain, keys, "domain_reserve", federation.reservation_payload(routes))


def fixture(profile, slot, private, library):
    roles = profile.roles(slot)
    tls = c.lab_transport(private / "transport", c.reserve(roles))
    crypto = c.ComponentCrypto(library)
    data = c.fixture(crypto, tls, roles[:profile.founders], incremental_payees=True,
                     committee_size=max(profile.first_draw, profile.committee),
                     eligibility_rules=c.election.COVERAGE_RULE)
    return tls, crypto, data


def membership(roles, policies, records, evidence):
    return [{"role": r, "operator": records[r]["operator"], "transport": evidence[r]["transport"],
             "credentials": sorted(sha256(k.encode()).hexdigest() for k in policies[r]["keys"].values())}
            for r in roles]


def unique_members(groups):
    roles, credentials, operators, transports = set(), set(), set(), set()
    for group in groups:
        for row in group:
            keys = row["credentials"]
            require(len(keys) == len(set(keys)) == 2 and not credentials.intersection(keys)
                    and row["operator"] not in operators and row["transport"] not in transports
                    and row["role"] not in roles, "duplicate signing key, transport, role or operator")
            credentials.update(keys)
            operators.add(row["operator"])
            roles.add(row["role"])
            transports.add(row["transport"])
    return len(roles)


def verify_standby(plan):
    """Recompute the one forecast from its original public inputs, without signing."""
    draw = plan["rotations"][1]
    proof = plan.get("standby_draw")
    require(type(proof) is dict, "missing standby selection proof")
    seed = proof["entropy"]
    roles = plan["eligible"]
    excluded = validator_registry.outgoing_ordinals(seed["registry"], roles, draw["outgoing"])
    require(seed["selection_epoch"] == 2 and seed["committee_size"] == len(draw["incoming"])
            and list(excluded) == proof["excluded"], "substituted standby population")
    ranks = validator_registry.committee_ordinals(
        seed["registry"], seed["committee_size"], chain_id=plan["chain_id"], parent=seed["parent"],
        policy=seed["policy"], epoch=2, seed=seed["seed"], excluded=excluded)
    ordered = sorted(roles, key=lambda r: sha256(r.encode("ascii")).digest())
    require(list(ranks) == proof["ranks"] and sorted(ordered[i] for i in ranks) == draw["incoming"],
            "standby draw does not reproduce the handoff")


def check_draw(profile, slot, plan):
    roles = sorted(profile.roles(slot))
    draws = plan["rotations"]
    require(plan["eligible"] == roles and plan["last_epoch"] == len(draws) == profile.epochs
            and plan["disjoint_required"] is True, "profile differs from the election record")
    expected = sorted(profile.roles(slot)[:profile.founders])
    scheduled = set()
    pending = set(roles)
    for epoch, draw in enumerate(draws, 1):
        size = c.draw_size(epoch, profile.committee, profile.founders, profile.first_draw)
        new = draw["incoming"]
        require(draw["epoch"] == epoch and draw["outgoing"] == expected and new == sorted(set(new))
                and len(new) == size and set(new) <= set(roles), "invalid election schedule")
        if epoch >= 2:
            require(len(pending.intersection(new)) == min(size, len(pending)),
                    "repeated assignment before first coverage")
            pending.difference_update(new)
        if epoch > 2:
            scheduled.update(expected)
        expected = new
    verify_standby(plan)
    separate = set(draws[1]["outgoing"]).isdisjoint(draws[1]["incoming"])
    require(separate == plan["disjoint"] and plan["missing"] == sorted(set(roles) - scheduled),
            "forecast and available duties disagree")
    return len(scheduled), separate


def preview(profile, slot, library, public, barrier, permits):
    directory = public / f"domain-{slot}"
    directory.mkdir(mode=0o700)
    with TemporaryDirectory(prefix="local-only-", dir=public.parent) as scratch:
        private = Path(scratch)
        with permits:
            tls, crypto, data = fixture(profile, slot, private, library)
        raw, keys, policies, evidence, records, population = data
        wallet.write_json(directory / "unbound.json", raw)
        barrier.wait(timeout=600)
        with permits:
            registry, bound = federation.partition(
                [wallet.read_json(public / f"domain-{i}" / "unbound.json") for i in range(profile.pools)],
                rotating=True)
            roles = profile.roles(slot)
            chain = c.StandardNativeLedger(bound[slot], crypto)
            peers = SimpleNamespace(roles=roles, founding=roles[:profile.founders], private=private,
                                    keys=keys, chain=chain, archive=directory, capture_duties=True,
                                    proof_cache=True, tls=c.CommitteeTestTransport(tls.endpoints, tls.allowed_clients))
            refusal = None
            try:
                c.preflight(peers, policies, evidence, records, population, profile.epochs, profile.first_draw,
                            True, profile.committee, before_rotations=lambda parent: reservation(parent, keys),
                            forecast_only=True,
                            after_rotations=(rehearsal.prepare_exit(peers, policies, evidence)
                                             if profile.members == 49 else None))
            except ledger.LedgerError as error:
                if not (directory / "rotation-preflight.json").is_file():
                    raise
                refusal = str(error)
            require(chain.height == 0, "preview mutated the native chain")
            plan = wallet.read_json(directory / "rotation-preflight.json")
            scheduled, separate = check_draw(profile, slot, plan)
            wallet.write_json(directory / "members.json", membership(roles, policies, records, evidence))
            result = {"slot": slot, "registry": registry, "chain_id": chain.chain_id, "refusal": refusal,
                      "scheduled": scheduled, "second_disjoint": separate, "epochs": len(plan["rotations"]),
                      "planned_duties": 2 * sum(len(d["outgoing"]) for d in plan["rotations"][2:]),
                      "schedule_sha256": sha256((directory / "rotation-preflight.json").read_bytes()).hexdigest(),
                      "members_sha256": sha256((directory / "members.json").read_bytes()).hexdigest()}
            wallet.write_json(directory / "summary.json", result)
            print("slot", slot, "scheduled", scheduled, "duties", result["planned_duties"],
                  "second disjoint", separate, "refusal", refusal, flush=True)


def forecast(profile, library, public, parallel):
    require(type(parallel) is int and 1 <= parallel <= profile.pools, "invalid preview parallelism")
    public.mkdir(mode=0o700)
    ctx = get_context("spawn")
    barrier, permits = ctx.Barrier(profile.pools), ctx.Semaphore(parallel)
    workers = [ctx.Process(target=preview, args=(profile, slot, library, public, barrier, permits))
               for slot in range(profile.pools)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    require(all(w.exitcode == 0 for w in workers), "incomplete preview, no launch")
    dirs = [public / f"domain-{i}" for i in range(profile.pools)]
    rows = [wallet.read_json(d / "summary.json") for d in dirs]
    count = unique_members(wallet.read_json(d / "members.json") for d in dirs)
    require(count == profile.pools * profile.members and len({r["chain_id"] for r in rows}) == profile.pools
            and all(r["registry"] == rows[0]["registry"] for r in rows), "inconsistent TEST allocation")
    ok = all(not r["refusal"] and r["scheduled"] == profile.members and r["planned_duties"] == profile.count
             and r["second_disjoint"] and r["epochs"] == profile.epochs for r in rows)
    result = {"scope": "disposable native TEST forecast, no operators started", "profile": asdict(profile),
              "preflight_pass": ok, "live_performers": 0, "launch_authorized": False,
              "unique_fixture_members": count, "pools": rows}
    wallet.write_json(public / "forecast.json", result)
    return result


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--pools", type=int, choices=LADDER, required=True)
    parser.add_argument("--members", type=int, default=100)
    parser.add_argument("--committee", type=int, default=5)
    parser.add_argument("--parallel", type=int, default=1)
    parser.add_argument("--libcrypto", type=Path, required=True)
    args = parser.parse_args()
    outcome = forecast(Profile(args.pools, members=args.members, committee=args.committee), args.libcrypto, args.directory, args.parallel)
    raise SystemExit(0 if outcome["preflight_pass"] else 2)
