# SOVEREIGN Ω · RC.12 commissioning evidence handoff

[Français](#français) · [Owner acceptance](RC12-OWNER-ACCEPTANCE.md) · [Evidence-based commissioning policy](RC12-CONTROLLED-LAUNCH-POLICY.md) · [Operator docket](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13)

The controlled valueless profile uses four authorized validator identities and a three-vote quorum. Release **470867218** is immutable at `86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa`. Its signed manifest SHA-256 is `25019a9f03a69bb274c15c676adbf396c19a0549964ca85f2a1b22781971684e`. The owner’s Ubuntu report covers the public executable diagnostic and keyless block-3 recovery of a copied archive. The five-block rehearsal covers four disposable processes under one administrator. The actual successor site still awaits commissioning evidence. [RC.12](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.12) · [Ubuntu runbook](https://github.com/MontrealAI/CRYPTOGENESIS/blob/86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa/docs/UBUNTU-TESTNET-SERVICES.md) · [Isolated rehearsal](RC12-ISOLATED-QUORUM-REHEARSAL.json)

The embedded bilingual quickstart in the issued kit links to RC.7. Download the operator ZIP, wheel, `SHA256SUMS` and Sigstore bundle together from the exact RC.12 release page. The latest isolated Ubuntu rehearsal verified quorum loss, exact-proposal restart and four keyless height-14 restores of the released fixtures. [RC.12 downloads](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.12) · [Ubuntu rehearsal](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13#issuecomment-7461343902) · [Guide correction](https://github.com/MontrealAI/CRYPTOGENESIS/pull/97)

| Acceptance item | Record from the authorized site |
| --- | --- |
| Enrollment | Signed roster and proof of possession for the four identities, the authorized chain and checkpoint, the topology and transport pins, and the installed source and package fingerprints. Use the operator’s established trusted channel. |
| Signing continuity | One live signer per identity and its journal continuity. For an authorized replacement, fence the incumbent before the identity moves. Preserve the earlier signing histories and backups. |
| Independent observation | The separately administered observer’s enrolled transport credential and independently retained checkpoint. Record its observed certified progression, interval and any gaps. |
| Active services and backup | Actual service and hourly timer state, independently observed advancing certified checkpoints, and the successful scheduled backup’s time and public archive digest. |
| Recovery and decision | Fresh keyless recovery from the scheduled archive against the observer’s independent checkpoint. Retain the signed readiness and restore receipts and the applicable independent commissioning decision. |

After the scheduled backup has completed, collect the point-in-time evidence with the qualified Python environment containing the [authenticated RC.12 wheel](RC12-DISTRIBUTION.json). Install the pinned runtime dependencies required by the site genesis, including the Compute dependencies for any Compute-enabled history. Use the enrolled role, site genesis, actual backup root and the approved observer freshness objective from the operator guide. `PIN_FILE` is the independently retained checkpoint from the separately administered observer. Copy it once so both receipts refer to the same checkpoint even if the live pin is advanced between checks. The capture writes to a new private directory. Use it once for each applicable operator role. Set `MIRROR_ROOT` only if the enrolled observer uses a different directory from the default shown below.

```sh
(
  set -eu
  umask 077
  receipts="$(mktemp -d "${TMPDIR:-/tmp}/sovereign-rc12-receipts.XXXXXXXX")"
  printf 'Receipt directory %s\n' "$receipts"
  cp -- "$PIN_FILE" "$receipts/checkpoint.json"
  mirror_root="${MIRROR_ROOT:-/var/lib/sovereign-history-input/$ROLE}"

  "$PYTHON" -IB -m qualification.testnet_history_ops readiness \
    --role "$ROLE" --directory "$mirror_root" \
    --genesis "$INPUT/genesis.json" --archive-root "$ARCHIVE_ROOT" \
    --pin "$receipts/checkpoint.json" --max-poll-age "$MAX_POLL_AGE_SECONDS" \
    > "$receipts/readiness.json" 2> "$receipts/readiness.stderr"

  "$PYTHON" -IB -m qualification.testnet_history_ops recover \
    --archive-root "$ARCHIVE_ROOT" --pin "$receipts/checkpoint.json" \
    --observer "$receipts/observer" \
    > "$receipts/recovery.json" 2> "$receipts/recovery.stderr"

  cd "$receipts"
  sha256sum checkpoint.json readiness.json recovery.json > SHA256SUMS
)
```

Use the timer and backup service records to identify the successful scheduled invocation that produced the archived checkpoint. Retain failed checks and their error output. The readiness and recovery outputs cover the local check and the exact replay. Attach the separate operator and observer statements for custody, independently observed progress and recovery review. Apply the December 6 controlled valueless policy and obtain its independent site review and integrated owner acceptance. Continue monitoring and reliability qualification according to the risks and service objectives of the deployment. Keep credentials, operator network details and keys in the established channel. The public docket can retain signed redacted receipts or their digests. [Controlled launch policy](RC12-CONTROLLED-LAUNCH-POLICY.md) · [Review docket](https://github.com/MontrealAI/CRYPTOGENESIS/issues/69)

The collection procedure passed with the public RC.12 wheel and an existing certified valueless history.
Readiness and keyless recovery remained bound to block 10 when the observer pin advanced to block 11
between the commands. The verifier refused a substituted checkpoint before recovery. Service and clock
responses in this local test were fixtures. [Collection check receipt](RC12-HANDOFF-REPLAY.json)

## Français

Le profil contrôlé de la RC.12 utilise quatre identités autorisées et un quorum de trois votes. Le compte rendu Ubuntu couvre le diagnostic de l’exécutable public et la restauration d’une copie de sauvegarde sans clés au bloc 3. L’essai distinct à cinq blocs utilise quatre processus jetables sous une seule administration. Les preuves du site, la revue indépendante et l’acceptation du propriétaire sont requises par la [politique du 6 décembre](RC12-CONTROLLED-LAUNCH-POLICY.md).

Le guide bilingue intégré à la trousse publiée renvoie à la RC.7. Téléchargez la trousse d’exploitation, le paquet wheel, le fichier `SHA256SUMS` et l’attestation Sigstore depuis la même page RC.12. La répétition Ubuntu isolée la plus récente a vérifié la perte du quorum, la reprise de la proposition exacte et quatre restaurations sans clés au bloc 14. [Téléchargements RC.12](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.12) · [Répétition Ubuntu](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13#issuecomment-7461343902) · [Correction du guide](https://github.com/MontrealAI/CRYPTOGENESIS/pull/97)

Consigner la liste signée des quatre identités, la preuve de possession, les paramètres de transport, le point de contrôle de confiance et les empreintes des logiciels installés. Maintenir un seul signataire actif par identité et conserver les journaux et les sauvegardes existants. L’observateur sous administration distincte atteste la progression certifiée et fournit son propre point de contrôle.

Après la sauvegarde planifiée, exécuter les commandes ci-dessus avec le paquet RC.12 authentifié et les dépendances épinglées requises par la genèse du site. Les deux contrôles partagent une seule copie privée du point de contrôle indépendant. La restauration sans clé se fait dans un nouveau répertoire. Associer les résultats aux relevés du service et de la minuterie qui identifient la sauvegarde planifiée. Conserver les refus et les messages d’erreur. Soumettre les reçus signés et caviardés ou leurs empreintes par le canal prévu. [Guide Ubuntu français](https://github.com/MontrealAI/CRYPTOGENESIS/blob/86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa/docs/UBUNTU-TESTNET-SERVICES-FR.md) · [Revue de mise en service](COMMISSIONING-EQUIVALENCE-REVIEW.md)

L’essai local avec le paquet RC.12 public et un historique certifié a restauré le bloc 10 tandis que
le point de contrôle de l’observateur passait au bloc 11 entre les commandes. Un point de contrôle
substitué a provoqué un refus avant la restauration. L’état des services et la synchronisation de
l’horloge étaient simulés. [Reçu de l’essai](RC12-HANDOFF-REPLAY.json)
