# LIGHT TEST · Public recovery on a different host

The [two-job procedure](../../../.github/workflows/light-public-host-recovery.yml)
uses only the published TEST archives, the pinned overlay and newly generated
disposable histories. There is no operator input, AWS integration, enrollment,
network activation or signing-key transfer.

The publisher exits before export. Copy only the public records for the
renewed H6 grant and H7 payment with their public verification commitments.
The original history file, runtime, browser directory, secret material and
signer storage are excluded. The workflow passes the expected file digest
independently as a job output. This binds the transfer inside the run. It
does not replace an independent authority or prove custody.

A second Linux runner must have a different kernel boot identity. It
authenticates the software again. It checks the run, attempt, source revision
and cutoff, rebuilds the content links, verifies each of the two signed
updates, then compares the reconstructed history with the original
commitment. Native replay checks every height, all three retained receipt
digests, the H6 grant and H7 payment, supply and account balances. Two empty
browser profiles discover the reconstructed ledger over verified loopback
HTTPS and independently check the H5 and H7 payment IDs. The observer has
no submission path and must stop serving at shutdown.

The jobs use the same trust domain. All transactions are disposable. The
ten-minute limit is measured from before the test publisher starts. Queue
delays count. Start a new disposable trial if the commitment expires.
Never extend a checkpoint, alter the host check or substitute live records.

## Français · Rétablir les reçus sur un autre hôte

Le premier hôte produit un historique jetable et arrête le processus de
publication. Seules les preuves publiques et leurs empreintes sont transmises.
Le second hôte doit avoir une identité de démarrage distincte. Il authentifie
les logiciels, reconstruit les données publiques et vérifie les attestations
des témoins, les reçus des blocs 5 à 7, le solde et la conservation des
10 000 TEST. Les navigateurs français et anglais utilisent des profils neufs
et vérifient localement les deux paiements.

Le délai de dix minutes inclut l’attente du second hôte. Le service reste
limité à la boucle locale et refuse les envois. Aucune clé de signature
n’est transférée. Cet essai ne démontre ni la garde indépendante ni le
règlement de la demande publique initiale.
