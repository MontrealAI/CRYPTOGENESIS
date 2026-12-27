# Three Linux guest boots · TEST only

This supplemental experiment runs the frozen RC7 wheel and the reviewed #389 custody modules under three independently booted Linux kernels on one disposable runner. It exercises guest replacement with a common administrator. It grants no custody transfer, authority to open a network, assurance about physical machines, or access to the original LIGHT request.

### What counts

The harness checks the exact hashes of the outer ZIP, paired ZIP, wheel and three Python modules. The download step reads one fixed build artifact. A later reproduction can use the same bytes rebuilt from source after that artifact expires. The build uses the pinned Python container. Debian kernel and QEMU packages are test infrastructure, obtained at build time. This boot harness does not claim byte-for-byte reproduction of an OS image.

The isolated test container has no network, no ordinary writable layer and no host storage mounted. It starts three QEMU kernels with a common read-only kernel and initial RAM image, distinct private memory and no virtual NIC. Each kernel starts its own worker automatically at boot. The two original workers receive identical copies of the encrypted fixture, including the guard, and communicate with voter pairs AB or BC using dedicated virtual serial channels. Three persistent voter processes outside the guests use separate directories in temporary storage. They outlive the worker kernels. Only the trusted disposable harness provisions credentials. No private material is written to the workflow log or an artifact.

The exercise requires three distinct guest boot IDs, one winning checkpoint, destruction of the winning guest, agreement by all three voter pairs and an authenticated recovery from the voters in a guest with an empty worker volume. It requires two timer renewals, an unchanged synthetic pending journal, refusal of the old copy and rejection after two durable STOP votes. A failure is inconclusive. The serial channel topology represents a partition. This is a common-host guest test, with no independent administrators, physical power-cycle test, duplicated voter majority, operational signer or public settlement. The 25 TEST entry is invented test data. Never supply an existing profile, key, journal or address.

Run from this directory on a disposable x86-64 Linux Docker host using a verified copy of SOVEREIGN-TEST-RC7.zip.

```sh
bash build.sh /absolute/path/SOVEREIGN-TEST-RC7.zip
bash run.sh
```

### Français

Trois noyaux Linux démarrent séparément sur une seule machine d’essai. Deux invités reçoivent chacun une copie complète du même dossier de garde chiffré. Les paires AB et BC ont un votant en commun. Le banc d’essai doit obtenir un seul résultat, détruire l’invité retenu et retrouver le journal dans un troisième invité vierge. Il exige deux renouvellements, le refus de la copie périmée et un arrêt confirmé par deux votants.

Les identités et la demande en attente sont fictives. Le même administrateur garde le contrôle des votants et des machines virtuelles. L’essai ne prouve ni l’indépendance physique, ni la reprise après une panne du serveur de vote, ni le règlement d’une demande réelle. Ne fournissez aucun secret ou portefeuille. Aucun accès au réseau public et aucune autorisation d’ouverture.
