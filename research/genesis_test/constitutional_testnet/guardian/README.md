# SOVEREIGN Ω v8.8.8 · Witness failover / Relève des témoins

**Disposable TEST only · Essai isolé uniquement · HOLD**

## English

This exercise tests a controller handoff for a single certified head. It runs on one Linux machine. It has no interface to import an existing identity, sign arbitrary content, request a grant, select a public endpoint or operate an existing network.

1. A disposable ledger settles one transfer of 7 TEST between two temporary accounts. The opening balances of 6,000 and 4,000 become 5,993 and 4,007. The reader checks the supply and the certificate of three of four validators. The four validator key sets and two account key sets are generated in one process.
2. Three separate witness workers have distinct temporary identities. Every restart checks a local copy of the certified archive. Each approval requires ML-DSA-65 and SLH-DSA-SHA2-128f. Clients use loopback TLS 1.3 with mutual authentication, peer pins and separate roles. Transport credentials are conventional EC keys.
3. Witnesses 1 and 2 approve the first checkpoint. The primary request process exits. The exercise interrupts witness 1 and uses the control identity to promote the standby at witnesses 2 and 3. Witness 2 is killed and restarted before the standby renews.
4. When witness 1 returns with the old assignment, the former primary can still obtain **one** approval. The other two must explicitly refuse it. Native verification must reject that single approval. The test then promotes witness 1 and renews with witnesses 1 and 3. A timeout or uncertain response fails the exercise. It cannot count as a refusal.
5. A separate process replays the archive and verifies all three overlapping checkpoints against its current clock. STOP is checked before and after a worker restart. A durable signing claim without a confirmed result blocks subsequent signing. No automatic replay of that claim occurs.

**Limits.** This is a scripted handoff. There is no independent failure detector. A directory lock and an encrypted journal on one host cannot exclude a second restored host. Local wrapping keys, TLS keys, process control and data share one OS account. A privileged operator can roll back that storage. Use a disposable trusted environment without real keys. The test proves no independent administration, cross-host recovery, public uptime, continuously advancing chain, visitor journey, or settlement on either requested network. It does not authorize migration. Do not use these processes as a service.

## Français

Cet essai vérifie la relève du contrôleur pour un seul bloc certifié sur une machine Linux. Il ne permet ni d’importer une identité existante, ni de signer un contenu libre, ni de demander des TEST, ni d’exploiter un réseau public.

1. Un registre temporaire règle un transfert de 7 TEST. Les soldes passent de 6 000 et 4 000 à 5 993 et 4 007. Le lecteur vérifie le total de 10 000 TEST et les signatures de trois des quatre validateurs. Un seul processus génère les clés des quatre validateurs et des deux comptes.
2. Trois processus de témoins utilisent des identités temporaires distinctes. Chaque redémarrage vérifie une copie locale de l’historique certifié. Chaque approbation requiert les deux familles de signatures. Les connexions locales utilisent TLS 1.3 avec authentification mutuelle, empreintes vérifiées et rôles distincts. Les certificats de transport utilisent des clés EC classiques.
3. Les témoins 1 et 2 approuvent le premier point de contrôle. Le processus demandeur quitte. Le scénario interrompt le témoin 1, autorise la relève auprès des témoins 2 et 3, puis interrompt et redémarre le témoin 2 avant le renouvellement.
4. À son retour, le témoin 1 peut encore approuver une demande de l’ancien contrôleur. Les deux autres doivent la refuser explicitement. La vérification native rejette une approbation unique. Après la mise à jour du témoin 1, les témoins 1 et 3 renouvellent le point de contrôle. Une réponse incertaine ou tardive fait échouer l’essai.
5. Un processus distinct rejoue l’historique et vérifie les trois points de contrôle avec son horloge. Le scénario vérifie que STOP reste en vigueur après redémarrage. Une signature interrompue après son inscription au journal bloque la reprise automatique.

**Limites.** La relève est programmée. Il n’y a pas de détection indépendante des pannes. Un seul compte système contrôle les clés locales de chiffrement, les certificats, les processus et les données. Un opérateur privilégié peut rétablir une ancienne copie. Les verrous locaux ne protègent pas contre une deuxième machine restaurée. Utiliser un environnement temporaire de confiance, sans clés réelles. L’essai ne démontre ni la garde indépendante, ni la relève entre machines, ni la disponibilité publique, ni le parcours du visiteur, ni un règlement sur les deux réseaux visés. Il n’autorise aucune migration. Ne pas exploiter ces processus comme service.

## Reproduction / Reproduire l’essai

Tested on Linux amd64 with Python 3.12.16, cryptography 50.0.0, libsodium and OpenSSL 3.5.10. Use trusted dependencies. From the repository root, with the native source at commit `03aa939030ccaaabec74d6f57c4c86d5eaa39424`, run the following commands. Use an empty private temporary directory on a volatile filesystem.

Essai réalisé sous Linux amd64 avec les versions indiquées. Vérifier les dépendances et la révision du code natif. Depuis la racine du dépôt, utiliser un dossier privé temporaire en mémoire.

```sh
set -eu
umask 077
ulimit -c 0
export TMPDIR="$(mktemp -d /dev/shm/witness.XXXXXXXX)"
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
export PYTHONPATH="$PWD"
cd research/genesis_test/constitutional_testnet/guardian
python3 -B -m unittest -v
python3 -B exercise.py --proof "$TMPDIR/evidence"
```

Keep the two printed SHA-256 digests independently. Supply the proof digest first, then the history digest. The replay uses recorded issuance times. It cannot verify current freshness, process events, machine identity or the publisher. Check publisher provenance separately.

Conserver séparément les deux empreintes SHA-256 affichées. Indiquer d’abord celle de la preuve, puis celle de l’historique. La relecture utilise les heures d’émission archivées. Elle ne confirme ni la validité actuelle, ni les événements des processus, ni l’identité de la machine ou de l’éditeur. Vérifier la provenance séparément.

```sh
python3 -B readback.py "$TMPDIR/evidence" "$PROOF_SHA256" "$HISTORY_SHA256"
```
