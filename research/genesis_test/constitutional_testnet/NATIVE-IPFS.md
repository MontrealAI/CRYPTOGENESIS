# NODE ∞ · Recovery after provider loss / Reprise après perte du fournisseur

This Linux amd64 check transports a **disposable public TEST history** over three actual Kubo peers on a single machine. Keep operational state, wallets and credentials out of the input. The peers use fresh local swarm identities. They do not join the public network. The check grants no signing or deployment authority.

Ce contrôle sous Linux amd64 transfère un **historique TEST public et jetable** entre trois pairs Kubo réels sur une seule machine. Exclure les données opérationnelles, les portefeuilles et les identifiants. Les pairs utilisent de nouvelles identités locales et ne rejoignent pas le réseau public. L’essai ne confère aucun droit de signature ni de déploiement.

## Inputs / Entrées

Use the verified runtime that produced the disposable `evolution_drill.py` fixture. It must include `qualification/native_archive.py`. Supply a fresh destination and a separately reviewed SHA-256 of `pins.json`. Never replace that trusted value with a digest returned by a peer. The archive size and height limits come from the operator. The example below allows a 700-block history up to 144 MiB. The CPU and memory caps apply to each Python verification process. The timeout applies to individual commands. Provision temporary space for several copies of the history and peer stores.

Utiliser l’environnement vérifié de l’essai jetable `evolution_drill.py`, comprenant `qualification/native_archive.py`. Choisir une destination inexistante et obtenir séparément l’empreinte SHA-256 vérifiée de `pins.json`. Ne jamais remplacer cette empreinte par celle d’un pair. L’opérateur fixe les limites de taille et de hauteur. L’exemple autorise 700 blocs et 144 Mio. Les plafonds de temps processeur et de mémoire s’appliquent à chaque vérification Python. Le délai vise chaque commande. Prévoir assez d’espace temporaire pour plusieurs copies de l’historique et les dépôts des pairs.

Use the authenticated [Kubo v0.43.2 binary in STACK.md](STACK.md) and a verified OpenSSL 3.5+ runtime. If needed, add `--libcrypto /absolute/path/to/libcrypto.so.3`. Run in this directory.

Utiliser [Kubo v0.43.2 authentifié selon STACK.md](STACK.md) et un environnement OpenSSL 3.5 ou ultérieur vérifié. Au besoin, ajouter `--libcrypto /chemin/absolu/vers/libcrypto.so.3`. Exécuter depuis ce dossier.

```sh
python3 -B test_native_ipfs.py
python3 -ISB native_ipfs.py \
  --runtime "$RUNTIME" --source "$FIXTURE" --pins-sha256 "$PINS_SHA256" \
  --ipfs "$KUBO" --output "$FRESH_DESTINATION" \
  --max-bytes 150994944 --max-blocks 700 \
  --cpu-seconds 360 --memory-mib 384 --timeout 720 \
  > recovery-receipt.json
```

For the [corrected 700-block sample](NATIVE-REPLAY.md), set `PINS_SHA256=d1512ea8d96f23fa90fd7760f9a8ae24e2dc209921787954629ec681c74b702d`. Expect the same four H3–H6 references before transport and after cold recovery. Only the retained original pin may report a historical mismatch. A failed check cannot promote a staged store to `verified/`.

Pour le [nouvel échantillon de 700 blocs](NATIVE-REPLAY.md), utiliser l’empreinte ci-dessus. Les références des blocs 3 à 6 doivent concorder avant le transfert et après la reprise à froid. Seule l’empreinte historique conservée permet de signaler l’ancien écart. Un échec du contrôle empêche de publier le stockage provisoire sous `verified/`.

## Evidence / Résultats

1. Replay the original seals and linked witness evidence in a fresh keyless process. Only those reviewed files enter IPFS. The local verifier, pins and unlinked files stay outside.
2. Pin the directory on a replica using the origin peer. Shut down both peers. Delete the temporary origin repository and staged copy, leaving the operator’s original input intact.
3. Restart the replica and confirm its recursive pin. Connect a new reader only to that replica. Compare every retrieved byte count and SHA-256, then reconstruct the directory CID.
4. Stop all peers. A second process verifies and restores the recovered files. Remove the transport copy. A third process reopens the restored store and checks the same native receipt and terminal state. Only matching results produce `verified/`.

1. Un premier processus sans clé de signature vérifie les preuves natives et celles des témoins. Seuls les fichiers vérifiés entrent dans IPFS. Le vérificateur local, les empreintes de référence et les fichiers sans lien restent à l’écart.
2. Une réplique épingle le dossier depuis le pair d’origine. Les deux pairs s’arrêtent. L’essai supprime le dépôt temporaire d’origine et la copie de préparation, tout en préservant l’entrée initiale.
3. La réplique redémarre et confirme son épinglage récursif. Un lecteur neuf se connecte uniquement à cette réplique, vérifie la taille et l’empreinte de chaque fichier, puis reconstitue le CID du dossier.
4. Après l’arrêt de tous les pairs, un deuxième processus vérifie et restaure les données reçues. Une fois la copie de transport supprimée, un troisième processus rouvre le stockage restauré et contrôle le même reçu natif et l’état final. Seuls des résultats concordants produisent `verified/`.

The receipt covers historical verification, private peer recovery and the stated process limits. It cannot establish current checkpoint freshness, cross-host availability, independent custody or sustained public operation. If verification fails, preserve the original input and use a new empty destination for a corrected attempt.

Le reçu couvre la vérification historique, la reprise entre pairs privés et les limites indiquées. Il ne prouve ni la fraîcheur actuelle du point de contrôle, ni la disponibilité entre hôtes, ni la garde indépendante, ni le fonctionnement public continu. En cas d’échec, préserver l’entrée initiale et choisir une nouvelle destination vide après correction.
