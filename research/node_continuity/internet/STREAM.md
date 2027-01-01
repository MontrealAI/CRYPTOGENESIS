# NODE ∞ • Resume a certified archive / Reprendre la vérification

**Keyless native TEST only • Essai natif sans clé de signature**  
[Measured evidence / Résultats](stream-evidence.json) · [Original protocol / Protocole d’origine](../../../qualification/internet/README.md)

## What survives an interruption

If an archive disappears while your observer is catching up, reopen the same private directory. The observer verifies saved records from Genesis and requests the next missing seal. During a running session it verifies each new native round proof, certificate, transaction and state root once on the successful path. A small on-disk index links receipts to the exact authenticated block. A failed transaction that moved the in-memory ledger forces replay before reuse.

A signed checkpoint may lie beyond a single download page. The observer retains each checked seal in a FULL-synchronous SQLite transaction. Until it reaches the checkpoint, the new segment stays out of receipt queries and public exports. A higher checkpoint cannot erase an earlier pending commitment. A missing signature, competing tip, stale witness or different network cannot advance the affected record. The public snapshot ends at the last published head. That head may be ahead of its witness and behind other peers. Never treat it as proof of current public service.

## Reprise après une interruption

Si la source disparaît en cours de route, rouvrez le même dossier privé. L’observateur revérifie les données locales depuis la Genèse, puis reprend le téléchargement au premier sceau manquant. Tant que la session reste ouverte, seuls les nouveaux blocs exigent normalement une relecture complète. L’index des reçus renvoie au bloc d’origine. Si l’état en mémoire avance sans que l’écriture sur disque aboutisse, l’observateur le reconstruit avant de poursuivre.

Le point de contrôle peut se trouver plusieurs pages plus loin. L’observateur enregistre chaque sceau vérifié dans une transaction SQLite avec synchronisation complète. Il exclut les blocs en attente des reçus et des exportations tant que leur engagement attesté reste à vérifier. Un point de contrôle ultérieur ne peut effacer une attestation en attente. Le dernier bloc publié peut dépasser la hauteur attestée tout en accusant du retard sur d’autres sources. Sa présence ne confirme pas que le réseau public est en service.

## Operator / Exploitation

The research package is separate from the RC9 release. On the recorded Linux host, install it in a new private environment outside the checkout. The last command displays help without starting a network client. Use this same Python with `-I` for the examples. If any check fails, discard the incomplete installation.

Ce paquet de recherche est distinct de la version RC9. Sur le système Linux décrit dans les résultats, installez-le dans un nouvel environnement privé à l’extérieur du dépôt. La dernière commande affiche l’aide sans connexion au réseau. Exécutez les exemples avec ce même interpréteur Python et l’option `-I`. Si une vérification échoue, supprimez l’installation incomplète.

~~~sh
ENV_DIR="$HOME/omega-stream-test"
bash research/node_continuity/internet/stream_verify.sh --keep-venv "$ENV_DIR"
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
"$ENV_DIR/bin/python" -I -m qualification.internet.stream --help
~~~

Use only an authorized, disposable TEST profile. Obtain the complete settings and the SHA-256 of their canonical JSON independently. The [base format](../../../qualification/internet/README.md) uses signed IPv4 and IPv6 contacts, profile pins and TLS 1.3. Restrict outbound connections to approved addresses. One private directory per profile. Use the new reader consistently, since the earlier CLI cannot enforce optional catalog rules or interpret pending seals.

Réservez cet outil à un environnement TEST temporaire autorisé. Obtenez les paramètres complets et l’empreinte SHA-256 du JSON canonique par des voies distinctes. Limitez les connexions sortantes aux adresses approuvées. Utilisez un dossier privé par profil. Conservez le nouveau lecteur lors des reprises, car l’ancien ignore les règles du catalogue et les sceaux en attente.

~~~sh
"$ENV_DIR/bin/python" -I -m qualification.internet.stream settings.json "$PIN" "$HOME/omega-stream" --watch
"$ENV_DIR/bin/python" -I -m qualification.internet.stream settings.json "$PIN" "$HOME/omega-stream" --audit --receipt "$TXID"
~~~

Stop the watcher before an offline audit. Watch mode polls every 30 seconds after completing the previous pass. Open the local index.html or read health.json. A single online pass exits 0 for verified history, 1 on HOLD and 2 on a setup or storage error. Audit mode emits only historical JSON without networking. An absent receipt is null. Always compare the exact ID and chain. A missing receipt does not authorize resubmission.

Fermez la surveillance avant une vérification hors ligne. En mode continu, le lecteur attend 30 secondes après chaque passage. Ouvrez index.html ou consultez health.json. Le code 0 confirme l’historique examiné, le code 1 indique une mise en attente et le code 2 signale une erreur de configuration ou de stockage. En mode hors ligne, la sortie JSON porte uniquement sur le passé. Vérifiez la chaîne et l’identifiant exact du reçu. Son absence ne justifie aucun nouvel envoi.

| Field / Champ | Meaning / Sens |
| --- | --- |
| published | Last accepted local height / Dernière hauteur acceptée localement |
| staged | Seals awaiting the witness commitment / Sceaux en attente de l’engagement attesté |
| witness_target | Highest retained witness height / Plus haute attestation conservée |
| advanced | New seals committed during the poll / Nouveaux sceaux enregistrés pendant ce passage |
| payload_reserved | Declared body bytes, excluding protocol overhead / Octets réservés pour les corps de réponse, hors surcharge |
| replayed_in_session | Native seals replayed since opening, including recovery work / Sceaux relus depuis l’ouverture, reprise comprise |

## Optional dual-family discovery / Découverte à deux familles de signatures

The original Ed25519 mode remains available for existing profiles. For the stronger mode, include route_policy in the independently authenticated settings. Its fields are publishers, threshold and minimum_generation. Each publisher has a threshold of two and distinct ML-DSA-65 and SLH-DSA-SHA2-128f public keys. Choose a strict majority of the configured directory publishers. Keep their keys separate from every witness and ledger role. This is a local admission policy with no vote or payment authority.

The [integration test](test_stream.py) creates a complete disposable example. Publish routes.json under /omega/ on multiple pinned hosts. Endorse the canonical body using the separate [routing domain](routebook.py). A catalog names the profile, policy commitment, generation, issuance and expiry, and includes at least two signed contact identities and a history source. Keep the contact validity windows broad enough to cover the catalog. Only an endorsed contact can supply history in this mode. The operator can rotate servers while contacts overlap. A same-generation disagreement blocks use until a higher valid generation arrives. The observer remembers the policy and refuses a downgrade.

Le mode d’origine utilise Ed25519. Pour renforcer la découverte, ajoutez route_policy aux paramètres authentifiés. Les champs publishers, threshold et minimum_generation désignent les responsables de publication, le seuil d’approbation et la première génération acceptable. Chaque responsable emploie deux clés distinctes, une par famille postquantique. La majorité stricte des responsables approuve le catalogue. Ces clés sont réservées à la découverte et ne confèrent aucun droit de vote ni de paiement.

L’[essai intégré](test_stream.py) produit un exemple complet. Diffusez routes.json sous /omega/ à plusieurs adresses authentifiées. Les signatures portent sur le profil, la politique, la génération, les dates de validité et les coordonnées signées d’au moins deux identités, dont une source d’historique. Prévoyez un chevauchement lors du remplacement des serveurs. Deux catalogues incompatibles de même génération suspendent l’accès jusqu’à l’arrivée d’une génération supérieure. Le lecteur conserve la politique et refuse tout retour au mode antérieur.

~~~sh
"$ENV_DIR/bin/python" -I -m qualification.internet.renew settings.json "$PIN" "$INBOX" "$WEBROOT/omega/routes.json" --watch
~~~

This command installs current, preapproved catalogs atomically. Keep the private inbox outside the public tree. The publisher needs read access to the inbox and write access to the target. The static server must be able to read the resulting owner-only public file. Remove superseded drafts from the inbox. The tool neither signs nor extends a validity window. Total contact expiry requires refreshed, independently authenticated settings. There is no demonstrated NAT traversal, provider independence, cross-host signer fencing, autonomous renewal of publisher approvals or protection against wholesale rollback of all local trust records.

Cette commande publie automatiquement le catalogue approuvé en vigueur par remplacement atomique. Gardez le dossier privé hors du site. L’outil doit pouvoir lire les approbations et écrire dans le répertoire de destination. Le serveur doit pouvoir lire le fichier public réservé à son propriétaire. Retirez les projets périmés du dossier. L’outil ne signe rien et ne prolonge aucune validité. Si toutes les coordonnées expirent, obtenez de nouveaux paramètres authentifiés. La traversée des réseaux avec traduction d’adresses, l’indépendance des fournisseurs, l’exclusivité de la signature sur plusieurs hôtes et le renouvellement autonome des approbations restent à démontrer. La restauration d’une copie désuète de toutes les données locales de confiance exige un repère externe récent.

## Reproduce / Reproduire

~~~sh
bash research/node_continuity/internet/stream_verify.sh
~~~

The script builds the pinned base plus six additions twice in separate directories and checks the exact wheel digest. It uses an isolated TEST installation with host-provided dependencies. The inherited wheel version is reused privately for comparison. No release identity changes. Prerequisites are in the evidence file. The native seal campaign uses one host and four validator processes. The larger transfer uses real in-process signatures and a separate reader. Neither establishes independent operation. Local per-poll budgets remain adjustable with --page and --mib. The aggregate archive can exceed 2 MiB while each object respects the protocol. Retaining all history consumes disk space proportional to history length.

Le script reconstruit deux fois la base de référence avec les six ajouts, compare les empreintes et teste une installation temporaire avec les dépendances de l’hôte. Le numéro de version hérité sert uniquement à la comparaison locale. Aucune version publiée ne change. Le premier essai réunit quatre processus de validation sur une machine. Le second utilise de vraies signatures dans un seul processus, puis un lecteur distinct. Ces résultats ne prouvent aucune indépendance administrative. Les budgets locaux par passage se règlent avec --page et --mib. L’ensemble peut dépasser 2 Mio sans dépasser la limite par objet. L’espace disque augmente avec la longueur de l’historique.

**Package isolation / Isolation des paquets**  
The six Python files overlay qualification/internet only inside the temporary research build. The source paths in the original observation refer to that layout. Only this guide and the reproduction script changed for integration. Neither the canonical package nor its RC9 digest can be replaced by this build. Run the examples from an environment with that disposable build installed.

Les six fichiers Python s’ajoutent à qualification/internet uniquement dans la compilation expérimentale temporaire. Les chemins de la mesure d’origine correspondent à cette arborescence. Seuls le script de reproduction et le présent guide ont été adaptés à l’intégration. Cette compilation ne peut remplacer le paquet officiel ni son empreinte RC9. Les exemples supposent une installation temporaire de cette compilation.
