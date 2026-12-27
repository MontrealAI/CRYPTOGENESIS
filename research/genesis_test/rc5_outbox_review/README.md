# RC5 TEST · Interrupted wallet payments

This is an inactive Linux review adapter for the desktop wallet at
[d37e36e](https://github.com/MontrealAI/CRYPTOGENESIS/pull/384).
It is outside the installed wheel. No shipped client or network is changed.

The previous interruption trial retained the original envelope in the caller.
Here a replacement wallet reads the private outbox after the writer dies. A file
can be the only copy before publication or a second name for an already
published inode. The original pending list reports only transaction filenames.
On a disposable copy the installed application dispatched a distinct, valid
transfer with the same actor and nonce as a staged payment to a local test sink.

## Behavior

Use ReviewWallet only in an isolated test with the normal exclusive wallet
instance lock. Its routes are bound by the installed WalletApplication.
The additional lock serializes cooperating submit and forget calls. The
inventory binds canonical bytes to the selected network, computes the native
transaction ID, checks private ownership and link counts and holds ambiguous
entries. Identity and nonce checks also cover the native fee sponsor slot.
The 128-record bound counts a valid hard-link pair once. The independent
expected ID must come from an earlier trusted record. An inspection match
is local evidence only. It grants no signing, delivery or settlement authority.

The test adapter will refuse a repeated ID without a certified receipt, including
an explicit retry. It holds different IDs reserving the same account nonce.
A fresh request still traverses the native preview, staging and gateway path.
Only an ordinary pending entry with a certified receipt can be explicitly
forgotten. There is no automatic promotion, cleanup, retry or release on expiry.
A malformed file can hold the queue for manual review. This trades availability
for protection against an ambiguous second dispatch.

## Reproduction

Use Linux with Python 3.12.16, OpenSSL 3.5.10 and the independently authenticated
TEST delivery from [the exact hosted build](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52046684398).
Run from this directory with WHEEL pointing to the extracted TEST wheel.
The digest comparison is an additional check. It cannot establish provenance alone.

```sh
set -eu
umask 077
work=$(mktemp -d)
echo "dc740950a2ef6c606044b13aeca1a5591d414716cc8de8f9b132ce61b30eb825  $WHEEL" | sha256sum -c -
python3 -m pip install --no-index --no-deps --no-compile --target "$work/installed" "$WHEEL"
PYTHONPATH="$work/installed" python3 -Bu test_guard.py -v
```

The local run used separate four- and seven-validator fixtures, each with its
own signers and 10,000 disposable units. Each fixture stopped four writers
before publication and four just after linking. Each found eight IDs, held 16
same-ID or competing submissions and certified one unrelated payment after a
lost acknowledgement. Independent native replay checked the new tip and
supply. A separate 12-way race allowed one delivery to the local sink.
Synthetic capacity entries and the fee sponsor projection are structural tests.
They are excluded from the native receipt count. Earlier harness work omitted
two envelope fields and failed native preview. The final trial uses the native
envelope constructor with the original verifier intact.

One machine, disposable validator roles, no public transport. This does not
prove separate custody, cross-device exclusion, a live grant, browser behavior
or a replacement for a failed disk. Directory ownership and the application
lock are trusted. The adapter does not defend against a hostile process running
under the same operating system identity. Preserve private staging files.
Never infer delivery from a file or repeat the original Community request.

## Français · Paiements interrompus

Cet adaptateur d’essai Linux reste séparé de la version distribuée. Une panne
peut laisser le seul exemplaire d’un paiement signé dans un fichier temporaire.
Le portefeuille initial ne l’affichait pas dans sa liste et acceptait un autre
paiement portant le même numéro de séquence.

La version à l’étude examine les fichiers privés sous verrou, distingue les
liens physiques et bloque les demandes concurrentes du même compte portant
le même numéro. La concordance d’un identifiant local ne prouve aucun règlement.
Seul un reçu certifié permet de confirmer le paiement. Préservez les fichiers
et ne renvoyez aucune demande incertaine.

Sur une seule machine, chaque groupe de quatre ou sept validateurs a retrouvé
huit identifiants après huit interruptions. Dans chaque groupe, un paiement
distinct a été certifié et rejoué. Une seule des douze demandes concurrentes
a atteint le récepteur local. Aucun transfert public, changement de garde ou
versement de 25 TEST sur Community.
