# SOVEREIGN Ω · TEST operator preview / Aperçu opérateur

**No live deployment.** Local control of two independent runner processes. No ledger creation, signing, native runner, automated release approval, public wallet, AWS provisioning or recovery of real keys is included. A green process check cannot establish finality. Keep both releases locked pending independent review.

**Aucun déploiement public.** Commande locale de deux processus distincts. Ce paquet ne crée aucune chaîne, ne signe rien et ne fournit ni moteur natif, ni approbation automatique, ni portefeuille public, ni déploiement AWS, ni récupération des clés réelles. Un processus actif ne prouve aucun règlement. Garder les deux versions verrouillées en attendant une vérification indépendante.

## Laboratory / Laboratoire

Run from this directory with Python 3.12, Node and cryptography installed. The restoration drill uses a disposable key and synthetic SQLite only. It does not establish operational backup readiness.

Exécuter depuis ce dossier avec Python 3.12, Node et cryptography. La restauration emploie une clé jetable et une base SQLite fictive. Les sauvegardes opérationnelles restent à qualifier.

```sh
python3 -B -m unittest -v
python3 -B restore_drill.py
node --check app.js
```

## Locked preview / Aperçu verrouillé

On a disposable Linux Docker host with Compose, set BASE to an independently verified python:3.12-slim image including its @sha256 digest. Keep both manifest variables unset. Use a fresh directory and separate credentials. Run only on a trusted host. Never forward these ports to the Internet.

Sur un hôte Linux Docker jetable avec Compose, définir BASE avec une image python:3.12-slim vérifiée indépendamment, empreinte @sha256 incluse. Laisser les deux variables de manifeste vides. Utiliser un dossier neuf et des jetons distincts. Réserver ces ports à la machine de confiance.

```sh
set -eu
umask 077
mkdir runtime
for n in community-00001 constitutional-v333
do
  mkdir -p "runtime/$n/release"
  openssl rand -hex 32 > "runtime/$n/operator"
  sudo chown 65532:65532 "runtime/$n/operator"
done
docker compose config --quiet
docker compose up --build -d
```

Community http://127.0.0.1:8781 · Constitutional http://127.0.0.1:8782

Enter the corresponding local operator token once per action. LAUNCH persists intent. Recovery requires the same pinned intent. STOP persists before shutdown. A STOP file in the state volume blocks execution. Exit 75 permits five bounded retries per supervisor session. Other exits latch HOLD. Investigate before STOP and a fresh launch. Preserve volumes. Never use down -v.

Saisir le jeton local correspondant pour chaque action. LANCER conserve l’intention. RÉTABLIR exige la même empreinte. ARRÊTER inscrit l’arrêt avant de quitter. Un fichier STOP dans le volume bloque l’exécution. Le code 75 autorise cinq reprises par session. Tout autre code bloque la reprise. Examiner la cause avant un arrêt et une relance. Conserver les volumes. Ne jamais utiliser down -v.

## Integration contract / Contrat d’intégration

Release inputs under each runtime/<network>/release directory are manifest.json, identities.json and a single executable runner. Review operator_service.verify for exact fields. Identity groups contain SHA-256 fingerprints of canonical public keys by role. Run the offline check below using independently authenticated manifest pins. It checks declared identities only. Compose does not enforce this paired check.

Chaque dossier runtime/<réseau>/release attend manifest.json, identities.json et un exécutable runner. Voir operator_service.verify pour les champs exacts. Les groupes contiennent les empreintes SHA-256 des clés publiques canoniques par rôle. Fournir des empreintes de manifestes authentifiées indépendamment. Cette vérification hors ligne porte sur les identités déclarées seulement. Compose ne l’impose pas.

```sh
python3 -B pair.py "$LIGHT_SHA256" "$CONSTITUTIONAL_SHA256"
```

Before enabling any runner, enforce signed provenance, governance, verified zero cost through shutdown, independent STOP, encrypted restore, exclusive custody leases and anti-rollback outside this supervisor. Digest fields alone prove none of these. Runner must remain foreground, handle TERM, stop independently at deadline, authenticate resumed history and fail closed on ambiguity. Do not place signing keys in the supervisor. Keep Community at its original Genesis and certified H5 or later. Reconcile prior grants before admission. Constitutional needs its own approved Genesis and disjoint custody. Never use real SOV.

Avant activation, imposer hors du superviseur la provenance signée, la gouvernance, le coût nul vérifié jusqu’à l’arrêt, un arrêt indépendant, une restauration chiffrée, l’exclusivité de signature et la protection contre le retour en arrière. Les empreintes seules ne prouvent rien de cela. Le moteur doit rester au premier plan, traiter TERM, respecter sa propre échéance, authentifier l’historique et se bloquer en cas de doute. Aucune clé de signature dans le superviseur. Conserver la Genèse de Community et le bloc certifié 5 ou ultérieur. Rapprocher les demandes de TEST avant réouverture. Le réseau constitutionnel exige sa propre Genèse approuvée et une garde distincte. Aucun SOV réel.
