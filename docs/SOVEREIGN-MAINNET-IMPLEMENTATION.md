# SOVEREIGN Ω · Financial implementation and operator handoff

Keep financial activation held until the separate authority verifies the exact release and its external evidence. The default and all automated commands below create valueless fixtures. Native consensus and the wallet run without external intelligence, a settlement network or approval from a commercial wallet provider.

## Operative capabilities

| Area | Implementation and enforced boundary |
| --- | --- |
| Native rounds | The opt-in sustained profile uses compact certified round catch-up, durable locks, bounded progress frames and a phase certificate before native application. Four seats require three votes. Seven require five. The original six-round seal format remains replayable. |
| State and history | The sustained genesis commits to ordered pages of 16 account records. A downloader checks the page index against an independently witnessed state root and verifies each page. Followers apply verified suffixes and atomically compact their local cache. Checkpoint-backed signing requires the authenticated base and the original device journals. Independent archive hosts retain the earlier history. |
| Cryptographic governance | Account and validator key replacement and account recovery require the current authorized threshold and new-key possession. Separate governors authorize governed transitions. The standard chain uses ML-DSA-65 and SLH-DSA-SHA2-128f. Family retirement is held if it would leave fewer than two approved families. The isolated reserve experiments keep their own histories and providers. |
| Custody | The native peer can send bounded authenticated signing context to a dedicated Unix device service. The service checks the independent certified parent, the quorum and the exact signing slot, then persists the signature before release. A pinned OpenSSL provider signs through a configured token URI. A missing continuity journal stops the signer. |
| Public admission | The loopback service verifies signed owner envelopes at a witnessed head. An authenticated Unix bridge can hand public envelopes to the native mailbox while keeping signer files private. A bounded HTTPS edge, content-addressed state reads and optional terminal receipt compaction are supplied. |
| Monetary rules | The genesis fixes supply and signed fees. Optional validator compensation uses an exact basis-point share, carried fractions and round-robin integer allocation. Payee changes need governor quorum and the payee's proof of possession. No consensus path creates units or settles through an external network. |
| Financial authorization | A financial genesis pins its distinct activation authority. The approval binds the chain, source revision, operator topology and exact commitments to security, hardware, operator, recovery and economic evidence. Ordinary live startup requires those approvals and enrolled device custody. |

The sustained pacemaker progresses under its quorum and delivery assumptions. One valid higher timeout quorum can advance the round, but it carries no permission to change a precommit lock. Movement to a conflicting value still requires the authenticated prevote proof determined by the lock rules. Validators and clients bind messages to the parent, chain, epoch and pre-transition roster. The encoded round space uses signed 63-bit integers. The tests exercise values beyond round six and replay older formats separately. [Prior consensus safety evidence](EVOLUTION-CONSENSUS.md)

A witness-authenticated checkpoint is an explicit trust decision. Obtain witness policy and minimum height independently of the mirror. Retain originals offsite. An altered page, inconsistent suffix or different pruned base fails before replacing the local ledger. If a device journal is lost, use governed seat replacement with newly enrolled credentials and independently reviewed custody. A ledger checkpoint never recreates historical signer locks.

## Build and run

From the exact Git revision under review:

```sh
make release
python -m pip wheel --no-deps --no-build-isolation --wheel-dir dist .
python -m unittest discover -v
make consensus-qualification
python -m qualification.native_readiness --sustained --validators 4 --heights 14 --output runs/v2-4
python -m qualification.native_readiness --sustained --validators 7 --heights 14 --output runs/v2-7
```

For the full suite set `FRONTIER_TEST_SOURCE` to the pinned checkout and install the SoftHSM software test library. The source and wheel contain the local wallet, SDK and standard native runtime. System prerequisites are Python 3.12+, OpenSSL 3.5+ and libsodium. Use Linux for the device and public intake Unix services.

For a new valueless sustained chain use the existing genesis ceremony with `profile=pq-only`, `native_rounds=true`, `sustained_rounds=true` and `validator_replacement=true`. Stage separate governor and validator credentials and have all initial owners attest the exact genesis and ports. Optional `validator_economics` contains `share_bps` and a `payees` map assigning each validator seat a distinct wallet account. The fee collector has its own account. The signed ledger contains actual fee rules. The operator supplies economic terms and initial allocations privately.

Run the native peer with `python -m qualification.live_peer run --help`. The peer uses the standard algorithms without loading experimental reserves. For state recovery, set `--state-snapshot`, `--state-bundle`, `--state-witness-policy`, `--state-witness-pin` and `--minimum-checkpoint-height`. Set `--external-signing` and provide the original identity's device journals on the separate services. A new snapshot requires fresh local peer storage. A previously bound peer requires its exact original recovery base. Keep the complete public history available on independent archive mirrors.

### Certified operational succession

Before approving the cutover, use the protected production delivery verifier on the exact successor inventory. Install its admitted validator wheel without generating bytecode in the supervisor-controlled service installation. Prepare the exact `python -IB -m qualification.live_peer run` invocation, including `--deployment-manifest` and `--deployment-wheel`. In the intended operator context, add `--describe-deployment-runtime` to record the Linux executable and effective service-configuration digests before opening the peer or contacting custody devices. Have the independent operator confirm and retain this readback for every enrolled seat. Put the readbacks in `operator-runtime-approvals.json` with schema `sovereign.operator-runtime-approvals.v1` and a `roles` object keyed by certified validator identity. Classify the approval file and the selected wheels as validator assets in the exact authorized manifest.

Remove the readback flag when starting the approved successor. The peer compares the current executable, effective options and installed protocol files to the certified inventory before opening the signer store. The service administrator keeps the verified installation and service configuration protected. Confirm physical signer exclusivity and independently retain the custody and device-journal evidence before switching signing access. Compute and commerce with financial admission retain their separate successor requirements.

### Relève opérationnelle certifiée

Avant d’approuver la relève, vérifiez l’inventaire exact avec le vérificateur de distribution de production protégé. Installez le paquet wheel admis sans générer de code intermédiaire dans l’environnement protégé du service. Préparez la commande `python -IB -m qualification.live_peer run` avec `--deployment-manifest` et `--deployment-wheel`. Dans le contexte prévu pour le service, ajoutez `--describe-deployment-runtime` pour relever les empreintes de l’exécutable Linux et de la configuration effective avant d’ouvrir le pair ou de communiquer avec les dispositifs de garde. Faites confirmer et conserver le relevé de chaque siège inscrit par l’exploitant indépendant. Placez ces relevés dans `operator-runtime-approvals.json` selon le schéma `sovereign.operator-runtime-approvals.v1`. L’objet `roles` associe chaque identité certifiée à son relevé. Classez le fichier d’approbation et les paquets wheel retenus comme éléments du validateur dans le manifeste exact autorisé.

Retirez le paramètre de relevé au démarrage. Le pair vérifie l’exécutable actif, les options effectives et les fichiers du protocole installés avant d’ouvrir le registre du signataire. L’administrateur protège l’installation ainsi que la configuration du service. Confirmez l’accès exclusif aux dispositifs de signature et conservez séparément les preuves de garde et de journal avant de transférer l’accès. Les applications financières Compute et Commerce gardent leurs propres exigences de relève.

For a passive observer use `python -m qualification.checkpoint_sync sync --help`. The follower accepts locally retained evidence or an explicitly configured HTTPS origin. It authenticates pages once, caches by digest and verifies new native seals. Applying a fresh witness bundle at the verified head compacts the older local suffix in one SQLite transaction. The bundle never grants signing authority.

Install the admission, relay and intake units under the roles named in their templates, and populate the environment files with authorized local paths and pinned identities. The relay user reads only the public mirror and its own pool. The intake unit uses the native operator account for mailbox access and shares only the account-only Unix socket. Terminate public traffic at the supplied HTTPS edge template after configuring the real DNS and certificate. A public mirror serves the exact manifest, witness bundle, state pages and signed seals as separate files. [Deployment templates](../deploy/)

## SOVEREIGN Ω Wallet

Run the installed wallet on the machine where you hold the keys:

```sh
sovereign-wallet --genesis "$GENESIS" --seals "$CERTIFIED_SEALS" \
  --trust-state "$WITNESS_TRUST" --chain-id "$CHAIN_ID" \
  --vault "$LOCAL_VAULT" --gateway "$HTTPS_ADMISSION_ORIGIN"
```

Open the session link locally. Store the vault and backups under your own custody. The application verifies native round seals against the protected witness checkpoint. It binds its HTTP session to loopback, the same browser origin and a random local session secret. The frontend loads no third-party scripts and uses exact integer strings for amounts. Vault files and backups use the existing Argon2id and XChaCha20-Poly1305 implementation. The application keeps decrypted keys for local signing only. Underlying software signing uses the local OpenSSL provider.

Create a vault and generate a receive card. Existing registered accounts can receive directly. For a new account, send the card to a willing sponsor. The sponsor prepares and signs a request, then shares it with the applicant for possession proofs. Exchange signed fragments or assemble locally with the two required vaults. Only submit after reviewing the exact recipient, amount, fee, total debit, deadline and checkpoint. Confirm finality separately using the transaction ID and the verified history. Restoration can use an encrypted backup, or an already prepared on-chain recovery policy and a new vault. The wallet works in English and French.

The open Python SDK is `cryptogenesis.wallet_sdk`. It includes encrypted custody, canonical receive cards, precise amounts, request preparation, independent hardware transcript exchange, assembly, gateway intake and certified receipt lookup. Use the corresponding native history verifier before calling `certify` with a history. The public gateway receipt carries an admission state. Treat only verified inclusion as final.

For a pruned wallet use `--follower`, `--witness-policy` and `--witness-pin` in place of full history. The wallet verifies receipts in the retained suffix. Use an independently verified archive for receipts older than that checkpoint.

### Commercial integration paths

- The [Snap review handler](../wallet-adapters/metamask/review.mjs) implements the bounded `sovereign_describe` and `sovereign_preview` methods. The handler accepts strings for exact amounts and returns an explicitly unverified preview. A distribution build needs a packaged manifest and review with only dapp RPC access. The handler requests neither entropy nor network access. Use the native wallet to verify, sign and submit. [MetaMask Snap security guidance](https://docs.metamask.io/snaps/learn/best-practices/security-guidelines/)
- `wallet_sdk.sign_with_device` implements the host side of a two-transcript exchange. A Ledger device app can consume the exact request and display the reviewed chain, account, destination, amount, fee and expiry before signing. It must return the enrolled family's signature and receipt. App-specific APDUs, secure-element support for the required schemes, Clear Signing behavior, device release and interoperability checks require hardware and the vendor program. [Ledger device app guide](https://developers.ledger.com/docs/device-app/getting-started) · [Companion wallet requirements](https://developers.ledger.com/docs/device-app/submission-process/deliverables/companion-wallet)

## Extension boundary

| Principal | Version-one capability | Accepted object |
| --- | --- | --- |
| AUTOGENESIS Ω | `research-evidence` | Measurement or research evidence with its exact digest |
| PROOF OF CONTRIBUTION Ω | `contribution-review` | Contribution verification docket |
| AGI Jobs | `job-docket` | Evidence attached to a valueless verification Job |
| Living Capability Graph | `capability-receipt` | Qualified capability receipt |
| FRONTIER Ω | `opportunity-brief` | Reviewed opportunity briefing |
| Future principals | `application-evidence` | Passive, content-addressed evidence approved in a separate pinned registry |

The versioned registry, signature domain, artifact hash, chain head, identity scope, sequence and expiration are enforced by `python -m cryptogenesis.extensions`. Operators pin the exact registry and separate its keys from all native signing roles. The inbox stores receipts and references. It does not fetch or execute artifacts. Integration code cannot grant spend, role-renewal, finality or governance authority. Normal signed transactions can still be prepared and reviewed through the open wallet SDK. [Extension wire format](SOVEREIGN-EXTENSIONS-V1.md)

## Requirements for financial activation

| External prerequisite | Evidence required |
| --- | --- |
| Operators and transport | Separately administered hosts, mTLS and DNS ownership, recovery clocks, an outage drill and observed capacity under agreed limits |
| Custody | Physical device and provider qualification, secure enrollment, independent journal retention and rollback or replacement drills |
| Cryptographic evolution | Independent qualification of a third suitable family, its device/provider support and activation through a carefully reviewed release and migration ceremony |
| Security | Independent protocol and economic review, including pacemaker liveness after partition, the checkpoint trust model, and wallet and public-edge hardening |
| Economics and ownership | Approved private allocation and compensation terms, observed cost coverage, disaster recovery ownership and explicit authorization by the holder of the activation policy |

Active-validator checkpoint sync uses a trusted witness floor with retained device continuity. Passive recovery is available with separately verified signed snapshots. MetaMask distribution and a Ledger device app have their own external paths. Financial allocations, currency identity and operator signing material stay in private ceremony inputs.


### Separate founding decisions and protected startup

New SOV startup requires `cryptogenesis.financial-authority.v5`. Enroll its digest in the chartered Genesis along with the constitutional Founder Authority and reserve mandates. The authority quorum and the Founder have distinct public identities and signing policies. The Founder attests to the proposed Genesis at sealing, and the owner of the separate personal allocation attests under that account's own signing policy. Validator, custody, governance, checkpoint and application-review credentials remain disjoint as required by the admission policy.

The `cryptogenesis.financial-activation.v2` statement commits to the exact SOV chain, source, topology, validity window, review evidence and retained founding files. Use `financial_gate.package_commitments(directory, continuity=True)` to calculate the commitments for the v5 authority profile. It includes the release manifest, monetary constitution, acceptance record, capability profile, continuity charter and pre-Genesis instrument. Obtain the exact independent legal, security, custody, operational, recovery, economic and constitutional continuity evidence before the quorum signs. Preserve the separately required Compute and commerce endorsements where applicable. [Founder continuity procedure](FOUNDER-CONTINUITY.md)

Use the protected signing process for the three separately verified v5 decisions. The Founder adopts continuity under `pre_genesis_continuity.adoption_message`, adopts the Constitution under `financial_gate.constitution_message`, and authorizes activation under `financial_gate.founder_activation_message`. Each signature binds the full founding statement. The peer revalidates the independently retained current review pin, all three decisions and the enrolled authority quorum before opening signing access.

Prepare and verify the approved runtime for both first startup and commissioning restart. In each enrolled service context, install the approved wheel without bytecode and measure the exact invocation with `python -IB -m qualification.live_peer run … --describe-deployment-runtime`. Supply `--deployment-manifest` and `--deployment-wheel` for both invocations. Record opening readbacks in `opening-operator-runtime-approvals.json` and continuing readbacks in `operator-runtime-approvals.json`, both using `sovereign.operator-runtime-approvals.v1`. For release-first Genesis, the signed private founding package binds both readbacks and the immutable public software manifest. The retained stage-based format verifies runtime files as assets in its signed release manifest. During opening measurement, use the full `--pre-genesis-continuity-pin` flag and a placeholder of your choosing. The measured configuration excludes its value because the authenticated review commits to the recorded measurements. Supply the actual independently retained pin at startup. The financial gate verifies it separately. Remove only the readback flag when running the approved service with its proper inputs.

First startup and restart against the unchanged founding deployment check the per-seat interpreter, effective configuration and installed wheel against the signed founding inventory. An approved successor checks the certified successor inventory. Keep installed files and service configuration under the separately controlled supervisor.

The financial peer reads the retained documents through `--founding-package` in addition to its existing pinned release, topology and external-device options. The economic audit reads the same files from `founding-package/` within its financial admission directory. Historical version-one authority policies retain their existing format and verification. The established startup and restart window still applies to the exact approved deployment.

Le profil v5 exige des consentements distincts pour la genèse scellée, dont ceux du fondateur constitutionnel et du compte personnel. L’adoption de la continuité, l’adoption de la Constitution et l’autorisation d’activation portent chacune une signature distincte. Le pair exige le quorum et l’empreinte de la revue en vigueur obtenue indépendamment. Le premier démarrage et la reprise de la même version vérifient l’interpréteur, la configuration et les fichiers installés selon les relevés de service liés au manifeste fondateur signé.


### A commissioned network after the founding expiry

The financial SOV operator verifies the v5 enrolled authority and the version-two signed activation statement for initial startup. Historical evidence remains verifiable under its original profile. An operator at Genesis stops polling if the initial authorization expires before any block is certified.

Once the first native block is independently verified, the enrolled financial authorities certify a one-time `sovereign.financial-commissioning.v1` receipt. The receipt carries the chain ID, exact approval ID, first certified block ID and the observed Unix time, signed over `financial_continuity.message` by the original authority quorum. Use the keyless `financial_continuity.prepare` helper to verify the first seal and generate the exact statement under the still-valid founding approval. Each signer must independently observe the same certificate while that approval remains valid.

Under the initial approval, a SOV operator can reach and serve the first certificate. It stops consensus progression there while the witnesses assemble the commissioning evidence. Restart with the verified receipt and certified current checkpoint before participating in later rounds. This boundary also applies on recovery of a local store containing the first certificate.

A continuing peer uses `--commissioning-receipt`, the retained founding package and a current `--commissioning-checkpoint` verified using `--commissioning-witness-policy` and the independently retained `--commissioning-witness-pin`. The current witness floor is verified separately from the signer's original native-storage base, which is retained across restarts. It replays the public native seals through that checkpoint, checks the exact commissioning block in the prefix, compares the resulting state commitment, and verifies the current roster before presenting its existing device credentials. Normal operators can use their retained seal store. A pruned operator supplies the independently retained public prefix with `--commissioning-history`. Current witness freshness, accepted topology, signing journals and operator identity continue to apply. No new founder signature extends or renews the expired initial authorization.

This continuation path preserves the approved source and topology and supports restart and recovery on that deployment. Governed source or topology changes need their own verified continuity procedure.

Une fois le premier bloc certifié, le quorum inscrit atteste l’inauguration dans la période d’autorisation. Le redémarrage vérifie ensuite le reçu, l’historique et un point de contrôle récent attesté indépendamment. L’autorisation fondatrice expirée ne doit pas être renouvelée. La liste actuelle des validateurs et la continuité des journaux restent obligatoires.

## Français

Le profil natif prolongé poursuit les tours au-delà de l’ancienne limite, vérifie les preuves de progression et conserve les verrous de signature. Le portefeuille en français et en anglais garde les clés sur l’appareil et exige une vérification explicite avant la signature. Le lancement financier reste suspendu à l’examen externe, aux essais avec des opérateurs et du matériel indépendants et à l’autorisation du propriétaire du réseau.

### Replaying a capacity screen / Relire un essai de capacité

The launch screen compares the frozen funded-account requirement with the smallest observed number of accounts holding a positive balance at the start of a measured wave. It uses exact certified counts and elapsed nanoseconds for throughput. Display rates are rounded. Earlier reports remain historical observations and need a new measurement for these two criteria. A screen measures only the workload and operators who took part.

Le contrôle compare la population financée demandée au plus petit nombre de comptes ayant un solde positif au début d’une vague mesurée. Les seuils de débit utilisent les opérations certifiées et les nanosecondes écoulées. Pour évaluer ces deux critères sur un ancien rapport dépourvu de ces mesures, il faut un nouvel essai.
