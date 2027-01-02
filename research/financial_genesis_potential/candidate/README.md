# Financial candidate C1 · TEST only / Essai sans valeur

Isolated reproducible build on #462. Valueless synthetic keys, orders, receipts and service budgets. No live endpoint, launch instruction, adoption, credentials or real issue. A separate interpreter reconstructs every state and verifies the signatures. It shares the signature provider and discrete offer enumerator. A digest binds bytes, not external truth.

Compilation reproductible isolée à partir du travail intégré par la demande nº 462. Les ordres, les reçus et les budgets sont fictifs. Aucun accès au réseau ni aucune émission réelle. Une deuxième implémentation reconstitue les états et vérifie les signatures. Les deux utilisent le même fournisseur cryptographique et le même outil indépendant de dénombrement des offres.

From the parent directory / Depuis le dossier parent, Linux, Python 3.12+, OpenSSL 3.5, libsodium.

```sh
python3 -B successor/bootstrap.py
python3 -B candidate/build.py candidate.zip
python3 -m zipfile -e candidate.zip app
python3 -IB app/assurance.py
python3 -IB app/run.py new records
python3 -IB app/run.py read records "$EXPECTED"
```

EXPECTED is the second digest printed after Verified. Obtain it separately from the originator of the test. Each new execution generates a distinct TEST origin. Only the application archive is byte reproducible. Inspect the inventory before running any received software. The signed records contain public test keys only.

EXPECTED correspond à la deuxième empreinte après Verified. La recevoir séparément. Chaque exécution crée une origine distincte. Seule l’application se recompile à l’octet près. Vérifier la provenance du code avant de l’exécuter.

One synthetic authority precedes one assent. No power is derived from the opening itself. The five fixed jobs represent separate and fully specified test opportunities. No production route accepts new offers. The service envelope covers four finite periods, with no conversion between service points and TEST. The four procurement books outside the shared-risk case assume separate coverage. A result from one book cannot finance another.

Validators require three prepares, three confirmations and three final votes for the same block, plus two witnesses for admission. An isolated confirmation can change only on a strictly later prepare quorum. Durable final votes never change. Active roles run within one administration. Receipt search requires a separately pinned prefix. Loss of all freshness evidence, unavailable quorums, contested authority and real solvency remain outside these guarantees. No claim of universal progress or independent operators.

Les cinq commandes distinctes et le financement de quatre périodes relèvent exclusivement du scénario d’essai. Les votes définitifs restent irrévocables. Une confirmation isolée ne peut changer que sur preuve d’un nouveau quorum à un tour supérieur. La recherche d’un reçu exige un point de contrôle conservé séparément. Ces essais ne prouvent ni la continuité après la perte de toutes les preuves à jour, ni la solvabilité réelle, ni l’indépendance des exploitants.
