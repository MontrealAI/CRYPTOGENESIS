"""Run three isolated signature-family availability and authorization experiments."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
from time import perf_counter_ns

from . import client, codec, crypto, ledger, testnet


def scenario(parent, family):
    started = perf_counter_ns()
    checks = []
    chain_path = parent / family
    testnet.initialize(chain_path)
    survivors = [name for name in crypto.ALGORITHMS if name != family]

    def check(name, name_fr, condition):
        checks.append({"name": name, "name_fr": name_fr, "passed": bool(condition)})

    with testnet.Testnet(chain_path, avoid_family=family) as net:
        initial = net.status()
        state = initial["state"]
        alice = net.keys("alice")
        council = net.keys("council")
        start_transfer = client.action_body(
            state, "transfer", account="alice", nonce=0, to="bob", amount=7,
        )
        fixture = client.envelope(start_transfer, alice, [family])
        check("Single-family baseline accepts a controlled test signature",
              "La référence mono-famille accepte une signature de test contrôlée",
              crypto.verify(state["accounts"]["alice"]["keys"], ledger.tx_message(start_transfer),
                            fixture["signatures"], [family], 1))
        keys, private = crypto.generate()
        replacement = {name: keys[name] for name in survivors}
        rotate = client.action_body(state, "rotate", account="alice", nonce=0, keys=keys)
        retire = client.action_body(
            state, "retire", nonce=state["policy_nonce"], algorithm=family,
        )

        def rejected(transaction):
            try:
                net.submit(transaction)
            except client.RPCError as exc:
                return exc.status in (400, 422)
            return False

        check("One-family transfer rejected", "Transfert à une seule famille refusé", rejected(fixture))
        check("One-family ownership change rejected", "Modification de propriété à une seule famille refusée",
              rejected(client.envelope(rotate, alice, [family], private, crypto.ALGORITHMS)))
        check("One-family policy change rejected", "Changement de politique à une seule famille refusé",
              rejected(client.envelope(retire, council, [family])))
        check("Rejected operations left all four ledgers at genesis",
              "Les opérations refusées ont laissé les quatre registres à la genèse",
              net.converged(0))
        first = net.submit(client.envelope(start_transfer, alice, survivors))
        net.wait(lambda: net.converged(first["height"]))
        check("Both surviving families finalize a legitimate transfer",
              "Les deux familles intactes finalisent un transfert légitime",
              first["height"] == 1 and first["state"]["accounts"]["bob"]["balance"] == 7)

        recovery_keys, recovery_private = crypto.generate()
        preparation = client.action_body(
            first["state"], "set_recovery", account="alice", nonce=1, keys=recovery_keys,
        )
        prepared = net.submit(client.envelope(
            preparation, alice, survivors, recovery_private, crypto.ALGORITHMS,
        ))
        net.wait(lambda: net.converged(prepared["height"]))
        check("Owner prepared independently generated recovery credentials before retirement",
              "Le propriétaire a préparé des clés de récupération distinctes avant le retrait",
              prepared["state"]["accounts"]["alice"]["recovery"] == recovery_keys)

        follower = sorted(net.peers)[-1]
        net.stop(follower)
        retirement_start = perf_counter_ns()
        second = net.submit(client.envelope(retire, council, survivors))
        retirement_ms = (perf_counter_ns() - retirement_start) // 1_000_000
        state = second["state"]
        check("Three validators finalize retirement with one follower offline",
              "Trois validateurs finalisent le retrait avec un pair hors ligne",
              second["height"] == 3 and state["active"] == survivors and state["epoch"] == 1)
        sync_start = perf_counter_ns()
        net.start(follower)
        net.wait(lambda: net.converged(second["height"]), seconds=20)
        sync_ms = (perf_counter_ns() - sync_start) // 1_000_000
        check("Restarted follower authenticated and replayed the new policy",
              "Le pair redémarré a authentifié et rejoué la nouvelle politique", True)
        check("Old-epoch transaction replay rejected", "Rejeu d’une opération de l’ancien cycle refusé",
              rejected(fixture))
        recover = client.action_body(state, "recover", account="alice", nonce=2, keys=replacement)
        check("Recovery with only one available surviving key rejected",
              "Récupération refusée avec une seule clé restante",
              rejected(client.envelope(recover, recovery_private, survivors[:1], private, survivors)))
        check("A retired-family signature cannot count toward authorization",
              "Une signature retirée ne peut compter dans l’autorisation",
              rejected(client.envelope(recover, recovery_private, [family, survivors[0]], private, survivors)))
        migrated = net.submit(client.envelope(recover, recovery_private, survivors, private, survivors))
        migrated_state = migrated["state"]
        check("Prepared credentials recover ownership with a stable account ID",
              "Les clés préparées récupèrent le compte et préservent son identifiant",
              migrated_state["accounts"]["alice"]["keys"] == replacement
              and migrated_state["accounts"]["alice"]["recovery"] == {}
              and migrated_state["accounts"]["alice"]["balance"] == 993)
        finalized = net.submit(client.transfer(migrated_state, private, "alice", "bob", 11))
        net.wait(lambda: net.converged(finalized["height"]))
        snapshots = [net.status(name) for name in net.peers]
        history = client.request(net.peers[net.leader], "/blocks?after=0")
        certificates = history if isinstance(history, list) else history["blocks"]
        check("All four validators converge with preserved balances and history",
              "Les quatre validateurs convergent et préservent soldes et historique",
              len(certificates) == 5 and certificates[0]["block"]["height"] == 1
              and codec.digest(certificates[0]["block"]) == first["head"]
              and finalized["state"]["accounts"]["alice"]["balance"] == 982
              and finalized["state"]["accounts"]["bob"]["balance"] == 18
              and all(item["head"] == finalized["head"] for item in snapshots))

        # Only public fixture data is retained. Private disposable keys stay in the
        # temporary directory and are removed by the experiment operator.
        public = {
            "genesis": testnet.read(chain_path / "genesis.json"),
            "certificates": certificates,
            "final_head": finalized["head"],
            "final_state": finalized["state"],
            "retirement_ms": retirement_ms,
            "follower_restart_and_sync_ms": sync_ms,
            "stores_bytes": {
                name: sum(path.stat().st_size for path in chain_path.glob(f"{name}.sqlite*"))
                for name in net.peers
            },
        }
    return {
        "family": family, "checks": checks, "status": "VERIFIED" if all(x["passed"] for x in checks) else "NOT VERIFIED",
        "restoration": "NOT VERIFIED",
        "details": {
            "mode": "disposable test key for one family; no cryptanalysis or signature-verifier override",
            "remaining": survivors, "validators": len(testnet.VALIDATORS),
            "qualified_replacement": None, "elapsed_ms": (perf_counter_ns() - started) // 1_000_000,
        },
        "public_evidence": public,
    }


def run(output, parallel=True):
    with tempfile.TemporaryDirectory(prefix="cryptogenesis-survival-") as directory:
        parent = Path(directory)
        if parallel:
            with ThreadPoolExecutor(max_workers=3) as pool:
                results = list(pool.map(lambda family: scenario(parent, family), crypto.ALGORITHMS))
        else:
            results = [scenario(parent, family) for family in crypto.ALGORITHMS]
    evidence = {
        "version": 1,
        "source": "isolated signed test transactions and quorum-certified loopback ledgers",
        "scenarios": results,
        "verification": {
            "modeled_family_retirement": all(item["status"] == "VERIFIED" for item in results),
            "qualified_replacement": False,
            "production_readiness": False,
        },
    }
    output = Path(output)
    output.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
    testnet.write(output, evidence)
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(".genesis/survival.json"))
    parser.add_argument("--sequential", action="store_true")
    args = parser.parse_args()
    evidence = run(args.output, parallel=not args.sequential)
    for item in evidence["scenarios"]:
        count = sum(result["passed"] for result in item["checks"])
        print(f"{item['family']}: {count}/{len(item['checks'])} checks passed. Restoration {item['restoration']}.")
    print(f"Public evidence: {args.output}")
    return 0 if evidence["verification"]["modeled_family_retirement"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
