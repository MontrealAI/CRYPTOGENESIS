# Two copies of the TEST guard / Deux copies du contrôle de garde

**Offline experiment.** RC7's original local lock still protects one directory.
This separate exercise gives two complete copies of the encrypted worker
volume different local locks. A trusted custodian must also obtain the
same decision from two of three persistent voters outside both copies.
No switch enables this path for operational signers. Never give this code
a real key, journal, wallet, provider account or network identity.

## What changes

* Each voter serializes its own private pipe requests and syncs its own
  authenticated record before replying. A replacement must identify the
  exact previous pointer and strictly advance the worker number. A renewal
  must retain that worker and advance the encrypted state. Each operation
  draws a new random claim. The two required voter sets always intersect.
  A shared voter cannot consume the same head for two different claims.
* A quorum claim precedes the first witness approval. The trusted signer
  rechecks the claim, local guard, expiry and STOP between approvals and
  before publishing. The test witnesses sign only RC7's fixed synthetic
  checkpoint. A lost reply cannot clear a claim. An interrupted signing
  majority remains held even when all processes restart.
* A returning voter verifies two distinct dual-family signatures over the
  identical history, scope and encrypted snapshot. Its old pointer must be
  in the certified prefix. An old or same-position certificate cannot
  undo a claim. The monotonic history records pointer hashes. This is
  bounded by the existing codec and disposable operating window.
* STOP persists separately and takes precedence over recovery. Report
  success only after at least two voters have synced it. A single reachable
  voter cannot confirm STOP. Keep the external shutdown control in place.
  An operation already in a cryptographic primitive cannot be interrupted.
  A broken private pipe is retired. Its partial reply never counts.

## Reproduce

Use the [paired workflow](../../../.github/workflows/test-rc7-pair.yml) or a
clean Linux x86-64 account with CPython 3.12, OpenSSL 3.5, libsodium,
cryptography 50.0.0 and the verified RC7 TEST wheel installed in a dedicated
environment. Keep the workflow's paths for the reviewed custody module and
these files. From the checkout root run both commands.

```sh
CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3 \
  python3 -IB research/genesis_test/rc7_custody/check.py
CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3 \
  python3 -IB research/genesis_test/rc7_custody/check_rotation.py
```

The nine checks cover two intersecting partitions, real witness approvals,
restart of all voters, loss of the winning directory, replacement through
the other majority, two timed renewals, concurrent recoveries, lost replies,
a SIGKILL after the first approval, STOP after one approval, a silent voter,
an unavailable majority, stale recovery, certificate substitution, different
identities, corrupt data and the clock boundary. The unresolved reservation
is synthetic. There is no dispatch function.

The second command runs two further trials. In the first, two candidates race
with different pairs of voters. Each of the six ordered combinations must
produce exactly one winner. All three pairs must agree after rejoining.
The second trial rotates through 16 successive workers. Both trials verify
the held journal, two current approvals and STOP after a restart.

## Trust boundary

One account provisions temporary voter identities, AES wrapping material and
the trusted signer processes. The wrapping key stays outside the cloned files.
The custodian processes receive it from the test supervisor. The voters use
separate processes and directories on **one host**, with dedicated private
pipes. Only the trusted signer can submit transitions. The exercise assumes
correct, non-duplicated voters, trustworthy clocks, durable local writes and
cooperating signer code. It does not fence a copied voter majority, a process
with raw keys that ignores the protocol, or old operational credentials.
No boot service, physical host migration, independently administered vault,
validator finality, network partition in the field or public uptime is claimed.
Use the existing [field criteria](../../../qualification/v888_evidence/FIELD.md).
The original LIGHT request stays on hold with the sole controller.

## Français

Deux copies complètes du dossier de travail chiffré ont chacune leur verrou.
Pour agir, le processus de garde doit aussi obtenir le même accord de deux
des trois votants externes. Chaque votant conserve sa décision avant de
répondre. Le remplaçant doit désigner le prédécesseur exact. Le votant de
retour vérifie deux signatures distinctes, chacune issue des deux familles,
ainsi que l’historique. Une réservation interrompue reste bloquée. Deux
confirmations durables sont nécessaires pour constater l’arrêt.

Exécutez les deux commandes sur un hôte Linux jetable avec la distribution
TEST vérifiée. La seconde ajoute six courses entre douze candidats puis seize
remplacements successifs. Chaque course doit désigner un seul gagnant. Après
resynchronisation, les trois paires doivent être d’accord. L’arrêt doit
persister après redémarrage. Ces essais utilisent des processus séparés sur la même
machine, sous un seul compte. La clé de chiffrement reste hors des copies.
La reprise après la perte d’un dossier ne démontre ni une garde indépendante
ni le remplacement physique de l’hôte. Ne copiez jamais le quorum des votants
et n’importez aucun secret réel. Conservez la demande LIGHT d’origine sans
la relancer. Aucune autorisation de déploiement.

## Loss of the supervisor / Perte du superviseur

Run `python3 -IB research/genesis_test/rc7_custody/check_cold.py` in the same installed TEST environment. The enroller exits first. A disposable test harness retains only four random unlock inputs and checks the outcomes. It starts a new supervisor and three new voter processes at each boot. Each voter reads its own encrypted fixture. No prior head, checkpoint or worker name is passed back to the supervisor. All four processes are killed between boots.

The first history requires recovery from the voters after taking each worker offline, one scheduled renewal, refusal of the retired worker, and STOP after a second loss. The second loses the supervisor after the first witness approval. A claim must survive and keep all replacements on hold. Seven supervisor starts and 21 voter starts share one Linux host, one administrator and one external fixture harness. There is no host independence, live signing or payment. These synthetic unlock inputs are never written into worker directories.

Exécutez la commande ci-dessus dans le même environnement TEST. Après chaque arrêt forcé, trois nouveaux votants et un nouveau superviseur doivent retrouver leur état sans recevoir le dernier bloc du banc d’essai. Le premier scénario vérifie le remplacement, le renouvellement et l’arrêt durable. Le second interrompt le superviseur après la première approbation et exige le maintien du blocage. Les quatre moyens de déverrouillage fictifs restent en mémoire dans le banc d’essai. Les sept démarrages du superviseur et les 21 démarrages des votants partagent une seule machine et une seule administration. Aucun paiement réel.
