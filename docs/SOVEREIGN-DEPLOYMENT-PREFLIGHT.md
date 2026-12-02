# Sovereign testnet deployment preflight

Use this gate with the public artifacts from a valueless deployment ceremony. It verifies the agreed release, genesis and witness-policy pins, signed validator registrations, SSH peer manifest, and complete ledger replay through a fresh witnessed head. It then evaluates one declared failure domain at a time across validators, checkpoint witnesses, and the channels that distribute trusted pins.

## Prepare the public inputs

1. Verify the source revision and artifact checksums. Obtain each validator's public registration and exact SSH host public key through authenticated channels. Use the existing [deployment ceremony](REGENESIS-DEPLOYMENT.md) to prepare the genesis, enroll the transport, and obtain a certified archive.
2. Establish the independent witness policy, confirm its digest and the genesis commitment through their trusted channels, and obtain a signed checkpoint bundle. Keep the latest accepted [protected history anchor](HISTORY.md) for subsequent preflights.
3. Review the complete deployment plan with operators. Obtain its digest over an authenticated channel separate from the delivered files. Keep signing wallets, SSH private keys and transport tokens on their respective hosts.

The JSON deployment plan has these fields.

| Field | Value |
| --- | --- |
| `schema` | `cryptogenesis.sovereign-deployment-plan.v1` |
| `release_commit` | Full 40-character reviewed Git commit |
| `chain_id` | Independently agreed genesis commitment |
| `witness_policy_digest` | Independently agreed checkpoint-witness policy digest |
| `ssh_peers_digest` | Commitment to the exact public `cryptogenesis.ssh-peers.v1` manifest |
| `validators` | Domain labels keyed by the identities in the active certified validator set |
| `witnesses` | Domain labels keyed by the identities in the pinned witness policy |
| `pin_distributors` | Domain labels keyed by the independent channels that distribute trusted commitments |

Each validator, witness and pin distributor declares an `operator`, `machine`, `hosting`, `network` and `custody` domain. Reuse a domain ID wherever the same dependency can affect more than one role. For example, if a single organization controls both a signing service and a publication channel, use the same ID for that dependency across the involved entries. Domain IDs use lowercase ASCII letters, digits, dots, underscores or hyphens.

```json
{
  "operator": "north-team",
  "machine": "north-node-1",
  "hosting": "north-provider",
  "network": "north-carrier",
  "custody": "north-signing-control"
}
```

Compute the commitments from copies reviewed through the ceremony channels.

```sh
python -m cryptogenesis.deployment_preflight digest peers peers.json
python -m cryptogenesis.deployment_preflight digest plan plan.json
```

Include the first result in the plan before reviewing and independently retaining the second. Use independently obtained pins as the expected arguments.

```sh
python -m cryptogenesis.deployment_preflight verify \
  --plan plan.json --peers peers.json --archive certified-chain.jsonl \
  --policy witness-policy.json --checkpoint checkpoint.json \
  --registration registrations/validator-1.json \
  --registration registrations/validator-2.json \
  --registration registrations/validator-3.json \
  --registration registrations/validator-4.json \
  --expected-plan "$PLAN_DIGEST" --expected-chain-id "$CHAIN_ID" \
  --expected-policy "$WITNESS_POLICY_DIGEST" --expected-release "$RELEASE_COMMIT" \
  --minimum-height "$FIRST_REQUIRED_HEIGHT" --output deployment-preflight.json
```

Supply all seven registrations for a seven-validator roster. For repeat checks, pass the previously trusted anchor with `--previous-anchor`, using the `anchor` object from the protected history status receipt. The default freshness check uses the local clock. `--at-unix` records an explicit review time for historical replay. Witness-policy renewals continue to use the existing [protected history and renewal workflow](HISTORY.md). A refreshed plan must match the certified signing policies and the agreed transport manifest.

## Read the result

| Exit | Evidence |
| --- | --- |
| 0 | **PARTIALLY VERIFIED.** Public evidence passed. Each single declared domain loss left the native validator quorum, checkpoint witness quorum and at least one pin distribution channel. |
| 1 | An input, commitment, signature, ancestry or freshness check failed. |
| 2 | **BLOCKED.** The input evidence passed and the report identifies the declared outages that leave a required quorum or pin channel unavailable. The CLI also uses exit 2 for malformed command arguments. |

The outage model uses declared dependencies and assumes each unaffected role remains available and can satisfy its own signature policy. Compare the declarations with actual provider and administrator access, custody boundaries and shared connectivity before relying on the result. The release pin identifies the intended build. Verify what is installed on every host through the operator's release process. Pinned SSH here uses OpenSSH Ed25519 host identities. Preserve separate evaluation of transport identity and ledger authorization. [OpenSSH host-key checking](https://man.openbsd.org/ssh_config#StrictHostKeyChecking) · [OpenSSH forwarding policy](https://man.openbsd.org/sshd_config#AllowTcpForwarding)

Permanent deployment requires authorized independent operators and persistent hosts, sustained direct transport and quorum recovery, trustworthy time, anti-rollback storage for signers and retained pins, a live authenticated checkpoint publication channel, and separate hardware custody and external security evidence where required. Record a direct rehearsal of each claimed survivable shared-domain outage in the deployed topology. A hosted ceremony or a local SSH fixture supplies separate evidence about their own environments. Native validator progress and coordinator recovery retain the boundaries in the [current launch gates](SOVEREIGN-GATES.md).

## Reproduce the qualification

```sh
python -m unittest -v tests.test_deployment_preflight
```

The qualification creates disposable four- and seven-validator rosters. Real ML-DSA-65 and SLH-DSA-SHA2-128f credentials sign the registrations, two certified transfers per roster, and both witness approvals. The distinct-domain declarations evaluate 45 and 60 single-domain outages respectively. A second four-validator plan uses the same verified archive and SSH identities but declares one shared dependency. Losing it leaves two validators, one witness and zero pin distributors, so the gate stops with **BLOCKED**. Other checks cover pin substitution, duplicate normalized SSH endpoints, stale enrollment, witness freshness and conflicting retained ancestry.

## Exploitation en français

Le contrôle vérifie les engagements de la version, de la genèse et de la politique des témoins. Il valide les inscriptions signées et les identités SSH, puis rejoue l'intégralité du registre jusqu'au point de contrôle récent. Le plan relie les validateurs, les témoins et les canaux de diffusion des empreintes aux domaines de panne déclarés. Réutilisez le même identifiant lorsqu'un domaine affecte plusieurs rôles.

Le résultat **PARTIALLY VERIFIED** confirme les preuves publiques et le maintien des deux quorums et d'au moins un canal de diffusion après la perte de chacun des domaines déclarés. Le résultat **BLOCKED** précise les domaines dont la perte rend un quorum ou la diffusion indisponible. La mise en service durable exige des hôtes et des exploitants autorisés et indépendants, un essai prolongé, une horloge fiable et un stockage protégé contre les retours en arrière. La garde matérielle et l'évaluation externe conservent leurs propres critères de qualification.
