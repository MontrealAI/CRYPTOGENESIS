# SOVEREIGN Ω NODE ∞ · Private TEST peers / Pairs TEST privés

**Closed pending placement and field checks.** The observer has no listener, signing seat, wallet or submission endpoint. Its ephemeral transport key authenticates a libp2p session. Explicit provider and relay roles require separate operator approval in #184. A route signature permits discovery. A GossipSub message nominates a candidate for native replay. Neither establishes settlement, freshness or a spendable balance.

**Accès fermé en attente des affectations et de l’essai terrain.** L’observateur ne reçoit aucune connexion entrante et n’a ni siège de validation, ni portefeuille, ni interface de paiement. Une clé éphémère identifie sa session libp2p. Le fournisseur de preuves et le relais exigent des affectations distinctes dans #184. Seule la vérification native établit le règlement historique. Une annonce ne certifie aucun solde actuel.

## 1 · Observe / Observer

Use the verified Debian amd64 installation and Node 24.24.0. Run from the directory containing run.sh. BEACON_HOME contains the verified station1 and stream2 installations. STORE is the precreated private directory, mode 0700. Supply absolute paths, independently authenticated file digests and an approved byte quota. Use the same PINS and PIN as the native verifier. Keep the latest accepted target independently, adding `--floor "$TARGET" "$TARGET_SHA256"` on recovery. Never create a second writer for STORE.

Utiliser l’installation Debian amd64 vérifiée et Node 24.24.0. Exécuter les commandes depuis le dossier de run.sh. BEACON_HOME contient station1 et stream2. Créer STORE en mode 0700. Fournir des chemins absolus, des empreintes authentifiées indépendamment et le quota autorisé en octets. Conserver la dernière cible acceptée sur un support indépendant et ajouter l’option --floor lors de la reprise. Un seul processus doit écrire dans STORE.

~~~sh
set -eu
umask 077
export BEACON_HOME
export BEACON_MESH="$BEACON_HOME/station1/research/genesis_test/join/native/multiuser/live/continuous/mesh"
sh run.sh "$STORE" "$PINS" "$PIN" --quota "$BYTES" --observe "$TRUST" "$TRUST_SHA256"
~~~

The trust file is a JSON object. Use the same chain identifier and first manifest CID as PINS. The `allowed` list is local policy. The observer rejects public peer addresses. Up to eight signed routes may be tried. Direct streams are preferred. Circuit Relay v2 is a fallback and reads resume at the object boundary. The default relay has a per-circuit byte allowance. A broken circuit can require a new dial. Track failed reads separately from accepted payload. No bandwidth or cost guarantee follows from these limits.

Le fichier de confiance est un objet JSON. Utiliser le même identifiant de chaîne et le premier CID de PINS. La liste `allowed` limite les adresses autorisées. L’observateur privilégie les connexions directes et reprend par objet via Circuit Relay v2. Le renouvellement du circuit peut exiger une reconnexion. Les limites ne garantissent aucun plafond de facturation.

| Field / Champ | Required value / Valeur requise |
| --- | --- |
| schema | `node-native-trust-1` |
| chain, first | PINS.chain, PINS.cid |
| minimum | Positive directory version floor / Version minimale positive |
| key | Ed25519 public JWK x, unpadded base64url / Clé publique Ed25519, base64url sans remplissage |
| bootstrap | 2–6 independent HTTPS origins serving /beacon.json, no trailing slash / Origines HTTPS indépendantes sans barre finale |
| allowed | 1–32 approved private RFC 1918 IPv4 addresses / Adresses IPv4 privées autorisées |

## 2 · Replace a route / Remplacer une route

The independent directory operator publishes a JSON envelope with `body` and `signature`. Sign the UTF-8 bytes of `encode(body)` from swarm.mjs with the authorized directory key and encode the signature in standard base64. Keep the private key off every service host. The body has exactly the eight fields below. Renew before expiry and increment the version for every change. A replacement route must stay within approved IP policy. Changing trust roots requires a separate authenticated handoff. Preserve the signed directory floor in beacon-routes.json along with the independent history boundary. Never delete it to resolve a conflict.

L’exploitant indépendant publie une enveloppe JSON contenant `body` et `signature`. Signer les octets de `encode(body)` avec la clé d’annuaire autorisée, puis encoder la signature en base64 standard. Garder la clé privée hors des machines de service. Augmenter la version à chaque modification et renouveler avant expiration. Conserver beacon-routes.json et la borne historique indépendante. En cas de conflit, suspendre la reprise et vérifier les références.

| Field / Champ | Required value / Valeur requise |
| --- | --- |
| schema, protocol | `node-native-routes-1`, `/sovereign/test/raw/1.0.0` |
| chain, first | TRUST.chain, TRUST.first |
| version | Positive integer / Entier positif |
| issued, expires | Unix milliseconds, at most six hours apart / Millisecondes Unix, six heures au maximum |
| routes | 1–8 unique multiaddrs / Multiadresses distinctes |

A direct route has form `/ip4/IP/tcp/PORT/p2p/PEER_ID`. For a circuit use the relay address followed by `/p2p-circuit/p2p/PROVIDER_ID`. The final peer signs the GossipSub hint. Scope the directory to the chain and publish no personal or custody data. The observer checks renewal while polling and reading. An expired directory pauses new work. A quiet interval alone cannot establish connectivity.

Pour une route directe, employer la forme indiquée. Pour un circuit, ajouter le suffixe au relais. Le dernier pair signe l’annonce GossipSub. Le logiciel vérifie le renouvellement pendant l’attente et la lecture. Un annuaire expiré suspend la récupération. Une période sans nouveau bloc ne garantit pas la connectivité.

## 3 · Optional services / Services facultatifs

Only after specific placement approval, use station1’s `sh "$BEACON_HOME/station1/field.sh" identity "$IDENTITY"` once per authorized server account. This creates a transport identity, never a validator. Store it outside STORE. Prepare a separate private JSON policy per server with `schema` equal to `node-native-placement-1`, `role` equal to `relay` or `provider`, `peer` equal to that identity’s public ID, `chain`, `first`, `allowed`, and one explicit local `listen` address of form `/ip4/IP/tcp/PORT`. Include this machine and approved connecting peers in allowed. Only the provider may add `via`, a direct relay multiaddr. Authenticate each policy digest independently.

Après affectation explicite seulement, créer une identité de transport par compte autorisé avec la commande ci-dessus. La conserver hors de STORE. Préparer une politique JSON privée par service avec le rôle, l’identifiant public, la chaîne, le CID initial, les adresses approuvées et l’adresse d’écoute exacte. Seul le fournisseur peut ajouter la route `via`. Authentifier chaque empreinte séparément.

Run each role on its assigned host. The provider pipeline replaces the standalone observer there. Feed it exclusively from the local native follower. Its temporary SQLite index admits only CID graphs connected to that follower’s verified history. The operator must isolate the pipe and proof directory. The provider reannounces its latest historical target every 15 seconds so returning observers can catch up. This is never a new block. An end of input stops service.

Exécuter chaque rôle sur son hôte désigné. Le pipeline du fournisseur remplace l’observateur autonome local. Seule la sortie du vérificateur natif local doit alimenter ce pipeline. Isoler ce canal et le dossier de preuves. L’index SQLite temporaire filtre les objets servis. La répétition de la dernière cible toutes les 15 secondes facilite la reprise, sans créer de bloc. La fermeture du canal arrête le service.

~~~sh
node peer/provider.mjs relay - "$IDENTITY" "$POLICY" "$POLICY_SHA256"
~~~

~~~sh
sh run.sh "$STORE" "$PINS" "$PIN" --quota "$BYTES" --observe "$TRUST" "$TRUST_SHA256" |
  node peer/provider.mjs provider "$STORE" "$IDENTITY" "$POLICY" "$POLICY_SHA256"
~~~

Supervise both pipeline processes together. Reserve storage for proof bytes, temporary indexes, filesystem overhead and backups. Independent retention, physical outage, cost enforcement, service restoration and live transactions remain field requirements. This transport does not generate a stream from a validator API. It consumes the native chunk format from an admitted publisher.

Superviser les deux processus ensemble. Prévoir l’espace pour les preuves, les index, le système de fichiers et les sauvegardes. La conservation indépendante, la panne physique, les coûts, le redémarrage et les transactions réelles restent à vérifier sur le terrain. Le transport consomme les objets natifs d’un fournisseur admis. Il ne convertit pas une API de validation.

## 4 · Source checks / Vérifications du code

From a writable private test directory, set BEACON_MESH as above and BEACON_FIXTURE to the absolute path of the authenticated h515 proof export. Set PEER to this source directory. The loopback driver uses temporary identities, a local HTTP directory carrying signed records and a dedicated public-proof export. It must never run as a field service.

Dans un dossier d’essai privé accessible en écriture, définir BEACON_MESH comme ci-dessus, BEACON_FIXTURE comme chemin absolu des preuves h515 vérifiées et PEER comme dossier de ces sources. Le banc d’essai local utilise des identités temporaires et un annuaire HTTP local avec signatures. Il ne doit jamais servir sur le terrain.

~~~sh
export BEACON_FIXTURE
node --test --test-timeout=45000 "$PEER/checks.mjs"
~~~
