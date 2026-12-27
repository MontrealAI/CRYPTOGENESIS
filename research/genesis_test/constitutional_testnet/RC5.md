**Historical RC5 / Historique RC5** · Use the [frozen RC5 checkout](https://github.com/MontrealAI/CRYPTOGENESIS/tree/3ec4044619b87d95d52961aec5dfd2be337aa08d) for these pins.
For the guarded wallet use [RC6](INSTALLED.md). Pour le portefeuille protégé, consultez la procédure RC6.

# SOVEREIGN Ω · 8.8.8rc5 · LIGHT + Constitutional TEST

**Inactive review / Examen hors ligne**  
One source revision, two separate TEST histories. No operational record,
signer, new monetary origin or automatic service start is included.

Une révision du code, deux historiques TEST distincts. Ce dossier ne contient
aucun journal opérationnel ni signataire. Il ne crée aucune origine monétaire
et ne lance aucun service.

## Reproduce the candidate / Reproduire le candidat

1. Check the exact Git commit and tree against the review record. The
   [first combined build](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52038913285/job/160902794974)
   is a measurement of the wheel inputs. Verify the final revision separately.
   Comparez le commit et l’arborescence à la révision examinée. La première
   compilation mesure les entrées du paquet. Vérifiez la révision finale séparément.
2. Follow [INSTALLED.md](INSTALLED.md) on a clean host with the locked tools.
   Check the TEST digest against the reviewed source before installation.
   The ordinary comparison package stays local.
   Sur un hôte propre, suivez le guide et vérifiez le paquet TEST avant de
   l’installer. Le paquet de comparaison ordinaire reste local.
3. Inspect the [two-runner delivery](../../../.github/workflows/v888-rc5-inputs.yml).
   The receiver checks the source, tree, size, SHA-256 and manifest, rebuilds
   the wheel and compares all bytes before installing offline. It runs the
   reviewed field tests on the installed modules. Both runners have common
   administration. A review artifact expires and carries no release approval.
   Le second hôte contrôle la source, l’arborescence, la taille, le SHA-256
   et le manifeste. Il recompile le paquet, compare chaque octet et effectue
   les essais sur l’installation hors ligne. Les deux hôtes ont la même
   administration. L’archive temporaire ne constitue aucune autorisation.
4. Use the [isolated recovery workflow](../../../.github/workflows/constitutional-testnet-qualification.yml)
   for the observer, source-loss, native replay, IPFS and browser checks.
   Compare the two observer builds **within the same revision**. The OCI
   revision label changes when the commit changes. Inspect [the timing
   regressions](test_recovery_regression.py) and [their original
   trace](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52007395041/job/160801456692).
   Run the following in the same shell after step 1 of INSTALLED.md. Keep
   the absolute paths to the source and to the pinned build environment.
   Vérifiez les deux images pour la **même révision**. L’étiquette OCI varie
   selon le commit. Contrôlez les essais de reprise et leur chronologie dans
   le même terminal après l’étape 1 du guide. Conservez les chemins absolus
   du code et de l’environnement de compilation vérifié.

```sh
set -eu
: "${Q:?Complete step 1 / Terminez l’étape 1}" "${WORK:?Missing builder / Environnement absent}"
PY="$WORK/builder/bin/python"
test -x "$PY"
"$PY" -B -m unittest discover -s "$Q" -p 'test_recovery_regression.py' -v
"$PY" -B "$Q/test_build_installed.py" -v
```

The wheel is an offline observer. Its SHA-256 is
`dc740950a2ef6c606044b13aeca1a5591d414716cc8de8f9b132ce61b30eb825`.
Before unpacking anything, use [verify_delivery.py](verify_delivery.py) from
a trusted checkout. Set `ZIP` to the downloaded file, `SOURCE` to the
independently reviewed commit and `ARCHIVE_SHA256` to the ZIP digest from its
exact build record. Matching these values establishes package identity only.
A successful check returns `authority=NONE`.

Avant toute extraction, lancez le contrôle depuis une copie vérifiée du code.
Indiquez le chemin du fichier ZIP, le commit vérifié séparément et l’empreinte
SHA-256 de l’archive publiée dans le journal de cette compilation. Le contrôle
identifie le paquet sans autoriser de lancement.

```sh
"$PY" -ISB "$Q/verify_delivery.py" "$ZIP" --source "$SOURCE" --sha256 "$ARCHIVE_SHA256"
```

The delivery also includes a source inventory for the console, LIGHT trials
and planner. Set `DELIVERY` to the absolute path of the unpacked review
artifact. Verify its source and inventory independently first. These tools need their
source files, including the Compose configuration and example datasets.
Use authenticated source for operator tooling. No controller is packaged.

Le paquet Python est un observateur hors ligne. L’inventaire permet de vérifier
les fichiers de la console, des essais LIGHT et du planificateur dans la
révision exacte. Ces outils exigent les fichiers sources, dont la configuration
Compose et les exemples. Vérifiez l’origine du code avant toute utilisation.
Aucun contrôleur n’est inclus dans la livraison. Affectez à `DELIVERY` le
chemin absolu du dossier extrait. Vérifiez d’abord sa provenance et son
inventaire de façon indépendante.

```sh
: "${DELIVERY:?Set the absolute delivery path / Chemin absolu du dossier extrait requis}"
case "$DELIVERY" in /*) ;; *) exit 1 ;; esac
(
  cd "$(git -C "$Q" rev-parse --show-toplevel)"
  test "$(git rev-parse HEAD)" = "$(cat "$DELIVERY/SOURCE")"
  test "$(git rev-parse 'HEAD^{tree}')" = "$(cat "$DELIVERY/TREE")"
  sha256sum -c "$DELIVERY/SOURCE-FILES.sha256"
)
```

## LIGHT · EN / FR

Follow the pinned input verification and disposable procedures in these
workflows. All LIGHT tests use public software inputs and temporary test
state. No evidence belongs to the original Community wallet.

Suivez la vérification des entrées et les procédures isolées de ces essais.
Les données temporaires ne permettent aucune conclusion sur le portefeuille
Community d’origine.

| Test | Evidence / Preuve |
| --- | --- |
| [16 actors](../../../.github/workflows/light-actor-trial.yml) | Lost proposer and witness, second reader / Perte du proposant et d’un témoin, deuxième lecteur |
| [Host replacement](../../../.github/workflows/light-public-host-recovery.yml) | Public receipts after publisher exit / Reçus publics après l’arrêt de l’éditeur |
| [Witnesses](../../../.github/workflows/light-native-restore.yml) | Encrypted test journals and duplicate refusal / Journaux d’essai chiffrés et refus des doublons |
| [Interrupted grant](../../../.github/workflows/light-grant-match.yml) | Match the exact original registration / Vérification de la demande d’inscription exacte |
| [Storage](../../../.github/workflows/light-peer-receipts.yml) | Peer reservations and lost replies / Réservations entre onglets et réponses perdues |
| [Separate stores](../../../.github/workflows/light-replay-display.yml) | Current balances across two HTTPS origins / Soldes à jour sur deux origines HTTPS |
| [Browser restart](../../../.github/workflows/light-browser-restart-review.yml) | Renewed receipts on cold start / Reçus renouvelés après redémarrage |
| [Expiry](../../../.github/workflows/light-expiry-reentry.yml) | Idle wallet expiry and return / Expiration et retour au portefeuille |
| [Lock](../../../.github/workflows/light-preflight-lock.yml) | No reservation while busy / Aucune réservation sous verrou occupé |
| [Overlapping actions](../../../.github/workflows/rc5-simultaneous-visitors.yml) | Four payment drafts, two delayed replies and independent reads / Quatre brouillons, deux réponses retardées et relectures distinctes |
| [STOP](../../../.github/workflows/test-fleet-preview.yml) | Persistent shutdown across recreation / Arrêt maintenu après recréation |

## Controller handoff / Relève opérationnelle

The earlier PUBLIC-WINDOW.md is historical. Its launch instructions and
expired cleanup dates do not apply. The [one-use restore](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8079481015)
was consumed. The [recorded STOP and cleanup](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-8107614961)
require a fresh readback by the existing controller. A prior single-host
rehearsal cannot verify the current disks or an independent backup.

Le guide PUBLIC-WINDOW.md est historique. N’exécutez pas ses commandes
d’ouverture. Les anciennes échéances ne sont plus valides et la restauration
unique a déjà servi. Le responsable actuel doit relire les protections
d’arrêt et de nettoyage. Un essai antérieur sur une seule machine ne vérifie
ni les disques actuels ni une sauvegarde indépendante.

- Preserve the original H5 chain and the pending 25 TEST starter grant request. Follow the
  [incident procedure](../browser_visitor_service/renewal_review/INCIDENT.md).
  Reconcile certified history, the original browser request, sponsor nonce,
  signer journals and retained locks. Unknown dispatch stays on hold.
  Never resubmit, clear a hold or replay the spent restore.
- Only the existing controller and custodian can verify durable recovery,
  fencing, fresh witness quorum, STOP, cleanup, remaining resources and
  trusted HTTPS readback on the original origin. Confirm the bilingual
  visitor journey, receipt and recovery on a separate device before opening.
- The [Constitutional field record](../../../qualification/v888_evidence/FIELD.md)
  requires its own approved instrument, independent custody and commissioned
  evidence. Never relabel rehearsal records as field results.

Conservez l’historique H5 et la demande initiale de 25 TEST. Rapprochez
l’historique certifié, la demande du navigateur, le numéro de séquence du
commanditaire, les journaux et les verrous. En cas de doute, maintenez le
blocage. Ne relancez aucune demande et ne réutilisez pas la restauration
déjà consommée.

Le responsable actuel et le dépositaire doivent vérifier la reprise durable,
l’exclusion des anciens signataires, le quorum renouvelé, l’arrêt, le
nettoyage, les ressources et la lecture HTTPS de l’origine initiale.
Confirmez le parcours bilingue, le reçu et la reprise sur un autre appareil.
Le réseau constitutionnel exige son propre instrument approuvé, une garde
indépendante et des observations réelles. Un essai isolé ne peut les remplacer.
