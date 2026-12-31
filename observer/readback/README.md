# SOVEREIGN Ω NODE • TEST-Y H15

[Observer downloads / Téléchargements](https://github.com/MontrealAI/CRYPTOGENESIS/tree/485d65ffd0aca16d85c690033e36ba6e3140a896/observer/node/) · [Debian](debian/) · [Source](https://github.com/MontrealAI/CRYPTOGENESIS/pull/459)

## What the two readers agree on

The installed reader and a separate execution of the original TEST-Y code agreed on the chain, tip, state root and five transfer envelopes. The browser checked 180 signatures. The native runtime replayed the 15 blocks, including nine committed computations. Both the public ZIP and a directory containing the same 31 records produced the same native report. At block 15 the visitor had spent 1,838 atoms plus 27 in fees and had 8,135 left. The total was 10¹⁸ TEST atoms. Neither result attests to present availability.

The receipt for block 13 survived a cold start. An unknown ID remained unresolved. The installed reader cleared the last result on a damaged archive and accepted the original again. The original code rejected the 37 other transaction kinds tested after block 12. The word HOLD in admission.json means this predecessor admitted no proposed transition. No new enrollment, voter, mandate, financial right or key was created.

This follow-up leaves #459 and its 15 staged files intact. One local Debian 13 amd64 host, two disposable execution installations using the authenticated RC9 wheel, an unprivileged dpkg root and Chromium 158. Separate hosted Chrome 159 results are in hosted-browser.json. Neither host represents an independent network operator. No macOS, Windows, physical handset, desktop-shell integration, external network or OCI qualification is inferred.

## Les deux vérifications concordent

Le lecteur installé et le moteur d’origine de TEST-Y donnent les mêmes résultats pour l’identité de la chaîne, le dernier bloc, la racine d’état et les cinq virements. Le navigateur a vérifié les 180 signatures. Le moteur natif a réexécuté les 15 blocs, dont neuf calculs validés. Il a produit le même rapport à partir du ZIP public et des 31 fichiers séparés. Au bloc 15, le compte visiteur avait versé 1 838 atomes et payé 27 atomes de frais. Il lui restait 8 135 atomes. Le total demeurait de 10¹⁸ atomes TEST. La disponibilité actuelle du réseau reste inconnue.

Le reçu du bloc 13 a été retrouvé après redémarrage. Un identifiant inconnu demeure sans réponse. Le lecteur installé a effacé le résultat précédent devant une archive altérée, puis accepté de nouveau l’original. Le moteur d’origine a refusé les 37 autres types d’opérations mis à l’essai après le bloc 12. La mention HOLD dans admission.json indique qu’aucune transition proposée n’a été admise. Ces vérifications ne confèrent aucun droit de vote, d’inscription ou de dépense.

Les fichiers de la demande d’intégration nº 459 sont inchangés. Les essais locaux ont eu lieu sur une seule machine Debian 13 amd64. Les deux installations temporaires du moteur reposent sur la même distribution RC9. La trousse Debian a été installée dans un répertoire isolé. Chromium 158 a ouvert le fichier installé. L’essai hébergé sous Chrome 159 est distinct. Ces essais ne démontrent ni une administration indépendante ni la mise en service du réseau. Les appareils physiques, les autres systèmes, le lancement par le menu du bureau et les conteneurs restent à vérifier.

## Repeat / Refaire les essais

Obtain a trusted copy of the project with both Git commits in source.json and the original runtime commit cf97c8d2372962af6139e35fb7949cb2ed088c83. Use a new private folder. SITE is the complete staged Explorer root at the candidate commit. Use the public TEST-Y files only. For the browser test, work from a scratch copy of this directory. The test writes local screenshots and observations.json there. Use Python 3.12, Playwright 1.62 and your verified Chromium executable. Keep browser protections enabled. Use Linux x64 with OpenSSL 3.5, libsodium and libseccomp for native replay. The two pinned sets of wheels and cryptography 51.0.0 are the inputs specified by the original runtime Dockerfile. Prepare them as described below. All installation and replay steps afterwards use local bytes.

Utilisez une copie de confiance du projet contenant les révisions indiquées dans source.json et la révision d’origine cf97c8d2372962af6139e35fb7949cb2ed088c83. Travaillez dans un dossier privé neuf. SITE est la racine complète du site préparé à partir de la version candidate. Utilisez uniquement les données publiques de TEST-Y. Copiez ce répertoire avant l’essai, qui écrit des captures locales et observations.json. Prévoyez Python 3.12, Playwright 1.62 et un exécutable Chromium vérifié. Conservez les protections du navigateur. Le moteur natif requiert Linux x64, OpenSSL 3.5, libsodium et libseccomp. Après la préparation des dépendances du moteur d’origine, l’installation et la réexécution utilisent les fichiers locaux.

~~~sh
# Run in a scratch copy of readback. REPO, SITE and CHROME are absolute paths.
set -eu
sha256sum -c SHA256SUMS
unzip -q "$SITE/node/Sovereign-Node-H15.zip" -d portable
python3 -B check.py "$SITE" "$CHROME"
python3 -IB debian/test.py "$SITE/node" debian/omega-h15.deb
dpkg-deb -x debian/omega-h15.deb check-root
python3 -B installed.py check-root "$CHROME" report.json
mkdir cache
q="$REPO/research/genesis_test/constitutional_testnet/compute"
echo 'cryptography==51.0.0 --hash=sha256:f757462a434cacd8ce84f669b6ff375bf4dcf15588bbba66fa8fd0ddb8b6483d' > aes.txt
for lock in "$q"/{fork,prague}-linux-x64.txt aes.txt
do
  python3 -Im pip download --only-binary=:all: --no-deps --require-hashes -d cache -r "$lock"
done
kit=SOVEREIGN-NODE-RC9-531461ada348-TEST
echo "faf81c4c45c502b249cbf57caf16f9ac77868c518bd2a54c83164b62922ccfd2  $SITE/test-y/$kit.zip" | sha256sum -c -
unzip -q -j "$SITE/test-y/$kit.zip" '*.whl' -d wheel
bash native.sh "$REPO" "$SITE" wheel/*.whl cache repeat
~~~

The dpkg test installs into a disposable root. The separate extraction above lets a browser recheck identical bytes after the lifecycle test removes that root. Use the original native report for comparison. A second native installation must reproduce the four JSON results byte for byte. The browser test uses only local files or an ephemeral loopback server. Error history includes a denied attempt to set root ownership in the unprivileged root, a browser automation expression refused by CSP and an initial count of seven product cards that omitted the three metadata links. The final tests map ownership only in that temporary database, use DOM locators and check all ten downloads in each language.

Le test dpkg utilise une racine temporaire. L’extraction séparée permet de relire les mêmes octets après la désinstallation. Comparez les résultats au rapport natif d’origine. Une deuxième installation doit reproduire exactement les quatre fichiers JSON. Le navigateur ne consulte que les fichiers locaux ou le serveur de bouclage temporaire. Le premier essai d’installation n’a pu attribuer les fichiers au superutilisateur. Le navigateur a refusé une expression de test contraire à sa politique de sécurité. Le premier décompte omettait les trois liens de métadonnées. La vérification finale adapte les propriétaires dans la base temporaire seulement, sélectionne les éléments de la page et contrôle les dix téléchargements dans chaque langue.
