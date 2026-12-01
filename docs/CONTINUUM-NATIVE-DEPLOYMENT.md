# Native valueless deployment preflight

Use this gate with independently supplied commitments and public ceremony records. It checks the approved release identity, the valueless genesis and its possession proofs, the native TLS topology and exact current certificates, and separate witness and checkpoint-custodian public policies. Supplying a certified archive and an independent terminal commitment adds a full native ledger replay. The result covers declarations and whatever public evidence was supplied. Independent administrators, runtime connectivity, sustained consensus, witness publication, and physical custody still need observations on the deployed infrastructure.

## Prepare the role and path inventory

Use `cryptogenesis.native-deployment-plan.v1` with the following fields. Obtain the authoritative release, chain, topology, CA, witness, and custodian pins from the authorized operators independently of the files being checked. The topology pin is SHA-256 over exact file bytes. The CA pin is SHA-256 over a single certificate's DER encoding. Extract it with `python -c 'from cryptogenesis.peer_tls import certificate_pin; print(certificate_pin("ca.pem"))'` from the reviewed checkout.

| Field | Content |
| --- | --- |
| `schema`, `chain_id`, `release_commit` | Schema above, independently retained genesis commitment, and full reviewed Git commit. |
| `topology_sha256`, `node_ca_sha256` | Pins for the exact native peer topology bytes and its CA certificate. |
| `witness_policy_digest`, `pin_policy_digest` | Independent witness and custodian public policy commitments. Custodians use the existing greater-than-two-thirds quorum and dual-PQ floor. |
| `validators`, `witnesses`, `custodians`, `pin_distributors` | Role objects keyed by identity. Give each role its `operator`, `machine`, `hosting`, `network`, `custody`, `control_plane`, `time`, `storage`, and `transport_maintenance` labels. |
| `validator_paths` | For each active validator, an object mapping every available direct peer destination to a list of one to four dependencies for that directed path. Use up to 16 distinct path labels in the plan. |
| `joint_losses` | Up to 32 declared sets of two to eight distinct shared loss labels. |

Reuse a label across different role or path fields whenever one loss can disable all the entries carrying it. Include cloud administrators, recovery privileges, backup storage, transport renewal dependencies, and shared infrastructure. The CA appears separately as a common trust dependency. A CA's offline signing service becoming unavailable may leave already enrolled unexpired credentials working. Declare the continuity and credential recovery scenarios that apply to the actual CA arrangement. Distinct labels do not establish distinct custody or provider ownership.

```sh
python -m qualification.native_deployment digest plan.json
python -m qualification.native_deployment verify \
  --plan plan.json --topology topology.json --ca ca.pem \
  --genesis genesis.json --genesis-possession genesis-possession.json \
  --witness-policy witness-policy.json --pin-policy pin-policy.json \
  --sqisign-archive "$SQISIGN_ARCHIVE" --faest-archive "$FAEST_ARCHIVE" \
  --peer-leaf v1 v1.pem --peer-leaf v2 v2.pem --peer-leaf v3 v3.pem --peer-leaf v4 v4.pem \
  --expected-release "$RELEASE_COMMIT" --expected-chain "$GENESIS_PIN" \
  --expected-plan "$PLAN_PIN" --expected-topology "$TOPOLOGY_PIN" --expected-node-ca "$CA_PIN" \
  --expected-witness-policy "$WITNESS_PIN" --expected-pin-policy "$CUSTODIAN_PIN" \
  --output native-deployment-preflight.json
```

Provide a public certificate for each transport role. Use `--archive` and `--expected-tip` together when checking a later certified membership. The preflight refuses reused witness or custodian keys, wrong leaf identities, and wrong public pins. Exit 2 identifies a modeled availability deficit, locally scoped validator endpoint, retired seat still pinned for transport, or missing genesis endpoint required by the current startup contract. Exit 1 indicates that the evidence did not validate. Exit 0 confirms the declared gate under its stated model and remains **PARTIALLY VERIFIED**.

The current independent peer command checks for every genesis endpoint at startup. After replacement, the preflight reports a transport block both when the retired leaf remains authorized and when taking it out would leave the current startup check unsatisfied. Historical signed replay and declared validator availability are separate from resolving that operator restart boundary.

The reachability result counts the largest group of surviving validators with working paths to each other in both directions. It does not assume transitive message relay or equate the number of powered-on validators with a voting quorum. For the three other role types, the model counts surviving roles and a pin distribution channel. Prove their actual communication paths and progress separately. A native archive can verify under its experimental protocol without a separately witnessed or custodian-authorized checkpoint. The existing `history_renewal` and `pin_floor` tools still use the standard ledger profile for archival verification. The public policy checks do not demonstrate native experimental witnessed-history or guarded client restoration.

## Stage one authorized operator host

Use a clean checkout of the independently pinned source revision. The valueless native signing adapters currently require Linux x86-64, Python 3.12 or newer, OpenSSL with the enabled ML-DSA and SLH-DSA suites, CMake, Git, a compiler, bubblewrap, and libseccomp. Native Arm64 reserve verification evidence has separate scope. The checked-in systemd unit expects system CMake. Check the unit and user namespace support on the actual machine. The release laboratory uses the existing disposable software signature bridges. A reviewed checkout can produce this exact source archive for administrator staging.

```sh
test "$(git rev-parse HEAD)" = "$RELEASE_COMMIT"
test -z "$(git status --porcelain)"
git archive --format=tar --prefix=cryptogenesis-native/ "$RELEASE_COMMIT" > native-source.tar
sha256sum native-source.tar
```

Have each administrator retain the checksum separately and extract the checked source under `/opt` so that `/opt/cryptogenesis-native` contains the reviewed `qualification` and `cryptogenesis` modules. Keep the staged source root-owned and read-only to the service account.

1. Assign one separately administered host and OS service account `cryptogenesis-ROLE` per enrolled validator. Use lowercase alphanumeric identities for this unit. Create `/var/lib/cryptogenesis-native/ROLE` owned by that account, mode 0700. Install its enrolled `wallet-1.json` and `peer-key.pem` with owner-only mode 0600. Never copy a role's private keys or signing journals to another operating validator. Preserve issued successor wallets and the current signing journal across restarts.
2. Stage the public `genesis.json`, `genesis-possession.json`, `topology.json`, `ca.pem`, and `ROLE.pem` under `/etc/cryptogenesis-native`. Install verified source inputs as `/var/lib/cryptogenesis-native-inputs/sqisign.zip` and `/var/lib/cryptogenesis-native-inputs/faest.zip`. Have the role operator compare the pinned topology and CA against the independently reviewed plan. Maintain the topology and public certificate directory under root-controlled configuration. Test operator access to the signed input archives and provision temporary build space and a private persistent state filesystem.
3. Create `/etc/cryptogenesis-native/ROLE.conf` containing `LISTEN`, `CHAIN_ID`, and `TOPOLOGY_SHA256`. Use the independently agreed chain and exact topology pins. Set `LISTEN` to the approved numeric local bind address. Install `deploy/cryptogenesis-native-peer@.service` where systemd loads system units. Run `systemd-analyze verify` on the target host before starting `cryptogenesis-native-peer@ROLE.service` in an approved valueless deployment. Permit the agreed TCP port only from the approved addresses and authorized read-only observers. The gate and unit do not start or install themselves.
4. Submit an already signed envelope through `qualification.live_peer submit` as the role operator. Record a verified, independently pinned terminal certificate after each provider-loss, operator-loss, restart, membership change, and storage recovery exercise. Check the actual active routes and time source while each fault is present. Preserve public receipts and inspect journal continuity before restoring a role's signing access.

The root-controlled optional `PEER_OPTIONS` entry in `ROLE.conf` supplies additional exact launch flags. For example, `PEER_OPTIONS=--governed-migration` enables the governed valueless mailbox. Certificate renewal and active-only restart also require their separate independently trusted pins. Check the applicable launch command on each host. [Governed migration](EMERGENCE-LIVE-MIGRATION.md) · [Certificate renewal](EMERGENCE-TRANSPORT-RENEWAL.md) · [Active-roster restart](EMERGENCE-ACTIVE-ROSTER-RESTART.md)

A native installation needs independently administered endpoints, a distinct witness and custodian deployment, an authorized physical custody plan, and third-party security review. The declaration rehearsal evaluates the base launch path, which still requires genesis endpoints. The active-only mode has its own retained-history check. [Native witnessed history](EMERGENCE-NATIVE-CHECKPOINT.md)

## Reproduce the declaration controls

```sh
python -m qualification.native_deployment_rehearsal \
  --four runs/ascension-migration-four --seven runs/ascension-migration-seven \
  --sqisign-archive "$SQISIGN_ARCHIVE" --faest-archive "$FAEST_ARCHIVE" \
  --output runs/native-deployment-preflight
```

This exercise consumes disposable four- and seven-validator migration archives. It establishes local public certificates for documentation-only addresses and separate witness and custodian key inventories. It performs no outbound connections or provisioning. Controls require correct replay of each archive, find the startup and retired-leaf boundary, and identify common hosting, common control, path-only partition, compound hosting loss, and loopback-only endpoint placement. The prospective genesis topology checks provide passing declaration-only controls.

## Exploitation en français

Le contrôle vérifie les empreintes publiques du réseau d'essai, les preuves de possession de la genèse, les certificats TLS, ainsi que les politiques distinctes des témoins et des gardiens. Il calcule le quorum joignable après chaque perte déclarée, y compris une coupure des chemins entre pairs. Les essais réseau, la séparation administrative et la garde matérielle doivent être vérifiés sur les hôtes approuvés. L'unité systemd sert au démarrage d'un seul validateur sous son propre compte après une installation autorisée.
