# Native TEST verification / Vérification du logiciel natif TEST

[Operator instructions / Guide d’exploitation](README.md) · [Measurements / Mesures](evidence.json) · [Exact input inventory / Inventaire des intrants](modules.json)

## Rebuild / Reconstruire

From a reviewed checkout containing this directory, run the commands below. The builder reads only the listed upstream files and the local package inputs. The 198 imported files are pinned by SHA-256 to the #459 source commit `5be394da7b08ed262bf2d381026842e3790b1ccb`. The original qualification modules stay untouched. No release tag, production credential or AWS command is needed.

Depuis une copie examinée du dépôt contenant ce dossier, exécutez les commandes ci-dessous. Le programme de construction contrôle l’empreinte SHA-256 des 198 fichiers importés de la révision précisée ci-dessus. Il ne modifie pas les modules d’origine. Ces essais ne nécessitent ni identifiant de production ni accès à AWS.

~~~sh
python3 -IB research/node_internet/native/build.py . ../Omega-Native-Follower-TEST.zip
python3 -IB research/node_internet/native/verify.py . ../Omega-Native-Follower-TEST.zip --validators
~~~

The expected ZIP contains 207 members and 773,813 bytes. Its SHA-256 is
`561241860ae9cdd6c35a8a76d51d7af1466a9b9a56ec9703c93d6085614a63dd`.
Differences in the host deflate implementation can affect byte-for-byte reconstruction. A mismatch is a refusal, even when contents appear similar.

Le ZIP attendu contient 207 fichiers et 773 813 octets. Une autre implémentation de la compression peut modifier les octets produits. Une empreinte différente entraîne un refus, même si les fichiers semblent identiques.

## What the result means / Portée

1. The verifier rebuilds and compares the entire ZIP. It extracts into a disposable directory, installs to a different owner-only path and runs the installed executable. It confirms the integrity check refuses a changed program file.
2. An observer obtains an original H1 receipt by checking two native seals. A returning launch adds zero seals. Offline audit issues no network requests. The verifier exercises local hourly reservation recovery, clock regression, body-only paths and retry scheduling.
3. With --validators, four native validator processes produce the disposable history over mutual TLS. The service withholds H1 below an H2 witness target. After an invalid H2 is refused, the correct prefix becomes available. The IPv4 sources disappear. A new observer with a previously authenticated IPv6 relay in its seed list reads both original seals from that relay alone. An observer whose seed list contains only the lost routes remains on hold until it obtains an independently endorsed contact list. The replacement publishes H4 under catalog generation 2. Restarting the relay without an upstream leaves it on hold for fresh observations while the valid cached evidence is still readable.
4. A fresh state directory is a clean client on the same host. Every test uses ephemeral keys and one administration. None establishes Internet reachability, automatic NAT traversal, distinct custody, global availability, a service payment or a launch decision. The local listener never provisions infrastructure. The exercise proves neither resistance to removal of all trust anchors nor continuity after all approvals expire.

1. L’outil reconstruit le ZIP, compare tous les octets et installe l’application dans un dossier temporaire privé. Il vérifie que le contrôle d’intégrité refuse un fichier de programme modifié.
2. Un observateur retrouve le reçu du premier bloc en validant deux sceaux natifs. Au retour, aucun sceau ne s’ajoute. La relecture hors ligne n’émet aucune requête. Les contrôles couvrent notamment les réservations horaires après redémarrage, le recul de l’horloge et la cadence des reprises.
3. Avec --validators, quatre processus produisent l’historique temporaire avec authentification TLS mutuelle. Le relais retient le premier bloc jusqu’à l’attestation du deuxième. Il rejette d’abord une preuve invalide. Après disparition des sources IPv4, un observateur dont les coordonnées authentifiées comprennent déjà le relais IPv6 retrouve les deux sceaux par ce seul relais. Celui qui ne connaît que les anciennes sources attend un catalogue approuvé. Une source de remplacement publie le quatrième bloc avec la deuxième génération du catalogue. Après redémarrage sans source en amont, le relais signale une mise en attente et peut encore diffuser les preuves dont les attestations restent valides.
4. Les nouveaux dossiers simulent l’arrivée d’observateurs sur une seule machine. Toutes les clés sont temporaires et relèvent d’une même administration. Ces essais ne confirment ni l’accessibilité depuis Internet, ni la traversée automatique des routeurs, ni la garde indépendante, ni la rémunération d’un service. Ils ne démontrent pas non plus la continuité en cas de perte de toutes les références de confiance ou d’expiration de toutes les approbations.
