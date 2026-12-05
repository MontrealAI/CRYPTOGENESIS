# Separate AGIJobManager real-clock campaign

This procedure stages a new valueless AGIJobManager v0.9.0 campaign using the retained R12 V4 engine. It keeps the one-hour assigned-job expiry and 86,400-second challenge after threshold approval. The Manager's constructor is built again for the new native chain and the designated six-decimal mock token. The compiled ABI, executable runtime and link and immutable references are checked against the retained original build.

The campaign uses fresh keys, genesis, stores and public evidence. Keep the original h46 workspace and its existing supervisor under their original custody.

## Prepare on the designated host

Use a clean detached checkout of SOVEREIGN source `70c7108b7dffb8efdaac259c203223412c7e3829`, tree `e6c8d637e51f876bf2cbd2cf704eb440ff186c9e`. Verify the archived R12 kit scripts against the commitments in `prepare.py`. Install the source's pinned Prague dependencies into a dedicated CPython 3.12 environment. Use OpenSSL with ML-DSA-65 and SLH-DSA-SHA2-128f, Ethers 6.15.0, OpenZeppelin Contracts 4.9.6 and the retained compiler archive.

The host operator supplies an existing durable parent directory, a synchronized UTC source, a systemd service identity and retention for the private signer stores and exported public history. Use a dedicated unprivileged operator account. Keep the private directory at mode 0700 and the fixture wallets local to that account. Arrange independent UTC observation and checkpoint retention through the enrolled witness before launch.

```bash
export PYTHONPATH="$R12_SOURCE"
"$PYTHON" -B "$TOOL" preflight --root "$NEW_CAMPAIGN" \
  --source "$R12_SOURCE" --kit "$R12_KIT" --manager-git "$AGI_SOURCE" \
  --node-modules "$AGI_LOCKED_DEPENDENCIES" --solc "$AGI_SOLC_TARBALL" \
  --legacy-artifact "$AGI_LEGACY_ARTIFACT"

"$PYTHON" -B "$TOOL" prepare --root "$NEW_CAMPAIGN" \
  --source "$R12_SOURCE" --kit "$R12_KIT" --manager-git "$AGI_SOURCE" \
  --node-modules "$AGI_LOCKED_DEPENDENCIES" --solc "$AGI_SOLC_TARBALL" \
  --legacy-artifact "$AGI_LEGACY_ARTIFACT"
```

`TOOL` is the absolute path to `prepare.py`. `R12_KIT` contains the exact retained `real-clock`, `journey` and `app` subdirectories. `AGI_LEGACY_ARTIFACT` is the retained combined v0.9.0 standard-JSON artifact (SHA-256 `223d32a5b9a34f170cb54ae2f4aa26becd4bc9d4affc5ac67084b39256d789a4`). The Manager release input is Git commit `ed5369094c6ff277f74b077b3cb26f86afa16a67`. The exact Solidity 0.8.23 archive has SHA-256 `00302e918ed569482d92f9f4c42a340fd3b913c1defd12773ef3c430039f727b`.

Have the authorized operator and independent witness retain the public genesis/constructor commitments and the digest of `evidence/PREPARED.json`. Check that the prepared status is `PREPARED_UNFUNDED`. A rehearsal instead produces `REHEARSAL_STAGED` and is refused by live launch.

## Start once under the operator service manager

Have the host administrator run the following under the previously enrolled operator account. Supply the independently retained preparation digest. Keep the chosen service unit name unique within this new campaign namespace.

```bash
sudo systemd-run --unit="$CAMPAIGN_START_UNIT" --uid="$OPERATOR" \
  --property=Type=exec --property=Restart=no --property=KillMode=control-group \
  --setenv="PYTHONPATH=$R12_SOURCE" \
  "$PYTHON" -B "$TOOL" launch --root "$NEW_CAMPAIGN" \
  --source "$R12_SOURCE" --kit "$R12_KIT" --manager-git "$AGI_SOURCE" \
  --node-modules "$AGI_LOCKED_DEPENDENCIES" --solc "$AGI_SOLC_TARBALL" \
  --legacy-artifact "$AGI_LEGACY_ARTIFACT" --prepared-sha256 "$APPROVED_PREPARED_SHA256"
```

The launcher verifies the artifact, exact Git tree, clean source, independently pinned preparation inputs and host profile. It acquires the private `live-supervisor.lock`, records a durable startup intent, runs the retained certified-time launcher and retains actual same-boot observations of the assignment and threshold-approval collections. A fresh funded start needs an independently retained certificate pin.

A completion failure after an intent or ambiguous process exit requires review of the same startup intent, public seals, each signer journal and pending intake. If the original one-shot stage might have submitted, the exact transaction ID and certified state must be reconciled before another action. Preserve all captured anchors. A reboot requires a new protected decision about continuity of the affected campaign.

## Verify and supervise the funded campaign

On an independent clean installation of the pinned R12 wheel and locked dependencies, verify the public start against the separately delivered checkpoint. Use the retained `verify_live.py` and check that the two early dispositions reverted and both original intervals remain intact.

```bash
"$INDEPENDENT_PYTHON" -IB "$R12_KIT/real-clock/verify_live.py" \
  --evidence "$PUBLIC_HISTORY" --pin "$INDEPENDENT_START_PIN" --hold
```

On the host of the new campaign, audit the unattempted terminal plan with the independently retained funded receipt digest and start pin. The audit holds a shared read-only fence and invokes the verified stock `schedule_live.py --plan`. It replays the funded prefix and checks both the 3,600-second and the 86,400-second conservative wall and same-boot monotonic floors.

```bash
PYTHONPATH="$R12_SOURCE" "$PYTHON" -B "$TERMINAL_PLAN_TOOL" \
  --root "$NEW_CAMPAIGN" --source "$R12_SOURCE" --kit "$R12_KIT" \
  --prepared-sha256 "$APPROVED_PREPARED_SHA256" \
  --funded-start-sha256 "$INDEPENDENT_FUNDED_RECEIPT_SHA256" \
  --start-pin "$INDEPENDENT_START_PIN" --start-pin-sha256 "$INDEPENDENT_START_PIN_SHA256"
```

`TERMINAL_PLAN_TOOL` is the absolute path to `terminal_plan.py`. If an unattempted schedule already exists, add its independently retained `--schedule-sha256`. A spent or ambiguous journal, an advanced head or a competing supervisor blocks the audit. The resulting plan provides no dispatch authorization and records signer journal and live quorum verification as outstanding.

Have the operator retain and approve the plan, assign the exact unspent stage authorization and use durable supervision. The previous campaign measured roughly 225 seconds for cold verification of a comparable prefix, so prewarm and measure the new signer-store and quorum readiness before requesting any terminal operation. The archived cold-start instrumentation and heartbeat watcher are separately source-pinned. Validate the selected prospective supervisor on this exact pilot before depending on unattended expiry or finalization.

Retain the distinct expiry and approval certificates, signed packet identities, peer time readings, attempt boundaries, terminal commitment and complete economic reconciliation. The independent witness should verify the 210,000,000 mock-unit supply, 10,000,000 principal and 1,000,360 forfeited bond on expiry, the 8/30/10/52 allocation and released bonds at approval, the employer's completion NFT, fees, balances, and zero remaining liabilities. The historical approval verifier binds the original h46 and its scheduled block. New campaign acceptance needs independent review of the new terminal inputs.

## Québec et français

La préparation crée une genèse, des clés et des magasins distincts pour un essai sans valeur. Le constructeur est recompilé pour la chaîne et le jeton désignés. Le code exécutable, l'ABI et les références de liaison demeurent identiques. Les délais demeurent 3 600 secondes pour l'expiration et 86 400 secondes après le seuil d'approbation.

L'administrateur rattache l'environnement autorisé, confirme le stockage durable et l'horloge UTC, puis exécute les commandes ci-dessus sous un service système et un compte dédié. Un témoin indépendant conserve les engagements de préparation, de départ et de règlement. Le service pose un verrou exclusif et enregistre une intention durable avant l'ouverture de la campagne. Un arrêt incertain exige la conciliation des certificats, du journal de signature et des intentions en attente.

Le rejeu initial vérifie les certificats et les refus avant l'échéance. `terminal_plan.py` reproduit en lecture seule les deux seuils et exige les empreintes indépendantes de la préparation, du départ financé et du certificat de départ. Une tentative enregistrée ou une certification plus récente exige une conciliation. Les attestations terminales et le rapprochement indépendant des soldes, paiements, cautions, frais, droits et passifs conditionnent l'acceptation.
