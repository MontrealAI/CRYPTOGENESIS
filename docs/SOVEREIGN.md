# CRYPTOGENESIS Ω — Operation SOVEREIGN

[Ten release decisions in English and French](SOVEREIGN-GATES.md) · [External audit scope](SOVEREIGN-EXTERNAL-REVIEW.md)

[**SOVEREIGN Ω v1.0.0 — GENESIS ∞**](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-v1.0.0) includes native SOV payments, validators and independent settlement verification. See the [participant guide](GENESIS-PARTICIPATION-EN.md#sov) for wallet setup, the authorized SOV profile and a separate local TEST exercise. Check the [public network record](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/status.html#genesis) before using SOV.

The technical procedures below describe the tested network profiles and historical experiments. A member of the public can inspect a bilingual, witnessed snapshot without possessing signing software. An operator can reproduce the same balances and transitions from the original genesis. An owner can migrate with surviving credentials. The outcome depends on which credentials remain trustworthy when the transition is finalized.

The five original GENESIS and REGENESIS public CI archives are checked in byte-for-byte in compressed form. Run `python -m cryptogenesis.historical_compat` to recheck all 39 previously certified blocks, including both RSA reserve admissions and second retirements. A mixed-version rehearsal also runs two original and two current validator processes, retires Ed25519, and compares the resulting certificates, balances and replay across both implementations. The original CI artifact IDs, commitments and checksums are recorded in the [compatibility record](HISTORICAL-COMPATIBILITY.md).

## Choose the genesis before deployment

| Committed profile | Authorization and demonstrated boundary |
| --- | --- |
| GENESIS, including existing networks | Existing signatures, genesis commitments and certificate rules retain their original meaning. The default portfolio is Ed25519, ML-DSA-65 and SLH-DSA-SHA2-128f. With the default threshold, two captured active families can authorize a transfer. |
| REGENESIS, opt-in | After certified Ed25519 retirement, governance can authorize and enroll RSA-PSS with proof of possession. Real second retirements restored service under an isolated classical-failure model. Factoring and elliptic curves are both exposed to Shor-class capabilities. |
| SOVEREIGN PQ-only, opt-in new genesis | Both ML-DSA-65 and SLH-DSA-SHA2-128f must sign from the first block, including account and validator changes, recovery and finality. A single surviving family cannot move funds. Losing one of the two removes signing availability. No eligible third PQ reserve exists in this release. [Native profile](SOVEREIGN-PQ-ONLY-LAUNCH.md) |

The correlated-failure experiment follows the hybrid research chain through retirement of **both** classical families. Only then does the safety result extend to a subsequent isolated PQ-family compromise under the remaining-family assumptions. The live second incident withdraws the relevant test keys and confirms a halt and readable history. The finite model separately evaluates adversarial signature capabilities. While Ed25519 or RSA is eligible in a 2-of-3 policy, Shor plus compromise of one eligible PQ family can meet the threshold. The [cross-provider interoperability test](SOVEREIGN-SIGNATURE-INTEROP.md) verifies signatures in both directions between OpenSSL and an independent Go implementation of each standardized family. It also checks native validator signatures on certified archives. The dependency tool evaluates actual enrollment at selected heights, including heterogeneous account thresholds, recovery paths, shared infrastructure and validator quorums. [Quantum experiment](QUANTUM-CATASTROPHE.md) · [Audit scope and counterexamples](SOVEREIGN-EXTERNAL-REVIEW.md)

## Reproduce the candidate

Use an exact clean checkout of the PR commit on Linux. Standard chain operations require Python 3.12+, OpenSSL 3.5+ and libsodium. The CI workflow records the actual build environment. Each live exercise needs a new work directory. Private wallet and signer state remains outside the published paths.

| Command from repository root | Result or prerequisite |
| --- | --- |
| `make bootstrap test` | Verifies runtime primitives and runs the unit/integration suite. |
| `make catastrophe verify regeneration` | Runs the three original retirement cases, replays their public archives and creates two fresh sequential-retirement chains. |
| `make quantum-catastrophe pq-only` | Runs two correlated-classical scenarios, checks terminal commitments and role-specific fault matrices, and rehearses a separately committed PQ-only network. |
| `make pq-reserve` | Fetches or validates the hash-locked submission archives, builds seven native variants of FAEST, SDitH and SQIsign in an isolated Linux x86-64 research environment and reproduces their known-answer files. The [SQIsign report](SOVEREIGN-SQISIGN.md) covers portable and assembly implementations. Hardware and tool prerequisites are in the [lab instructions](SOVEREIGN-PQ.md). Provide an existing offline source directory with `PQ_ARCHIVES`. |
| `make adversarial consensus-qualification` | Runs the bounded policy/finality models and defensive regressions, then requires successful 4- and 7-validator OpenSSH tests and standby recovery. The transport qualification fails if a required test is skipped. |
| `make comet-qualification` | Source-builds pinned CometBFT and verifies static-set ML-DSA precommits, proposer failover, admission and native finality on local four- and seven-validator cohorts. [Sequencer and limits](SOVEREIGN-COMET-ORDERER.md) |
| `make membership-qualification` | Certifies single-seat replacement with incumbent authorization and incoming proofs. Exercises joining and departing processes and separately validates both public three-block membership archives. [Operating procedure](VALIDATOR-MEMBERSHIP.md) |
| `make verify-legacy` | Replays all five original archived chains using their original rules. |
| `make history-demo` then `make verify-history POLICY_DIGEST=...` | Verifies the archive against a separately obtained witness-policy pin. Release artifacts contain public statements and signatures. A bundled demo pin reproduces the exercise only. |
| `make witness-renewal public-explorer` | Builds a two-policy witness handover from the regeneration archive, replays through the witnessed tip and exports a static bilingual explorer. These targets use the local demo profile. |
| `make custody-qualification integration` | Runs the damaged-backup and recovery exercise, requires a real SoftHSM software token for PKCS#11 signing, checks exact OCI content approval and exercises the original Git approval integration. Install Debian `libsofthsm2` or set `CRYPTOGENESIS_SOFTHSM_MODULE` to the trusted absolute library path. |
| `make research` | After `make catastrophe`, obtains digest-pinned FRONTIER Ω sources, runs archive and successor studies, and records outcomes and costs. Use `FRONTIER_SOURCE` for an existing checkout. [Research operations](SOVEREIGN-RESEARCH.md) |
| `make testnet-multihost MULTIHOST_DIR=... SSH_IDENTITY=...` | Opens the configured pinned SSH channels to **already installed authorized nodes**. Separate validators, host enrollment and bootstrap steps are in the [deployment ceremony](REGENESIS-DEPLOYMENT.md). |
| `make release` | Builds a clean commit's source archive, runtime inventory, CycloneDX SBOM and checksums. |
| `make validator-binary` | Builds a Linux ELF validator with embedded ledger code. It requires the matching dynamic CPython library and standard library, OpenSSL and libsodium. CI compares two independently built executables, runs a four-node transfer and replays a certified archive. |
| `make validator-image` | Creates a canonical Linux/amd64 OCI validator image from the immutable base, verified libsodium package and committed sources. Requires a Docker Buildx builder with OCI export, curl, GNU tar and dpkg-deb. Hosted CI builds twice without cache, compares complete compressed archives and runs the image with networking disabled. The image artifact includes the [installed-component inventory](VALIDATOR-IMAGE-SBOM.md). The operator container is a distinct artifact. |

## Network and consensus

The cross-host qualification workflow allocates one hosted Linux guest per validator and a separate guest per witness. The four- and seven-validator cohorts use three and five votes respectively. The relay transports only public role registrations, proposals, native signatures, certificates and receipts. Each guest retains its own signing state and replays transitions. Each mixed x86-64/Arm64 cohort certifies a transfer, retires Ed25519, and certifies a second transfer. A returning validator independently installs the two missing blocks and matches the three witnesses’ head. GitHub controls the runners, role assignment and artifact availability. The evidence includes reported guest boot identifiers, the source revision and each role's observed final head. The run ends when the workflow finishes. The [offline ceremony verifier](HOSTED-CEREMONY-REPLAY.md) checks the downloaded public exhibit against separately supplied genesis and witness-policy pins.

The deployed protocol candidate separately supports direct pinned SSH links and standby coordinators. The direct rehearsal exercises actual operating-system processes, SSH sessions, partitions, durable vote locks and catch-up on one machine. A standby can recover a uniquely supported, already-voted proposal after coordinator loss. A conflict between existing locks can halt indefinitely. The optional CometBFT sequencing tier qualifies signed round progression and proposer rotation with native ML-DSA-65 precommits in four- and seven-validator local networks. A finite, separately pinned list admits exact envelopes. The CRYPTOGENESIS quorum independently decides finality. The direct two-family voting protocol still lacks a general round-change rule for competing locks. An opted-in native genesis supports certified single-seat, fixed-cardinality validator replacement. The operational handover uses a pinned archive on loopback. Cross-provider deployment and reconfiguration of the SSH or Comet roster remain open. Transport host authentication relies on classical SSH host credentials. Native quorum certificates use the ledger's independently enforced signature policy. [Consensus assumptions and mature alternatives](SOVEREIGN-CONTINUATION.md)

## Independent genesis and launch operations

The public-only generator takes a network name, native symbol and decimals, complete genesis accounts with version-1 public policies and explicit base-unit balances, plus four or seven signed validator registrations. The supplied symbol and decimals are committed in genesis. The ledger preserves integer balances. The operator must choose the original allocations and policy before the ceremony. This repository supplies no default financial distribution.

1. Each validator creates and retains its wallet and signed registration. For a PQ-only ceremony, every operator chooses the PQ-only profile. Each owner supplies their public account policy.
2. Create a manifest with fields `network`, `native_asset` (`symbol` and `decimals`), `accounts` (identity → `balance` and `policy`), and `profile` (`pq-only` or `hybrid-survivors`). Use `python -m cryptogenesis.genesis_ceremony prepare --spec spec.json --registration r1.json --registration r2.json --registration r3.json --registration r4.json --output candidate.json`.
3. Independently distribute and review the chain ID, holder balances, public policy keys and port manifest. Each validator and funded owner runs `python -m cryptogenesis.genesis_ceremony approve --candidate candidate.json --chain-id "$CHAIN_ID" --role owner --id "$ACCOUNT" --wallet wallet.json --output approval.json`, substituting `validator` for that role. Separate family signers may contribute different fragments.
4. Run `python -m cryptogenesis.genesis_ceremony seal --candidate candidate.json --chain-id "$CHAIN_ID" --approval ... --output sealed`, repeating the approval option for every fragment. Verify the sealed genesis against the agreed pin before local installation. The package contains public consent records and deployment inputs. This command starts no node.

The [PKCS#11 procedure](PKCS11-CUSTODY.md) pairs an RSA-PSS token with a separately held ML-DSA signer on the eligible hybrid profile. The release exercises SoftHSM. Physical hardware and post-quantum token qualification remain open.

The operator console and funding wallet are private. Publish **only** the four generated static files from `runs/public-explorer` to a read-only HTTPS origin. A snapshot carries its verification time and certified height. Re-export after accepting a newer witness checkpoint. For a deployment with real witness separation, publish directly from `python -m cryptogenesis.public_explorer ARCHIVE --trust-state PROTECTED_CLIENT_STATE --output NEW_DIRECTORY`. Do not publish the state directory. [Witness bootstrap, expiry, rotation and audit](HISTORY.md) · [Software custody and incident drills](SOVEREIGN-CUSTODY.md)

No durable public validator endpoint or funded mainnet is supplied. A permanent launch needs independently administered authorized validator and witness hosts, an approved genesis, network and key custody assignments, production consensus and external sign-off. The [independent review packet](SOVEREIGN-EXTERNAL-REVIEW.md) lists properties, reviewer roles, commands, adverse cases and open findings.

## Exploitation en français

Le logiciel immuable SOVEREIGN Ω v1.0.0 — GENESIS ∞ est publié. Le [guide de participation](GENESIS-PARTICIPATION-FR.md) explique comment authentifier le logiciel et vérifier une première transaction TEST locale. L’adoption constitutionnelle, la mise en service de production et la Genèse financière exigent leurs décisions et preuves distinctes.

Le profil TEST de genèse `--pq-only` exige ML-DSA-65 **et** SLH-DSA-SHA2-128f pour les transferts, la récupération, la gouvernance et la certification de chaque bloc. Si une famille devient indisponible, le registre conserve les soldes et suspend la signature. Les archives de GENESIS et de REGENESIS gardent leurs règles d’origine.

Pour reproduire les deux scénarios, lancez `make bootstrap`, puis `make quantum-catastrophe pq-only`. Les commandes `make regeneration witness-renewal public-explorer` produisent ensuite l’explorateur bilingue. Ouvrez `fr.html`. Pour un véritable déploiement, obtenez l’empreinte de la politique des témoins par un canal indépendant et protégez l’état de confiance du client. Seuls les quatre fichiers statiques de l’explorateur peuvent être diffusés publiquement. La console de signature et le portefeuille du robinet restent privés.

Les cérémonies hébergées qualifient des machines virtuelles distinctes dans un même domaine administratif. Les essais SSH qualifient les coupures de liaison et la reprise d’une proposition déjà votée. Le séquenceur CometBFT a changé de tour après la perte d’un proposant avec quatre puis sept validateurs. Le registre natif exige encore sa propre certification à deux familles. La commande `make membership-qualification` vérifie la relève d’un validateur et la reprise des transferts à taille constante. L’exploitation permanente par plusieurs organisations, la progression face à des propositions concurrentes, la garde matérielle, une troisième famille postquantique qualifiée et l’audit externe demeurent à établir.

### Developer access

The installable Python SDK uses the locally pinned witness state, checks freshness on every operation, and retains integer base units. Detached signing uses the same request object as the custody CLI. For example:

```python
from cryptogenesis.sdk import WitnessedClient

client = WitnessedClient("ledger.jsonl", "client-trust")
print(client.head(), client.balance("alice"))
request = client.transfer_request("alice", "bob", 7)
print(client.review(request))
```

Collect the required separately signed fragments, call `client.assemble(request, approved_request_digest, fragments)`, and use the existing private `submit --transaction` workflow to submit the resulting envelope. Opening the SDK requires only the public archive and protected client pin. [Offline signing procedure](CUSTODY.md)
