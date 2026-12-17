# NODE ∞ · Proof Mirror · Miroir de preuves

**mirror2 · Unsigned TEST candidate · Candidat TEST non signé.** [Start a Proof Mirror / Démarrer un miroir de preuves](START-HERE.md) · [New review inputs](review.json) · [Earlier mirror1 checksum](ZIP.sha256) · [Earlier mirror1 measurements](evidence.json) · [Placement](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184) · [Evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188)

The optional private service stores the original public raw CIDs in Helia 7.2.1. It uses the NODE proof protocol over libp2p and Circuit Relay v2. It offers an operator-only Unix socket for an approved HTTPS gateway. It does not join a public IPFS DHT, advertise arbitrary pins or accept uploads. Keep the private dashboard separate. Wallet users install nothing.

Le service privé facultatif conserve les CID publics d’origine avec Helia 7.2.1. Les pairs utilisent libp2p et Circuit Relay v2. Seule une passerelle HTTPS autorisée peut relayer les preuves du connecteur Unix privé. Aucun accès public à l’administration, aucun téléversement ni publication automatique sur le réseau IPFS mondial. Rien à installer pour le portefeuille.

## How proofs become visible / Quand les preuves sont accessibles

1. The operator pins the TEST chain, a verified checkpoint, the directory policy and provider placement independently. Signed routes and GossipSub announcements only locate candidates.
2. A local native process verifies the authenticated chain, profile, checkpoint authority, certificates, execution and exact settlement bytes. It requests bounded raw objects by CID. A single Helia blockstore holds new objects while SQLite tracks reservations. Only a committed, verified prefix is eligible for reads. A repair must restore the expected CID before service resumes.
3. On restart the process replays retained proofs before serving. Within a running session it processes only new blocks. Selected proofs keep the entire verification prefix through the chosen receipt height. Original v1 roots are reconstructed on request while they fit the historical format. Subsequent linked blocks use fixed-size references.
4. Full storage pauses intake. The outbound transfer reserve allows retained reads until the total daily payload allowance is exhausted. Use actual host limits for wire traffic, storage overhead and backup costs. The dashboard distinguishes a running service from a recent successful delivery. Neither proves public reachability.

Les annonces indiquent où chercher. La vérification native précède toute publication. Après redémarrage, le processus vérifie de nouveau les données locales. Ensuite, il applique uniquement les nouveaux blocs. Les preuves choisies incluent le préfixe nécessaire. Si le stockage est plein, les lectures restent possibles dans la limite du budget quotidien. La présence du service ne garantit pas l’accès par Internet.

## Availability under a host loss / Perte d’un hôte

Run `node test_survival.mjs` for synthetic controls. Run `node check_survival.mjs /private/plan.json` only on a redacted local placement inventory. Use the [test schema](test_survival.mjs). Each host has anonymous host, operator, power and network labels, seats and a fullMirror flag. List every required intermediary in a path, with the full proof copy last for direct and relay paths. Include storage and shared admission dependencies. Only list alternate admission paths if exclusive fencing and authorized failover are established. Test every host and each shared domain. Exit 2 indicates uncovered losses.

The linked1 profile accepts only the fixed three-seat voting set. Its single-seat losses cannot all pass. A scenario can describe hypothetical alternatives, never approve changed rules. An omitted dependency or mistaken independence can invalidate any result. Do not treat the output as acceptance. For each real outage, observe certified payment, old CID by direct and relayed paths, fresh discovery, cold wallet verification and recovery after restoration. Record the exact build and redacted observations in #188. Never auto-stop an operating host.

Le calcul retire tour à tour chaque hôte, opérateur, alimentation et réseau. Le profil linked1 exige ses trois sièges. Toute autre hypothèse reste une simulation. Après autorisation, vérifier chaque arrêt physique, le reçu d’origine et un nouveau paiement certifié avant de conclure à la continuité.

## Rebuild / Reconstruire

Use Debian 13 amd64, Python 3.12.16 with zlib 1.4, Node 24.24.0 and npm 11.21.3. In this folder, BEACON is the authenticated [Beacon 1](../../beacon/README.md) ZIP. Use an approved local npm cache. The deterministic builder checks the Beacon ZIP, four retention source hashes and a manifest of 8,531 dependency files. It omits npm-generated metadata and links. The archive includes the lockfile and 287 platform packages plus Beacon's own inventory. No install script or paid service is needed to assemble it.

Partir de l’archive authentifiée Beacon 1 et du cache npm local approuvé. Le constructeur contrôle les empreintes des sources et des dépendances. Exécuter les commandes dans ce dossier, puis suivre le guide bilingue pour une installation isolée.

~~~sh
set -eu
umask 077
ZIP=SOVEREIGN-NODE-TEST-mirror2-UNSIGNED.zip
(cd ../retention && npm ci --offline --ignore-scripts --no-audit --no-fund)
python -I -B build.py "$BEACON" ../retention "$ZIP"
python -I -B build.py "$BEACON" ../retention "second-$ZIP"
cmp "$ZIP" "second-$ZIP"
sha256sum "$ZIP"
~~~

The unsigned mirror is a separate role. Its digest is outside the existing payment distribution statement. Changing that statement or authorizing a deployment requires a separate decision. The signing and operating roles remain unassigned.

Le miroir reste hors de l’attestation de distribution des paiements. L’autorisation de signature et l’affectation des exploitants sont en attente.

## Verify the downloaded bytes / Vérifier le téléchargement

After an isolated installation, APP points to the installed directory. The optional browser test uses a local Chromium executable supplied by TEST_CHROMIUM. It opens the disabled panel in English and French. The hosted Linux check uses the repository's separate [11-block fixture](../../beacon/evidence/h11.json.xz) with the existing private socket test, signed local route discovery, archived GossipSub hints, direct and relayed reads. That fixture has a different receipt. Its transport test does not invoke the native ledger.

For the long test, HIST must be the previously authenticated **closed** h516 public-proof ZIP held by the evidence custodian. It is excluded from the kit. The extractor checks its exact hash and all original CIDs and derives the block-11 prefix of that same history. FIXTURE must be a new absolute path. Do not send an archive to a field participant. The local test signs ephemeral routing metadata only. Never reconstruct signers.

Pour l’essai long, utiliser exclusivement la copie d’archive h516 authentifiée et conservée par le responsable des preuves. Les deux historiques de onze blocs sont distincts. Ne transmettre aucune archive à un participant à l’essai terrain. Aucun signataire de la chaîne n’est nécessaire.

~~~sh
python -I -B test_dashboard.py "$APP"
python -I -B prepare_fixture.py "$HIST" "$FIXTURE"
sh "$APP/run.sh" check "$FIXTURE" "$FIXTURE/pins.json" \
  43cb86ccae2644a9236e4d06f00a4ce89a955111b61c8edf72853c3cb3e0354c \
  "$FIXTURE/target-516.json" dcd46f1189f26c785b153aa0d5ca70e70883863e1653da80ea6b10e292e92d89 \
  bafkreif3xuekimohffvbcnsmcotclwrgdvv6o7nau2hzix4oleqpngziri \
  bafkreicgr3p6p2b4q6rfpt76h2q363t4sj37bcgvlbrumeilycveidkbsu
sh test_repair.sh "$APP" "$FIXTURE"
sh test_recovery.sh "$APP" "$FIXTURE"
~~~

The following measurements apply only to [mirror1 at 2e47547](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7786519924). The local suite interrupted intake after a quota pause, resumed from reserved CIDs, audited 516 blocks, tested two repair failures, copied the stopped store to a clean location, removed the temporary original, and reverified from the backup. The zero-space test injects a filesystem reading. The performance counters cover the entire local recovery suite, including the backup, second replay and negative tests. Maximum child RSS is the largest single process reported by getrusage. These times measure native work in this environment.

The installed peer test used a signed directory served over loopback HTTP. It started a fresh subscriber for each route, stopped the source peer, read nine objects directly, reopened the retained history with all source reads refused and recovered the same nine objects through a relay. A separate native verification process checked each set. The test harness invokes the installed modules. It does not test an assigned HTTPS operator, physical outage, a real reboot or a newly produced block.

Le test de reprise simule un volume sans espace libre. Les mesures couvrent la suite locale. Les deux voies de transport ont reproduit le même règlement historique sur une seule machine. L’arrêt physique, la relève HTTPS, la croissance en direct et le lendemain sans intervention restent à vérifier sur les sites affectés.
