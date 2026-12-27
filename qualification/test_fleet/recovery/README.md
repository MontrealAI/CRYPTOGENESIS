# Isolated TEST recovery / Reprise TEST isolée

This is a local engineering exercise using fresh, disposable credentials. It
cannot consume a supplied identity, contact a network, submit a transaction,
start a node or authorize public operation. It has no integration with the
operator web controls or their Docker image.

Il s’agit d’un essai local avec des identités temporaires créées pour chaque
exécution. Il ne charge aucune identité externe, ne contacte aucun réseau,
ne transmet aucune opération et ne démarre aucun nœud. Il ne modifie ni les
commandes Web ni l’image Docker des consoles.

## Run / Exécution

Use the repository root on a trusted Linux machine with Python 3.12,
OpenSSL 3.5, libsodium and the Python package `cryptography`. Tested with
Python 3.12.16, OpenSSL 3.5.10 and cryptography 50.0.0. Each command uses a
fresh temporary directory. No account, credentials, network or cloud spend.

Depuis la racine du dépôt sur une machine Linux de confiance, utiliser
Python 3.12, OpenSSL 3.5, libsodium et le paquet Python `cryptography`.
Chaque commande crée son propre dossier temporaire. Aucun compte, accès
réseau ou service payant n’est nécessaire.

```sh
python3 -B -m qualification.test_fleet.recovery
python3 -B -m qualification.test_fleet.recovery --fr
python3 -B -m unittest -v qualification.test_fleet.recovery.test_recovery
```

The drill prints the public policy digest, two checkpoint fingerprints,
issuance times, approval counts and a synthetic journal entry. Exact hashes
vary per run. Check for two approvals per checkpoint, strictly increasing
issuance times, generation 3 and the unchanged unknown request with retry
disabled. Failure stops the run. No custody material is printed.

Le résultat indique l’empreinte de la politique publique, les empreintes
des deux points de contrôle, les horodatages, le nombre d’approbations et
une entrée de journal fictive. Les empreintes varient. Vérifier deux
approbations par point de contrôle, des horodatages croissants, la génération
3 et la demande indéterminée conservée sans nouvel envoi. L’essai s’arrête
en cas d’échec. Aucune clé privée n’est affichée.

## What it verifies / Portée de l’essai

1. A fresh random TEST context binds three witnesses to a synthetic height-5
   commitment. Two witnesses each use ML-DSA-65 and SLH-DSA-SHA2-128f. The
   native history verifier authenticates each new checkpoint against the
   retained anchor at the actual clock time.
2. The first worker exits. The drill deletes its own disposable source directory
   and restores a replacement from the encrypted backup. A fresh worker renews
   the same commitment. The 25 TEST example occupies a journal slot only. No
   grant is generated. The backup includes the same credentials, journal and
   previous checkpoint. The supervisor checks every 250 ms between attempts.
   The five-second renewal interval, 60-second validity and 180-second STOP
   are local test parameters.
3. A shared directory lock excludes concurrent local processes. An authenticated
   pointer names the only active copy and the latest encrypted snapshot. Atomic
   writes sync both copies before switching this pointer. A durable claim
   precedes any witness signature. A crash after that claim blocks further
   signing and restore pending reconciliation. The STOP marker is checked between
   witness operations. A primitive already executing cannot be interrupted.
4. Each snapshot uses AES-256-GCM with fresh randomness and the pinned context as
   associated data. An HKDF-derived HMAC key authenticates the separate pointer.
   A fresh test wrapping key stays in the parent and disposable workers.

L’essai utilise une empreinte fictive au bloc 5. Deux témoins sur trois
signent chacun avec les deux familles de signatures. Le vérificateur natif
contrôle les signatures et la continuité avec l’horloge réelle. Après la fin
du premier processus, le programme supprime son propre dossier source et
restaure une copie chiffrée. Un autre processus renouvelle le même point de
contrôle. La demande fictive de 25 TEST reste indéterminée. Il n’y a aucun
versement. La période de renouvellement de cinq secondes, la validité de
60 secondes et l’arrêt à 180 secondes sont des paramètres d’essai.

Un verrou local et un pointeur authentifié protègent la copie active. Les
deux copies chiffrées sont synchronisées avant la mise à jour du pointeur.
Une interruption après la réservation d’une signature bloque la reprise.
La consigne STOP est vérifiée entre les signatures. Une signature déjà en
cours peut se terminer.

## Retiring a worker / Retrait d’un processus

The first recovery expects `source`. Later calls must name the exact
predecessor, for example `recover(root, key, "replacement-2", previous="replacement-1")`.
Use strictly increasing positive decimal numbers without leading zeros.
The authenticated pointer retains the highest committed number even if a
retired directory disappears. An interrupted copy must remain untouched.
Check the active worker and checkpoint under the same surviving guard before
choosing a higher unused number. Never advance past a signing claim or STOP.

La première reprise suppose que le processus actif est `source`. Ensuite,
indiquez le prédécesseur exact dans `previous`. Les numéros de relève sont
des entiers positifs strictement croissants, sans zéro initial. Le pointeur
authentifié conserve le dernier numéro validé même si un ancien répertoire
disparaît. Préservez toute copie interrompue. Vérifiez le processus actif
et le point de contrôle sous le même verrou avant de choisir un numéro
supérieur inutilisé. Toute réservation de signature ou consigne STOP bloque
la reprise.

## Limits / Limites

The parent, private guard directory, system clock and local filesystem are
trusted. The drill does not protect against restoring the guard and backup
together to an older state, copying the whole authority to another host,
loss of the wrapping key or a compromised operator. This tests one lock
domain with common custody. It establishes neither independent administration
nor cloud survival, real H5 recovery, monetary finality or 72-hour uptime.

Le processus parent, le dossier de contrôle, l’horloge et le système de
fichiers local sont présumés fiables. Un retour simultané du pointeur et de
la sauvegarde à une ancienne version, la copie de toute l’autorité sur une
autre machine et la perte de la clé de chiffrement restent hors de portée.
L’essai se déroule sous une garde commune. Il n’atteste ni l’indépendance
des opérateurs, ni la reprise infonuagique, ni la restauration du vrai bloc 5,
ni un règlement monétaire, ni une disponibilité de 72 heures.
