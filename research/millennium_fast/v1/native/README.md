# The order that survived the outage · La commande qui a survécu à la panne

**Three distinct origins.** The old 888-atom payment remains in its own history. Restating an earlier payment in a new chain would neither preserve ownership nor prove continuity. The new sample instead signs a reference to the earlier verification report alongside its own order projection. It makes no inherited monetary claim.

**Trois origines distinctes.** Le paiement initial de 888 atomes demeure dans son propre historique. Le reproduire sur une autre chaîne ne préserverait ni les droits de propriété ni la continuité. Le nouvel essai signe une référence au rapport de vérification antérieur et la projection de ses propres commandes. Il ne reprend aucune créance de l’ancien registre.

| Evidence · Preuve | Scope · Portée |
| --- | --- |
| [MILLENNIUM V5](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8242884956) | H1–1953, 1,000 annual observations, 34 handoffs, 33 recoveries, 83 paid claims including 41 held before settlement. H8 retains 888 atoms. / 1 000 observations annuelles, 34 relèves, 33 rétablissements, 83 créances réglées, dont 41 d’abord suspendues. Le bloc H8 conserve le paiement de 888 atomes. |
| [CENTURY × FAST](century-readback.json) | Earlier 33-block sample freshly replayed. Six purchases, 806 components verified, 806 alterations refused, 11 negative tests. / Rejeu des 33 blocs antérieurs. Six achats, 806 composantes vérifiées, 806 altérations refusées, 11 essais négatifs. |
| [MILLENNIUM × FAST](native-replay.json) | New 50-block sample, 22 selected order months, 16 purchases, seven Wasm actions, one funded service claim. / Nouvel essai de 50 blocs, 22 mois retenus pour les commandes, 16 achats, sept opérations Wasm et une créance de service provisionnée. |

## 01 · Audit without signing authority / Vérification sans pouvoir de signature

With Python 3.12 and OpenSSL 3.5, run the following commands from this directory. Check both origin and tip against an independently obtained copy of the pins. The same archive alone cannot authenticate a publisher. No issuer, wallet, server, account or private material is needed.

À partir de ce dossier, exécutez les commandes suivantes avec Python 3.12 et OpenSSL 3.5. Comparez les empreintes de l’origine et du dernier bloc à celles d’une source distincte de confiance. L’archive seule ne permet pas d’authentifier la personne qui publie les résultats. Cette vérification ne demande ni portefeuille, ni compte, ni serveur, ni clé privée.

~~~sh
origin='73cbc950ec6480115342d2ed7ccae2cf98952a40bf83e9a454f2c93051de4da4e94ec8e395856bbe601cc54ee2fcf9d4:c3c8c879ae005214b11b598df6e991ff1f02271e81a212c472b445eef5c897cfee8859c2d2b34bde078a6492e8df7dd7'
tip='502409e3973e97e24449f0c5a7dac05d8f384ecab4e896d8a61d32cc7fa8ce6a10e7c79a24fb0b49e78b51fa27187512:460f14f6a2050acff25d36a71d4befc3a6535d585f61d9f53a2c11f95811cd85fe07fc808f9f37e00e384393182b64d8'
python3 -B verify.py --origin "$origin" --tip "$tip"
~~~

[The detached reader](verify.py) derives months from civil dates, validates order identities, rebuilds the 22-row projection from [the exact reference stream](../research/data/fast.csv.gz), reconstructs signer policies and balances, and checks every signed component and one altered copy through the OpenSSL command line. It checks signed commitments to application state. Complete constitutional admission and execution of Wasm require the native replay below. The [sample](run.json) records timings, test labels and outcomes separately. Timing and refusal descriptions are producer observations. They do not have their own quorum signatures.

[Le programme indépendant](verify.py) retrouve les mois à partir du calendrier, vérifie les identifiants des commandes, extrait les 22 observations de la [série de référence](../research/data/fast.csv.gz), reconstruit les politiques de signature et les soldes, puis teste chaque composante originale et une copie altérée à l’aide de l’outil en ligne de commande OpenSSL. Il vérifie les engagements signés relatifs à l’état de l’application. Le contrôle intégral des pouvoirs constitutionnels et l’exécution Wasm requièrent le rejeu natif ci-dessous. Les durées et les motifs de refus du [journal](run.json) sont des observations du producteur. Ils ne font pas l’objet d’un certificat de quorum distinct.

| Month · Mois | Signed sequence · Séquence signée |
| --- | --- |
| 2027-01 – 2030-01 | H1–11 · H1 binds the order projection and earlier report digest. Enrolment, first purchases, ordinary governance at H9, buyer recovery policy. / H1 lie la projection des commandes et l’empreinte du rapport antérieur. Inscription, premiers achats, gouvernance ordinaire à H9 et politique de récupération. |
| 2067-01 – 2127-01 | H12–21 · Rebuild from H1–11 after a pause. Purchases resume. The seller funds deployment and six Wasm calls from prior sales. / Reconstitution des blocs H1 à H11 après une interruption. Reprise des achats. Le vendeur paie le déploiement et six appels Wasm à même ses ventes antérieures. |
| 2186-12 – 2257-01 | H22–27 · Pause and resumption, buyer recovery, voluntary validator handoff. / Arrêt et reprise, récupération du compte acheteur et relève volontaire d’un validateur. |
| 2287-01 – 2287-07 | H28–38 · Rebuild H1–27. Purchase, freeze, temporary loss and return of two Governors, replacement of six credentials, renewal. / Reconstitution des blocs H1 à H27. Achat, gel, absence temporaire et retour de deux gouverneurs, remplacement de six jeux de clés et renouvellement. |
| 2326-12 – 2327-03 | H39–45 · Reserve and earn before loss. Settle under loss, then return and resume. / Provision et acquisition du droit avant l’absence. Règlement pendant l’absence, puis retour et reprise. |
| 2518-01 – 3027-01 | H46–50 · Purchases after review resumption, during a grid shock, after a refused reserve diversion, and in the last month. H50 closes the horizon. / Achats après la reprise des examens, durant une perturbation électrique, après le refus d’un détournement des réserves et au dernier mois. H50 clôt l’horizon. |

The purchase rule selects the first eligible on-chain order in each sampled positive month. Six sampled months with zero orders add no purchase. January 2327 includes a prior service obligation. The service is a separate authorization fixture, independent of modeled USD. The buyer receives exactly 16 × (1,000 + 9) atoms. There are 16,000 atoms of purchase principal, 100 atoms of service principal, 190 non-compute fee atoms and 4016 Wasm fee atoms. The seller gives the buyer 37 of 1,000 capped lot units and one unique object. Both application records are distinct from TEST. Native replay checks all four ownership balances at every H21–50 state. All 50 account reconciliations conserve exactly 10¹⁸ TEST atoms.

La règle retient la première commande admissible réglée sur chaîne pour chaque mois échantillonné dont le volume est positif. Six mois sans commande n’ajoutent aucun achat. En janvier 2327, une créance antérieure est réglée. Il s’agit d’un essai d’autorisation distinct, sans lien monétaire avec les dollars US simulés. L’acheteur reçoit exactement 16 × (1 000 + 9) atomes. Les achats totalisent 16 000 atomes, la créance de service 100, les frais hors calcul 190 et les frais Wasm 4016. Le vendeur cède 37 des 1 000 unités d’un lot plafonné ainsi qu’un objet unique. Ces deux objets applicatifs sont distincts des TEST. Le rejeu natif contrôle les quatre soldes de propriété à chaque bloc de H21 à H50. Les 50 rapprochements conservent exactement 10¹⁸ atomes de TEST.

[Independent results](independent.json) and [native results](native-replay.json) agree on 1,010 components including opening and witness signatures, 1,010 rejected alterations, 50 linked receipts, 50 checkpoints and a final buyer balance of zero. The native reader separately tests 24 invalid inputs and 120 application balances. The [proof archive](proof.zip) has SHA-256 `ca417575e59629c3c1f11e5533c5dc76956e8e20926b6ab208042b20d86e957b`.

Les [résultats indépendants](independent.json) et les [résultats natifs](native-replay.json) concordent sur les 1 010 composantes, y compris les signatures d’ouverture et de témoins, les 1 010 altérations rejetées, les 50 reçus liés, les 50 points de contrôle et le solde nul de l’acheteur. Le programme natif teste aussi 24 entrées invalides et 120 soldes applicatifs. L’empreinte SHA-256 ci-dessus identifie l’archive des preuves.

## 02 · Native replay / Rejeu natif

Use Linux x86-64 with Node 24, Python 3.12, libsodium, libseccomp, OpenSSL 3.5 and matching libcrypto. Set REPO to a local [CRYPTOGENESIS](https://github.com/MontrealAI/CRYPTOGENESIS) clone with the three commits from [runtime.py](runtime.py). Point WHEELHOUSE to a trusted offline directory holding the exact hashed Wasmtime wheel. Preserve the environment for the historical checks. Use the interpreter inside its virtual environment, since the isolated worker ignores PYTHONPATH.

Utilisez Linux x86-64, Node 24, Python 3.12, libsodium, libseccomp, OpenSSL 3.5 et la bibliothèque libcrypto correspondante. Définissez REPO comme chemin vers une copie locale de [CRYPTOGENESIS](https://github.com/MontrealAI/CRYPTOGENESIS) contenant les trois révisions indiquées dans [runtime.py](runtime.py). WHEELHOUSE désigne un répertoire local de confiance qui contient la distribution Wasmtime vérifiée. Conservez cet environnement pour les contrôles historiques. L’interpréteur de l’environnement virtuel est indispensable puisque le processus isolé ignore PYTHONPATH.

~~~sh
set -eu
umask 077
box=$(mktemp -d)
python3 -m venv "$box/env"
py="$box/env/bin/python"
"$py" -m pip install --no-index --find-links "$WHEELHOUSE" --require-hashes --no-deps -r pinned-wasm.txt
"$py" -B runtime.py "$REPO" "$box/runtime"
export PYTHONPATH="$box/runtime"
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
"$py" -B verify.py --native --evp --origin "$origin" --tip "$tip"
~~~

The run used a retained source-only checkpoint. [Source checks](source-checks.json) compare twelve retrieved files with the runtime. The base ledger differs by the exact hash-checked mixed laboratory hook from [the inherited reader](runtime.py). The other eleven hashes agree. Reconstruction from a fresh Git clone is a separate route. The earlier producer attempt stopped at H14 when Wasmtime was outside the isolated worker’s environment. No later block extended that attempt. The retained run used a fresh origin and hash-locked virtual environment with worker isolation intact.

L’essai s’appuie sur une copie conservée du code source. Les [contrôles](source-checks.json) comparent douze fichiers du dépôt à ceux de l’environnement d’exécution. Seul le registre de base diffère, en raison de l’adaptation exacte du laboratoire mixte dont les empreintes sont contrôlées par [le programme hérité](runtime.py). La reconstruction à partir d’une nouvelle copie Git constitue une voie distincte. Le premier essai s’est arrêté à H14 parce que le processus isolé n’avait pas accès à Wasmtime. Aucun bloc ultérieur ne prolonge ce premier essai. L’essai conservé a utilisé une nouvelle origine et un environnement virtuel dont la dépendance est vérifiée par empreinte. L’isolation a été maintenue.

## 03 · Historical verification / Vérification historique

[The public report reference](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8242884956) is bound to digest `3cb6985f1163dc4357cb58a09f72a5dd62ec4db613d127769ee367504699a852`. An authorized custodian can point ARCHIVES to a private working directory with the exact 12 original archives and report identified in [archive-pins.json](archive-pins.json). The original records remain private. The setup below checks the archive hashes, verifies the internal inventories and assembles only the required records. The H601–684 file has an extra BOUNDARY.json, covered by its outer digest. The original history was never edited.

Le [rapport public de référence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8242884956) est lié à l’empreinte ci-dessus. Une personne autorisée peut définir ARCHIVES comme répertoire de travail privé contenant les 12 archives et le rapport d’origine indiqués dans [archive-pins.json](archive-pins.json). Les pièces originales demeurent privées. La procédure contrôle les empreintes externes et les inventaires internes, puis assemble uniquement les éléments requis. L’archive H601 à H684 contient un fichier BOUNDARY.json supplémentaire couvert par l’empreinte externe. L’historique d’origine demeure intact.

~~~sh
"$py" -B reassemble.py "$ARCHIVES" archive-pins.json
hist="$ARCHIVES/millennium-v5-smoke2"
report="$ARCHIVES/millennium-v5-1000-verified.json"
"$py" -B check_history.py "$hist" "$report"
"$py" -B v5_continuity.py "$hist" "$report"
"$py" -B v5_signatures.py "$hist"
"$py" -B replay_millennium.py "$hist" "$report"
~~~

A fresh [structural pass](v5-readback.json) checked the original 1,953 links and all individual balance deltas. A [separate signature pass](v5-signatures.json) verified all 27,890 post-opening components and rejected all 27,890 altered copies, including a direct check of the H8 transfer under the buyer policy. It reconstructs policy changes independently and uses the same OpenSSL primitive backend as the native system. The original publicly derivable fixture identities demonstrate no independent custody.

Une nouvelle [vérification structurelle](v5-readback.json) a contrôlé les 1 953 liens et tous les mouvements de soldes. Un [contrôle distinct des signatures](v5-signatures.json) a validé les 27 890 composantes postérieures à l’ouverture et rejeté les 27 890 copies altérées. Le paiement à H8 a été contrôlé directement selon la politique de l’acheteur. Le programme reconstitue lui-même les changements de politique et utilise les mêmes primitives OpenSSL que le système natif. Les identités de l’essai initial sont publiquement reconstituables et ne démontrent aucune garde indépendante.

The earlier full native V5 replay is attributed to the published historical report. The new checks of V5 above do not independently recalculate all historical state transitions.

Le rejeu natif intégral antérieur de V5 relève du rapport historique publié. Les nouveaux contrôles de V5 ci-dessus ne recalculent pas à eux seuls toutes les transitions d’état historiques.

[Continuity checks](v5-continuity.json) traced all 1,945 links following H8, confirmed that all 34 validator handoffs and 198 individual credential restorations preserved monetary balances, and matched the 42 payments during governance loss and 41 payments after return to 83 distinct earned claims. No earned claim remained unpaid.

Les [contrôles de continuité](v5-continuity.json) ont suivi les 1 945 liens après H8 et confirmé que les 34 relèves de validateurs et les 198 rétablissements individuels ont préservé les soldes monétaires. Les 42 paiements durant la perte de quorum et les 41 paiements après le retour des gouverneurs correspondent à 83 créances acquises distinctes. Aucune créance acquise ne demeurait impayée.

For a new disposable experiment, only an authorized holder of the original R3.18 review source may supply SOURCE as its authenticated source/R3.18-source-commitments.json beside the four Markdown originals. The private review ZIP must match the digest in archive-pins.json. Run the following in the environment above. New signatures and origins intentionally produce different bytes.

Pour un nouvel essai jetable, seule une personne autorisée disposant de la révision originale R3.18 peut définir SOURCE comme le chemin du fichier source/R3.18-source-commitments.json authentifié, près des quatre originaux Markdown. Vérifiez l’empreinte de l’archive privée indiquée dans archive-pins.json. Les nouvelles signatures et origines donnent intentionnellement des octets différents.

~~~sh
"$py" -B produce.py ../research/data/fast.csv.gz "$SOURCE" "$box/new"
~~~

## 04 · What the evidence establishes / Portée de la preuve

These are modeled dates and real local TEST signatures. The new sample has one administrator, three direct votes out of four validator identities and two checkpoint signatures out of three witness identities, each using ML-DSA-65 and SLH-DSA-SHA2-128f. Prior policies authorize each change. Only operating decisions carry modeled UTC. Payment months derive from H1’s projection and the fixed transaction order. The two reconstructions discard in-memory ledger state and retain original signed records. Dedicated accounts, funded service and application assets are finite test fixtures. No commercial payment, independent custody, actual network deployment, permanent-vacancy decision, future cryptographic migration or passage of centuries is certified. The 163 operational HOLDs and W28 are unchanged.

Les dates sont simulées et les signatures locales de TEST sont réelles. Une seule administration contrôle les rôles. Chaque bloc reçoit trois votes directs de quatre identités de validation et deux attestations de trois identités témoins, chacune utilisant ML-DSA-65 et SLH-DSA-SHA2-128f. Les politiques antérieures autorisent les changements. Seules les décisions institutionnelles comportent une date UTC simulée. Les mois de paiement découlent de la projection liée à H1 et de l’ordre fixé. Les deux reconstitutions écartent l’état en mémoire et conservent les pièces signées. Les comptes, la créance provisionnée et les objets applicatifs sont propres à cet essai limité. L’expérience ne certifie aucun paiement commercial, aucune garde indépendante, aucun déploiement réel, aucune décision de vacance permanente, aucune migration cryptographique future ni l’écoulement de siècles. Les 163 réserves opérationnelles et W28 demeurent inchangés.
