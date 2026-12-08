"""Exercise the existing native Job batching protocol across concurrent TEST domains."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from resource import RUSAGE_CHILDREN, RUSAGE_SELF, getrusage
from tempfile import TemporaryDirectory
from threading import Barrier, local
from time import monotonic
from unittest.mock import patch

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from qualification.component_campaign import loopback_bytes, resource_cost
from qualification.component_consensus import ComponentCrypto
from qualification.consensus_scale_ramp import source_identity
from qualification.remote_component_consensus import RemoteComponentNetwork
from qualification.validation_transcendence import require
from sovereign_compute import batch_campaign as jobs


scope = local()


def native_run(destination, count, provider, node_volume=None):
    source, tree = source_identity()
    destination.mkdir(mode=0o700)
    fixtures = []
    for index in range(count):
        crypto, seats, keys, genesis = jobs.material(ComponentCrypto(provider))
        genesis.update(name=f"batched-domain-{index:04}",
                       validator_capacity=ledger.COMPONENT_TEST_PROFILE,
                       native_asset={"symbol": "TEST", "decimals": 0})
        for arm in ("single", "batch"):
            (destination / arm).mkdir(exist_ok=True)
        fixtures.append((crypto, seats, keys, genesis, index))

    class NativeProfile(RemoteComponentNetwork):
        def __init__(self, root, initial, wallets, *, tls, governed):
            require(tls, "the native Job holdout requires authenticated transport")
            super().__init__(root, initial, wallets, memory_library=provider, governed=governed,
                             coalesced_poll=True)

        def start(self, identities):
            super().start(identities)
            scope.online = monotonic()
            scope.barrier.wait(timeout=120)

        def __exit__(self, *exc):
            scope.finished = monotonic()
            return super().__exit__(*exc)

    results = {}
    with (patch.object(jobs, "LiveNetwork", NativeProfile),
          patch.object(jobs, "TemporaryDirectory", partial(TemporaryDirectory, dir=node_volume)),
          ThreadPoolExecutor(max_workers=count) as pool):
        for arm in ("single", "batch"):
            barrier = Barrier(count)

            def execute(fixture):
                crypto, seats, keys, genesis, index = fixture
                target = destination / arm / f"domain-{index:04}"
                scope.barrier = barrier
                try:
                    report = jobs.run_arm(target, arm == "batch", crypto, seats, keys, genesis)
                except BaseException:
                    barrier.abort()
                    raise
                return scope.online, scope.finished, report

            cpu = getrusage(RUSAGE_CHILDREN)
            controller = getrusage(RUSAGE_SELF)
            rx = loopback_bytes()
            started = monotonic()
            outcomes = list(pool.map(execute, fixtures))
            elapsed_ms = round((monotonic() - started) * 1000)
            end = loopback_bytes()
            share = min(item[1] for item in outcomes) - max(item[0] for item in outcomes)
            require(share > 0, "funded Job committees were not simultaneously online")
            reports = [item[2] for item in outcomes]
            results[arm] = {"wall_ms": elapsed_ms, "overlap_ms": round(share * 1000),
                            "funded_jobs": sum(len(item["settlements"]) for item in reports),
                            "native_blocks": sum(item["height"] for item in reports),
                            "loopback_rx_bytes": end - rx if rx is not None and end is not None else None,
                            "peer_cpu_ms": resource_cost(getrusage(RUSAGE_CHILDREN)) - resource_cost(cpu),
                            "controller_cpu_ms": resource_cost(getrusage(RUSAGE_SELF)) - resource_cost(controller)}
            print(canonical({"arm": arm, **results[arm]}).decode("ascii"), flush=True)
    require(source_identity() == (source, tree), "candidate changed during the holdout")
    report = {"source": source, "tree": tree, "physical_hosts": 1, "administrative_domains": 1,
              "domains_per_arm": count, "online_role_processes_per_arm": count * jobs.COUNT,
              "equal_workload": "four funded native Jobs per committee", "arms": results}
    wallet.write_json(destination / "report.json", report)


def verify(destination):
    expected = wallet.read_json(destination / "report.json")
    source, tree = source_identity()

    def domain(index):
        name = f"domain-{index:04}"
        baseline = jobs.replay_arm(destination / "single" / name)
        batched = jobs.replay_arm(destination / "batch" / name)
        return {"domain": name, "measured": jobs.check(baseline, batched),
                "terminal_escrow": sum(v["escrow"] for v in batched["settlements"].values())}

    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = list(pool.map(domain, range(expected["domains_per_arm"])))
    for arm in ("single", "batch"):
        require(sum(row["measured"][arm]["blocks"] for row in outcomes) == expected["arms"][arm]["native_blocks"],
                "replayed block count differs from the measured campaign")
    result = {"source": source, "tree": tree, "reconstructed_domains_per_arm": len(outcomes),
              "terminal_escrow": sum(row["terminal_escrow"] for row in outcomes), "outcomes": outcomes}
    wallet.write_json(destination / "independent-readback.json", result)
    print(canonical({k: v for k, v in result.items() if k != "outcomes"}).decode("ascii"))


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("run", "replay"))
    cli.add_argument("output", type=Path)
    cli.add_argument("--domains", type=int, default=12)
    cli.add_argument("--libcrypto", type=Path)
    cli.add_argument("--node-volume", type=Path)
    args = cli.parse_args()
    if args.action == "run":
        volume = args.node_volume.resolve(strict=True) if args.node_volume else None
        native_run(args.output, args.domains, args.libcrypto.resolve(strict=True), volume)
    else:
        verify(args.output)
