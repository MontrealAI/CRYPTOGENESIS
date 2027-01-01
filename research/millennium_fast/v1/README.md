# MILLENNIUM Ω × FAST TAKEOFF Ω
### 2027 — 3027  ·  Édition 1.3  ·  SOVEREIGN Ω

![MILLENNIUM Ω · One city, one leaf / Une ville, une feuille](frontier/art/keepsake.webp)

[Data catalogue · Catalogue des données](Archive.md) · [English · Atlas](https://montrealai.github.io/CRYPTOGENESIS/millennium-v1/index.html) · [Français · Atlas](https://montrealai.github.io/CRYPTOGENESIS/millennium-v1/fr.html)

*Pages links become available after deployment. Les liens Pages sont activés après le déploiement.*

*What if a civilization could evolve for a thousand years, without losing the sovereignty of a single individual?*

*Et si une civilisation pouvait évoluer pendant mille ans sans que personne ne perde sa souveraineté?*

## 1.3 · The cost of keeping a promise / Le coût d’une promesse tenue

[Briefing](https://montrealai.github.io/CRYPTOGENESIS/millennium-v1/Briefing.html) · [Synthèse](https://montrealai.github.io/CRYPTOGENESIS/millennium-v1/Briefing.html#fr) · [Gallery / Galerie](https://montrealai.github.io/CRYPTOGENESIS/millennium-v1/Millennium-Gallery.html) · [Acceptance / Qualification](edition/Acceptance.md) · [Build guide / Guide](edition/Guide.md) · [Verification / Vérification](edition/Verify.py)

The two permanent entry pages pass the language and fragment to one standalone file. [Direct reader · EN](https://montrealai.github.io/CRYPTOGENESIS/millennium-v1/Millennium-Live.html?lang=en) · [Lecteur direct · FR](https://montrealai.github.io/CRYPTOGENESIS/millennium-v1/Millennium-Live.html?lang=fr-CA). Both entry pages pin the standalone digest and preserve the same local links in the extracted copy. Les deux points d’entrée transmettent la langue et la section choisies au même fichier autonome, dont l’empreinte est inscrite dans chaque page.

The four source volumes, research and reports are frozen. The site offers a browser-assembled ZIP to avoid duplicating hundreds of megabytes on Pages. The browser checks each volume, all member hashes and the final ZIP against the detached manifest. For a source build in a fresh checkout run these commands from this directory. The output includes every advertised file alongside the archive. Compare the ZIP hash with the separate public manifest.

Les quatre volumes sources, les recherches et les rapports sont préservés. Le navigateur assemble le ZIP à partir de fragments publics identifiés par révision et vérifie les empreintes des volumes, des fichiers et du ZIP. Pour reconstruire la collection dans une copie neuve du dépôt, exécutez les commandes suivantes à partir de ce répertoire. Les fichiers annoncés sont également écrits à côté de l’archive.

~~~sh
mkdir edition-output
(cd edition-output && python3 -IB ../assemble.py && sha256sum -c Collection-SHA256.txt)
python3 -IB edition/Verify.py edition-output
~~~

[Historical rebuild · Reconstitution historique](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/53091838823/job/164404900944). The original source manifest below covers 1.2. The current download manifest is [here](https://montrealai.github.io/CRYPTOGENESIS/millennium-v1/Collection-SHA256.txt). Le manifeste source de la version 1.2 est conservé. La version 1.3 produit les deux noms de manifeste, dans l’archive et à côté de celle-ci.

## Living Frontier Observatory · Observatoire vivant des avancées

[Reproduction and evidence · Reproduction et preuves](frontier/README.md) · [After the last sale · Après la dernière vente](frontier/after/README.md) · [One century, two continuations · Un siècle, deux prolongements](frontier/joint/README.md) · [Inventory · Inventaire](frontier/inventory.sha256)

**Open Millennium-Live.html first.** The 36 shared CENTURY × MILLENNIUM scenarios start with FAST and a monthly check of the signature size. In December 2035 the map exceeds the modeled limit by 474 bytes. Follow one decade on the ginkgo leaf, then compare operating results. Two [further tests](frontier/framing/README.md) explore what grouping transactions would cost if the later five-frame experiment could be repeated. The physical study tests 17 paths under different assumptions after 2126. The three existing watches supplied seven current references. None warranted a parameter change. All figures are conditional. Neither historical TEST run issued SOV or earned commercial revenue.

**Ouvrez d’abord Millennium-Live.html.** Les 36 scénarios communs à CENTURY et à MILLENNIUM s’ouvrent sur un décollage rapide et un contrôle mensuel de la taille des signatures. En décembre 2035, la table dépasse de 474 octets la limite simulée. Suivez une décennie sur la feuille de ginkgo, puis comparez les résultats. Deux [essais supplémentaires](frontier/framing/README.md) évaluent le coût du regroupement si la livraison en cinq trames pouvait se répéter. L’étude physique explore 17 trajectoires selon d’autres hypothèses après 2126. Aucune des sept références issues des trois veilles ne justifiait de modifier les paramètres. Ces résultats sont conditionnels. Les deux essais TEST n’ont donné lieu à aucune émission de SOV ni à aucune recette commerciale.

~~~sh
cat download/Millennium-Frontier.zip.?? > Millennium-Frontier.zip
cat download/Living-Frontier-v1.zip.?? > Living-Frontier-v1.zip
grep '  .*Frontier.*zip$' SHA256SUMS.txt | sha256sum -c -
unzip -q Millennium-Frontier.zip -d frontier-kit
unzip -q Living-Frontier-v1.zip -d living-451
(cd frontier-kit && sha256sum -c SHA256SUMS.txt)
(cd living-451 && sha256sum -c SHA256SUMS.txt)
~~~

Use **frontier-kit** as the **frontier** working directory described in the extracted guide. Les commandes du guide extrait se lancent à partir de **frontier-kit**.

### Complete collection · Collection intégrale

From this research directory in a checkout, run the [offline packager](assemble.py) in a fresh directory. It checks the four ZIPs and rebuilds the single collection with both languages, the earlier readers, all downloads and the public TEST evidence. The successor uses fixed ZIP headers and stored entries. Each extracted file has an independent digest.

Dans ce répertoire de recherche, lancez le [programme d’assemblage](assemble.py) dans un nouveau dossier. Il vérifie les quatre archives et produit la collection intégrale avec les deux langues, les lecteurs antérieurs, les téléchargements et les preuves TEST publiques. Les entrées du ZIP ont des en-têtes fixes et sont stockées sans recompression. Chaque fichier extrait possède sa propre empreinte.

~~~sh
mkdir offline
(cd offline && python3 -IB ../assemble.py)
~~~

## Earlier editions · Éditions antérieures

**Supplement 1 · 474 bytes.** [Compare the current encoding with the ten original reference paths](frames/Reading.md). The updated offline reader opens the original scenarios and two matched FAST variants. [Monthly results](frames/monthly.csv) · [No redesign](frames/persistent.csv) · [Supplement inventory](frames/inventory.sha256). The earlier reports and archive retain their exact original scope.

**Supplément 1 · 474 octets.** [Comparer la limite d’encodage avec les dix scénarios initiaux](frames/Reading.md). L’atlas mis à jour ajoute deux variantes appariées du scénario rapide. Les deux rapports et l’archive d’origine gardent leur portée exacte.

~~~sh
cat download/Millennium-Frames.zip.?? > Millennium-Frames.zip
grep '  Millennium-Frames.zip$' SHA256SUMS.txt | sha256sum -c -
unzip -q Millennium-Frames.zip -d frames-kit
(cd frames-kit && sha256sum -c SHA256SUMS.txt)
~~~

Open **frames-kit/Millennium-12.html** in a browser. For reproduction, use **v1** as the extraction directory for the original kit.  
Ouvrez **frames-kit/Millennium-12.html** dans un navigateur. Pour la reproduction, extrayez l’archive initiale dans le dossier **v1**.

Start with **July 2287**. Two simulated economies face the same archive failure. Only one can prove enough of its history to resume settlement. All ten trajectories, complete accounting and a new 50-block TEST experiment are in the archive. For the older 888-atom payment, see the [original evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8242884956).

Commencez en **juillet 2287**. Deux économies simulées subissent la même perte d’archives. Une seule peut établir son historique et reprendre les règlements. L’archive contient les dix trajectoires, les comptes et un nouvel essai TEST de 50 blocs. Le paiement de 888 atomes conserve son historique d’origine.

[Results · Résultats](research/data/summary.csv) · [Audit](Audit-EN-FR.md) · [Sources](Sources.md) · [Model · Modèle](research/horizon.js) · [Replay · Rejeu](audit/verify_all.py) · [Native TEST](native/README.md) · [Reader · Lecteur](design/atlas.js) · [Provenance](art/Provenance.md)

### Reconstruct the entire edition · Reconstituer l’édition intégrale

From this directory in a checkout, use the following commands. The 16 files are ordered fragments of one standard ZIP, stored as ordinary Git objects. The public site assembles a single download during staging. The code shown alongside the fragments is a review copy. Run the full experiment in the extracted directory, where all dependencies, datasets, fonts, illustrations and public receipts are together.

Dans une copie du dépôt, exécutez les commandes ci-dessous à partir de ce dossier. Les 16 fragments forment une seule archive ZIP ordinaire. La préparation du site les réunit en un seul téléchargement. Le code présenté ici facilite l’examen. Exécutez l’expérience dans le dossier extrait. Les données, les polices, les illustrations et les reçus publics y sont réunis.

~~~sh
cat download/Millennium-v1.zip.?? > Millennium-v1.zip
grep '  Millennium-v1.zip$' SHA256SUMS.txt | sha256sum -c -
unzip -q Millennium-v1.zip -d v1
cd v1
sha256sum -c SHA256SUMS.txt
python3 -IB audit/verify_all.py
python3 -B design/projection.py
~~~

The ten-path reader **Millennium-Omega.html** remains available offline. Switch languages at the top. See the README inside the ZIP for native replay, both reports, data definitions and rendering. Online editions are staged under `millennium-v1/index.html` and `millennium-v1/fr.html`. [Download hashes](SHA256SUMS.txt) and [ZIP inventory](inventory.sha256) cover different sets of bytes.

Le lecteur initial **Millennium-Omega.html** reste disponible hors ligne. Le choix de la langue se trouve en haut de la page. Le guide de l’archive présente les deux rapports, le rejeu natif, les définitions et la mise en page. Les empreintes des téléchargements et le manifeste interne portent sur deux ensembles de fichiers distincts.

### Scope · Portée

All amounts are conditional or valueless TEST. The first century is pinned to [#451](https://github.com/MontrealAI/CRYPTOGENESIS/pull/451). Independent implementations share one administration. No adoption, live authority change, real financial SOV or launch action. All 163 operational HOLDs remain. W28 stays separate.

Les montants sont hypothétiques ou exprimés en TEST sans valeur. Le premier siècle reprend la version précisée dans la demande nº 451. Les programmes de vérification distincts relèvent de la même administration. Aucune adoption, modification des pouvoirs réels, activation financière du SOV ni mise en service. Les 163 réserves opérationnelles demeurent en vigueur. W28 reste distinct.

### Additional native check · Contrôle natif complémentaire

[Fresh full V5 replay](Millennium-V5-Native-Supplement.json) · [Nouveau rejeu intégral de V5](Millennium-V5-Native-Supplement.json)  
SHA-256 `37748dd3aee9ca98bca167e408d265031149063669dff22d7f2c19c3da701046`

Completed after the ZIP was frozen. The full re-execution of the 1,953 historical blocks matched the earlier report. The supplement is external to the 181-member inventory.  
Réalisé après le gel de l’archive ZIP. Le rejeu intégral des 1 953 blocs historiques concorde avec le rapport antérieur. Le supplément est distinct du manifeste des 181 fichiers.
