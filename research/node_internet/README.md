# SOVEREIGN Ω NODE v8.8.8 ∞

[Start here / Commencer](../../docs/node-internet/START.md) · [Linux](native/README.md) · [Economics / Économie](economics/README.md) · [Lineage / Filiation](checks/lineage.json)

## What survives an outage? · Que reste-t-il après une panne?

The [original observer](https://github.com/MontrealAI/CRYPTOGENESIS/tree/485d65ffd0aca16d85c690033e36ba6e3140a896/observer/node) stays at its original commit. On the merged inputs of #450 and #452, 13 of 15 files are identical. Only two whole-script digests in provenance.json changed, plus the resulting SHA256SUMS. The #456 pages use the integrated TEST-Y verifier. Overlong identifiers are refused without truncation. The two editions have separate paths and fixed inventories.

L’observateur initial est conservé à sa révision d’origine. Sur les sources intégrées des nº 450 et 452, treize fichiers sur quinze sont identiques. Les deux empreintes de scripts et le manifeste qui les couvre ont changé. Les pages du nº 456 emploient le vérificateur TEST-Y intégré. Les identifiants trop longs sont refusés sans troncature. Chaque édition a sa propre adresse et son inventaire.

* **node/** — Historical reader, both ZIPs and both illustrated guides. Lecteur historique, deux ZIP et deux guides illustrés.
* **node-internet/** — Browser and CLI retrieval, local console and Linux follower. Récupération Web et en ligne de commande, console locale et suivi sous Linux.
* **foundation/** — Verify the initial transfer without a wallet. Retrouver le virement initial sans portefeuille.

[Internet readback](checks/internet.json) · [Four processes](checks/four-process.json) · [Crash and restart](checks/restart.json) · [Two installations](checks/installed.json) · [Archive](checks/edition.json) · [Headless](checks/headless.json) · [PDF](guides/review.json)

These TEST reports concern different histories. The fixed TEST-Y reader checks the original H15 archive and 180 signatures. A cold reader reached the same receipt through two public paths on one provider. The separate Linux follower used four local validator processes, signed catalogs and an approved IPv6 relay on loopback. A new client needs an authenticated contact. A dead contact list alone cannot establish a route. The service supervisor recovers a child crash while its parent remains running. Independent field operation, automatic recovery of a lost machine, exclusive custody and next-day continuity remain unproven. Public enrollment and settlement stay closed.

Ces résultats portent sur des historiques TEST distincts. Le lecteur TEST-Y contrôle les 180 signatures de l’archive H15. Les deux voies publiques mènent au même fournisseur. Le client Linux a suivi un essai local avec quatre processus de validation, des catalogues signés et un relais IPv6. Un nouveau client a besoin de coordonnées authentifiées. Le superviseur peut relancer un processus interrompu tant qu’il reste lui-même en marche. L’exploitation indépendante, la reprise après perte d’une machine, la garde exclusive et le retour le lendemain restent à démontrer. L’inscription et les paiements publics demeurent fermés.

## Reproduce · Reproduire

Use a fresh full checkout, Python 3.12, Node.js 24 and the [native host requirements](native/README.md). Run each build in a new directory. The network test intentionally stops its own disposable download. Run it in an empty folder containing the extracted Internet-Headless.zip. Source availability, timing and the number of records in flight may vary. The receipt and archive must match.

Utilisez une copie complète, Python 3.12, Node.js 24 et les dépendances du client Linux. Chaque compilation exige un nouveau dossier. L’essai Internet interrompt volontairement son propre téléchargement temporaire. Exécutez-le dans un dossier neuf contenant le ZIP sans interface graphique décompressé. Le délai et le nombre de pièces en transit peuvent varier. Le reçu et l’archive doivent concorder.

~~~sh
python3 -B scripts/node_edition.py ../observer
python3 -B scripts/internet_edition.py ../internet
q=research/node_internet/checks
python3 -IB "$q/edition.py"
python3 -IB research/node_continuity/qualification/check_edition.py ../observer --sha256 f065368ae198804647e422e0e4e38b9a4b515cdfb5e11bc8be62318e415ba0ec
python3 -IB research/node_continuity/qualification/qualify.py . --heights 20 64
python3 -IB research/node_internet/native/verify.py . ../internet/Omega-Native-Follower-TEST.zip --validators
python3 -IB "$q/restart.py"
python3 -IBS research/operational_sovereignty/installation/test_payment_recovery.py
python3 -BS -m unittest research.service_cash.test_continuity research.service_cash.test_coverage
(cd research/node_internet/economics && python3 -B -m unittest test_study && python3 -B study.py | cmp - results.json)
python3 -B research/node_internet/guides/guides.py ../guides --fonts /usr/share/fonts/truetype/artifacts
python3 -Im zipfile -e ../internet/Internet-Headless.zip ../headless
(cd ../headless && python3 -IB "$OLDPWD/research/node_internet/checks/internet.py")
~~~

The separate controller retains the AWS rehearsal. This change requests no cloud activity, endpoint, secret, vote, signer replacement, chain change or financial action. Field readback requires an approved public profile and independently authenticated fingerprint, fresh witnessed head, signed routes and independent operator evidence. Preserve every prior receipt.

L’essai AWS demeure sous la responsabilité du contrôleur distinct. Aucune opération infonuagique, modification de chaîne, signature ou activation financière n’est demandée. Pour le terrain, il faut un profil public autorisé, son empreinte authentifiée séparément, une attestation récente, des routes signées et des preuves d’exploitation indépendante. Conserver tous les reçus antérieurs.
