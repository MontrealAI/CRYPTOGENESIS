# SOVEREIGN Ω ∞ · One private TEST room / Une salle TEST privée

**Engineering review only.** All funds are valueless. No Community payment link or operational installer is available here. Loss of this machine stops finality and may remove access to the history. Keep every existing NODE, receipt and room. Leave public access off.

**Pour examen technique seulement.** TEST sans valeur. Une panne de cet ordinateur interrompt la certification et peut rendre les preuves inaccessibles. Conservez les NODE, les reçus et les salles existantes. Aucun accès public.

[Exact build inputs](manifest.json) · [Results and failures](RESULTS.md) · [Private guest](../single_host/GUEST.md) · [Operational handoff](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184) · [Evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188)

## What runs together

The static EN/FR site has no write handler. A browser checks the locally supplied trust digest and signed route records. It verifies native history and current authority before enabling payments. The direct gateway and replaceable HTTPS relay share one exclusive admission process. Its loss stops admission. The directory keeps a persistent key and version floor. This lab supplies trust to a known browser build. It cannot establish the authenticity of software downloaded from an untrusted replacement website.

A separate process receives new heads over loopback GossipSub. It verifies each new block against the original chain and the applicable pre-block roster. A direct libp2p route carries the first four heights, then a replacement Circuit Relay v2 carries subsequent objects. A separate local Helia process ingests only the observer's verified public output. The proof listener cannot issue turns or serve a live feed. A stopped and reopened copy has no source path. Only a verified historical receipt can be reported from that copy.

**En français.** Le site statique n’accepte aucune écriture. Les deux voies HTTPS utilisent la même file d’admission. La découverte et les annonces ne prouvent aucune transaction. Le NODE vérifie les certificats avant de conserver les preuves publiques dans Helia. Une preuve historique ne permet jamais de dépenser un ancien solde. La simulation utilise un seul compte système et un seul hôte.

## Verify the recorded history offline / Vérifier les reçus hors ligne

Use the reviewed code and checked lab reader described below. The following commands replay the public graph with signing disabled, rebuild the 11 original manifest CIDs and compare all transaction IDs. They do not start a browser, a listener or a new ledger service.

~~~bash
sha256sum -c SHA256SUMS
python -I -B verify_history.py "$APP"
~~~

Le contrôle reconstruit les onze liens de reçus sans signataire et sans connexion au réseau. Il ne donne aucun solde disponible.

## Reproduce safely / Reproduire en sécurité

Use a separate disposable Debian 13 amd64 lab. Never run these exercises in the Founder’s guest, point them at an existing room or reuse their signing state. Use the [build instructions](../single_host/README.md), [pinned reader prerequisites](../quorum/challenge/network/START-HERE.md) and a checked out review commit. Verify the source commit through the repository before checking local hashes. The existing mirror2 readback checks the exact installed files. It provides no independent signature. For operational distribution follow [the separate authentication requirements](../archive_trial/README.md).

Set BUILD to the output of prepare.sh and APP to the isolated, checked mirror2 lab installation. Use absolute physical paths, an ordinary account and a dedicated encrypted scratch volume with sufficient space. Run one exercise at a time. No public DNS, router changes, tunnel, account or hosted pinning service.

~~~bash
set -eu
umask 077
: "${BUILD:?}" "${APP:?}" "${SCRATCH:?}"
sha256sum -c SHA256SUMS
work=$(mktemp -d "$SCRATCH/room.XXXXXXXX")
mkdir "$work/temp"
export TMPDIR="$work/temp"
python -I -B -u combined.py --fresh-lab "$work/live" "$BUILD/fronts" \
  "$BUILD/builds/candidate/web" "$APP" "$BUILD/private/chromium"
python -I -B cold.py "$APP" "$work/live"
python -I -B ../quorum/challenge/audit.py "$APP" "$work/history.json.xz" --from-run "$work/live"
~~~

The four-seat lab uses the existing challenge worker. The second exercise, reboot_trial.py, uses the released three-seat Debian kit. It tests two signer process lifetimes. It has no system reboot capability. Its distinct history cannot complete an interrupted four-seat trial. To reproduce the separate diagnostic on a sufficiently provisioned disposable guest, use a fresh location.

~~~bash
python -I -B -u reboot_trial.py --fresh-lab "$work/kit" "$BUILD/fronts" \
  "$BUILD/builds/candidate/web" "$APP" "$BUILD/private"
python -I -B cold.py "$APP" "$work/kit"
~~~

**Confidentialité.** Ces répertoires temporaires contiennent des secrets de simulation. Ne partagez jamais le dossier de travail, les journaux de signature, les profils, les demandes, les clés ou une sauvegarde. Les deux essais ont des identités distinctes. N’importez aucun état de laboratoire. Le second essai relance des processus sans redémarrer la machine.

## Recovery and limits / Reprise et limites

- Three grants of 100 TEST plus 14 each cost the sponsor 342 TEST. Transfers cost 9 each. The rehearsal has a configured limit of 12 blocks, including activation. These settings are inadequate for a permanent public faucet. Recover by the original ID. Never create a second payment to resolve an uncertain result.
- An expired witness, loss of quorum or a stopped intake must leave spending unavailable. Verify the earlier receipt against the original trust anchor. Reconcile the pending ID on the same chain. Treat a clock regression, divergent tip, loss of a journal, unsealed shutdown or disk exhaustion as a stop condition. Preserve the last verified checkpoint and keep signing off until exclusive custody and continuity are proven.
- The 64 MiB settings cover proof payloads per test store. The two 8 MiB header indexes, working storage, private state, backups and network overhead are separate. This lab does not enforce a provider bill. The 516-block archive remains separate and closed. Never reconstruct its signers.
- En cas de panne, suspendez les écritures, conservez le dernier bloc vérifié et recherchez l’identifiant d’origine. Ne signez pas un deuxième paiement. En cas d’arrêt incomplet, de preuve contradictoire ou de journal manquant, ne redémarrez aucun signataire. Les plafonds locaux ne garantissent pas les coûts du fournisseur.

## Actual deployment

The Founder retains sole guest custody. See [host preflight](../single_host/README.md) and [installation and incident steps](../single_host/GUEST.md) for the original private guest profile. This combined harness is not a guest service upgrade. Keep all listener ports private. A separate route decision, accepted zero-overage limits including backups and traffic, real guest lifecycle, independently authenticated alternate entry and physical device checks are outstanding. [Transport choices and C$0 requirements](../quorum/challenge/network/START-HERE.md) apply. Check the official Pages content and existing receipt links before any future promotion.
