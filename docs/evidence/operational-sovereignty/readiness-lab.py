"""Exercise four real disposable validators against the frozen certified-time source."""

from argparse import ArgumentParser
from contextlib import closing
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from resource import RUSAGE_CHILDREN, getrusage
from subprocess import check_output
from tempfile import TemporaryDirectory
from time import monotonic_ns, time_ns

from cryptogenesis import certified_time, wallet
from qualification.live_admission import submit
from qualification.live_admission_campaign import LiveNetwork
from qualification.native_history import NativeHistory
from qualification.public_commerce import pins
from qualification.unified_network import _wallet_path, verify_certified
from tests import test_certified_time_governance as fixtures


SOURCE = "70c7108b7dffb8efdaac259c203223412c7e3829"


class DisposableRestart(LiveNetwork):
    """Reopen only the same authorized disposable public wallet identities."""

    def stage_wallet(self, identity, version, keys):
        location = _wallet_path(self.root / identity, version)
        if location.exists():
            observed = wallet.load_wallet(location, self.ledger.crypto)
            assert {k: v.public_key for k, v in observed.items()} == {k: v.public_key for k, v in keys.items()}
        else:
            super().stage_wallet(identity, version, keys)


def load_probe(path):
    spec = spec_from_file_location("disposable_live_readiness", path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.ReadinessProbe


def exercise(probe_type):
    source = Path(certified_time.__file__).resolve().parents[1]
    actual = check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
    assert actual == SOURCE, "the disposable run uses the exact frozen live core"
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    now = time_ns() // 10**9
    fixtures.ANCHOR = now - 120
    fixtures.CertifiedTimeGovernance.setUpClass()
    case = fixtures.CertifiedTimeGovernance
    previous = case.initial
    for seal in case.seals[:-1]:
        previous = verify_certified(previous, seal)
    pinned = pins(case.terminal)
    stage = {"hold": "approval", "required_same_boot_elapsed_seconds": 86_400,
             "exclusive_cutoff_unix_seconds": now + 86_400, "eligible_attempt_unix_seconds": now + 86_404,
             "eligible_attempt_monotonic_ns": monotonic_ns() + 86_400 * 10**9,
             "collection_boot_identity_sha256": boot}
    probe = probe_type(previous, pinned, stage, clock=certified_time.LiveClock(),
                       boot_identity=lambda: Path("/proc/sys/kernel/random/boot_id").read_text().strip())
    keys = {role: case.keys[role] for role in case.seats}
    rounds = []
    baseline = getrusage(RUSAGE_CHILDREN)
    with TemporaryDirectory(prefix="r13-disposable-readiness-", dir="/dev/shm") as temporary:
        root = Path(temporary)
        for index in range(2):
            with DisposableRestart(root, case.initial, keys) as net:
                net.ledger = case.terminal
                if index == 0:
                    for role in case.seats:
                        for height, seal in enumerate(case.seals, 1):
                            wallet.write_json(root / role / "seals" / f"{height:08}.json",
                                              {"source": "peer-sync", "seal": seal})
                pids, opened = {}, monotonic_ns()
                net.start(case.seats)
                cold = probe.observe(net)
                assert cold["network_ready"] and cold["clock_ready"] and not cold["temporally_eligible"], cold
                cold_ns = monotonic_ns() - opened
                if index == 0:
                    rounds.append({"operation": "cold_seeded_signed_prefix", "duration_ns": cold_ns, "report": cold})
                    continue
                rounds.append({"operation": "cold_reopened_durable_prefix", "duration_ns": cold_ns, "report": cold})
                for role in case.seats[:2]:
                    pids[role] = net.stop(role)
                    interrupted = probe.observe(net)
                    assert not interrupted["network_ready"] and interrupted["observed_quorum_capacity"], interrupted
                    began = monotonic_ns()
                    net.start((role,))
                    warm = probe.observe(net)
                    assert warm["network_ready"] and net.members[role].pid != pids[role], warm
                    rounds.append({"operation": "controlled_interrupt_and_warm_restart", "role": role,
                                   "duration_ns": monotonic_ns() - began, "after_stop": interrupted,
                                   "report": warm})
                packet = case.payment(net.ledger)
                submitted = submit(root / case.seats[-1], packet, standard=True)
                assert submitted["accepted"], "ordinary disposable transfer was not admitted"
                seal = net.collect(pinned["height"] + 1, case.seats)
                final = pins(net.ledger)
                assert seal["native_block"]["body"]["transactions"] == [packet], "different economic effect"
                retained = [*case.seals, seal]
                with closing(NativeHistory(case.genesis, final["chain_id"], lambda h: retained[h - 1])) as reader:
                    replay, _ = reader.advance(final["height"], final["tip"])
                    assert pins(replay) == final, "keyless disposition replay differs"
                rounds.append({"operation": "one_disposable_transfer_after_recovery", "checkpoint": final,
                               "previous_checkpoint": pinned, "replayed": True})
    used = getrusage(RUSAGE_CHILDREN)
    return {"schema": "sov.r13.readiness-disposable-recovery.v1", "status": "PASS", "source": actual,
            "scope": "four disposable processes on one host; ordinary transfer only; no original custody or campaign writes",
            "observations": rounds, "children_user_cpu_seconds": used.ru_utime - baseline.ru_utime,
            "children_system_cpu_seconds": used.ru_stime - baseline.ru_stime,
            "children_max_rss_kib": used.ru_maxrss}


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--observer-module", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    report = exercise(load_probe(args.observer_module))
    args.output.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
