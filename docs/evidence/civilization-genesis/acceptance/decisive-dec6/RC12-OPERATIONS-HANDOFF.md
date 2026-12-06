# SOVEREIGN Ω · RC.12 commissioning evidence handoff

[Français](#français) · [Owner acceptance](RC12-OWNER-ACCEPTANCE.md) · [Operator docket](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13)

The controlled valueless profile uses four authorized validator identities and a three-vote quorum. Release **470867218** is immutable at `86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa`. Its signed manifest SHA-256 is `25019a9f03a69bb274c15c676adbf396c19a0549964ca85f2a1b22781971684e`. The owner’s Ubuntu report covers the public executable diagnostic and keyless block-3 recovery of a copied archive. The five-block rehearsal covers four disposable processes under one administrator. The actual successor site still awaits commissioning evidence. [RC.12](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.12) · [Ubuntu runbook](https://github.com/MontrealAI/CRYPTOGENESIS/blob/86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa/docs/UBUNTU-TESTNET-SERVICES.md) · [Isolated rehearsal](RC12-ISOLATED-QUORUM-REHEARSAL.json)

| Acceptance item | Record from the authorized site |
| --- | --- |
| Enrollment | Signed roster and proof of possession for the four identities, the authorized chain and checkpoint, the topology and transport pins, and the installed source and package fingerprints. Use the operator’s established trusted channel. |
| Signing continuity | One live signer per identity and its journal continuity. For an authorized replacement, fence the incumbent before the identity moves. Preserve the earlier signing histories and backups. |
| Independent observation | The separately administered observer’s enrolled transport credential and independently retained checkpoint. Record its observed certified progression, interval and any gaps. |
| Active services and backup | Actual service and hourly timer state, independently observed advancing certified checkpoints, and the successful scheduled backup’s time and public archive digest. |
| Recovery and decision | Fresh keyless recovery from the scheduled archive against the observer’s independent checkpoint. Retain the signed readiness and restore receipts and the applicable independent commissioning decision. |

The enrolled operator can collect the signed-site inputs and service status through the authenticated RC.12 operator kit. Once the real timer has completed, run the existing readiness checker with the enrolled role, site genesis, actual archive and observer’s trusted pin. Use the site’s approved freshness objective. Run recovery under a fresh destination so the certified source archive and signing journals are preserved.

```sh
"$PYTHON" -IB qualification/testnet_history_ops.py readiness \
  --role "$ROLE" --directory "/var/lib/sovereign-history-input/$ROLE" \
  --genesis "$INPUT/genesis.json" --archive-root "$ARCHIVE_ROOT" --pin "$PIN_FILE" \
  --max-poll-age "$MAX_POLL_AGE_SECONDS"

"$PYTHON" -IB qualification/testnet_history_ops.py recover \
  --archive-root "$ARCHIVE_ROOT" --pin "$PIN_FILE" --observer "$RESTORE_PARENT/observer"
```

A readiness result covers the point-in-time site check. The enrolled duration criteria or an independently accepted prospective equivalent, together with the owner review, govern the launch decision. Keep credentials, operator network details and keys in the established channel. The public docket can retain signed redacted receipts or their digests. [Commissioning review](COMMISSIONING-EQUIVALENCE-REVIEW.md) · [Review docket](https://github.com/MontrealAI/CRYPTOGENESIS/issues/69)

## Français

Le profil contrôlé de la RC.12 utilise quatre identités autorisées et un quorum de trois votes. Le compte rendu Ubuntu couvre le diagnostic de l’exécutable public et la restauration d’une copie de sauvegarde sans clés au bloc 3. L’essai distinct à cinq blocs utilise quatre processus jetables sous une seule administration. Les preuves du site du successeur sont requises pour la décision de mise en service.

Consigner la liste signée des quatre identités, la preuve de possession, les paramètres de transport, le point de contrôle de confiance et les empreintes des logiciels installés. Maintenir un seul signataire actif par identité et conserver les journaux et les sauvegardes existants. L’observateur sous administration distincte atteste la progression certifiée et fournit son propre point de contrôle. Après une sauvegarde planifiée, vérifier le reçu de disponibilité et restaurer l’archive dans un nouveau répertoire sans clés. Soumettre les reçus caviardés ou leurs empreintes par le canal prévu. [Guide Ubuntu français](https://github.com/MontrealAI/CRYPTOGENESIS/blob/86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa/docs/UBUNTU-TESTNET-SERVICES-FR.md) · [Revue de mise en service](COMMISSIONING-EQUIVALENCE-REVIEW.md)
