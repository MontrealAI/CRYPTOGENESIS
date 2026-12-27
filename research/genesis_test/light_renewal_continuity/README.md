# LIGHT · Preserve every renewal of a certified payment

**Isolated TEST evidence only.** The published H5 payment is the starting point for a public proof review. A later witness statement changes its receipt digest. The transaction, height, block, validator certificate, state and earlier proofs must stay fixed. The original operating service accepts the first H5 handoff and then expects the height to advance. This directory provides an independently testable journal and read-only feed for later proof renewals. It starts no service.

## What the review verifies

1. [Reopen the same historical payment](../browser_visitor_service/renewal_review/H5-EXTENSIONS.md) after the disposable producer exits. Three successive witness renewals must yield four settlement digests. Stale receipt and checkpoint pairs must fail.
2. [Authenticate the journal](JOURNAL.md) against public history, the original H5 commitments, the witness policy, the original four seat identities and independently retained persistence evidence. The observation must arrive before the earlier lease ends. Preserve all earlier records. Never clear an interrupted write or a grant reservation.
3. Recreate the public feed and each content identifier from verified bytes. After each renewal only three objects change. These are the witness checkpoint, settlement receipt list and tip chunk. The prior objects remain readable under their original identifiers. No record supplied by the controller is published as a public object.

The [workflow](../../../.github/workflows/light-renewal-continuity.yml) uses a measured public TEST runtime, the existing immutable overlay and temporary histories. Run the two checks below from this folder with its library and runtime settings. The original publisher stays unchanged.

```sh
umask 077
ulimit -c 0
python3 -ISBu check_continuity.py
python3 -ISBu check_public_view.py
```

## Integration boundary

After authentication, construct `LockedProjection(directory, payload=..., identities=..., stop=..., base=..., scope=..., guard=..., current_pin=...)` using the [journal inputs](JOURNAL.md). The read-only `current_pin()` must return the independently authenticated latest committed digest. Hold the existing owner lock through all reads and delivery. Neither the journal nor a browser can supply its own trust anchor. After a separately verified append and durable update of the independent commitment, call `refresh()`. It replays all links into a private buffer before publishing the replacement snapshot. The `snapshot()` result contains feed bytes and a fresh dictionary of content-addressed public bytes. A changed pin suppresses stale reads. A clock failure or STOP closes the view.

A different height requires a new authenticated base. No grant, payment, custody transfer, credential, signing path, network adapter or change to STOP is included. A failed or expired session requires incident review. Real commissioning must establish the controller's authority, exclusive custody, the latest journal pin outside the worker, synchronization with the publisher and admission process, and browser verification across renewal. These tests credit zero hours of public operation.

## Français · Conserver les preuves d’un paiement certifié

Cette vérification TEST hors ligne conserve les anciennes attestations, le paiement, le certificat des validateurs et l’état du registre. Un renouvellement ajoute trois objets publics. Il s’agit de l’attestation, de la liste des reçus et du segment de tête. Les anciennes références demeurent vérifiables. Chaque période doit commencer avant l’expiration de la précédente.

Sous le verrou exclusif, authentifier les mesures des quatre sièges, la dernière empreinte conservée séparément et l’horloge. La lecture reconstruit la totalité de l’historique avant de remplacer la vue en mémoire. Une divergence bloque la lecture. L’arrêt ou un recul de l’horloge ferme cette vue. Exécuter les deux commandes ci-dessus avec les paramètres de la procédure publiée. Les essais portent sur des historiques jetables des blocs 5 à 8.

Le service en place n’a pas été modifié. La garde réelle, la relève de l’hôte, la mise en service, la synchronisation des processus et les essais publics bilingues restent à démontrer. Ne jamais relancer la demande de 25 TEST ni modifier les échéances existantes sur la foi de cet essai.

## Delivery between certified blocks

[delivery.py](delivery.py) adapts the measured publication frames to a **separate inactive TEST receiver**. Keep ordinary block admission closed and serialize the handoff under the existing exclusive lock. The approved public feed digest must come from an independent, current native reconstruction under its own verified guard. The receiver has no access to credentials or private journal files. Authorization cannot come from the incoming message or the browser.

* After a committed renewal, refresh the authenticated projection. The receiver checks the approved feed, exactly three changed objects, the unchanged parent and the advancing witness interval. The sender commits only after checking the acknowledgement and rereading the projection. Reopen the projection and compare both complete views on a lost acknowledgement. A discrepancy, missing object, stale approval, ambiguity or expired protection holds delivery. Do not submit again.
* Install the matching snapshot while the lock still excludes admission. Recheck the next height through the ordinary append-only path. Previous content identifiers remain available. Each height has its own externally pinned base. The application and any durable service restart must recover all previous archives independently.
* The native payment verifier requires the exact checkpoint in its original H5 pin. The test checks that a renewed H5 proof alone is rejected against that pin. Using the retained original proof pair in a private in-memory copy, it replays both complete histories and compares every row except the changed H5 proof digest. Keep the original pin, archive, journals and all proofs intact. Only use this comparison after validating the complete signed renewal lineage.

Run `python3 -ISBu check_delivery.py "$work/build"` with the workflow inputs. This rebuilds the 37-file renderer from #395, uses the real HTTP application handlers and native reader, and runs the saved-state JavaScript in fresh Node processes. The fixture substitutes disposable accounts, seat reports, the approval transport and in-memory frame delivery. It exercises two renewals each at H5, H6 and H7, including a missing acknowledgement and a corrupt frame at each height. It establishes neither live browser acceptance nor a remote authenticated control channel. See [protection review](../light_protection/README.md). The running service and signed archive are unchanged.

## Livraison entre deux blocs certifiés

L’essai isolé vérifie trois nouveaux objets par renouvellement et conserve les anciens reçus. Le destinataire exige une empreinte indépendante de la trame reçue. En cas de réponse perdue, comparer les deux vues intégrales après réouverture sous verrou. Ne jamais répéter une opération. Vérifier le paiement à partir de la preuve originale du bloc 5 et de l’historique renouvelé. La comparaison se fait en mémoire. Les essais ne confèrent aucun droit de mise en service.
