# LIGHT TEST · Renewal and receipt continuity

**Offline, disposable qualification. No authority to run a gateway, migrate keys, sign for an existing account or retry a grant.**

The tests extend [the #375 reproduction](LIGHT-CHECKS.md). They use the same
37-file inactive candidate and public compatibility kit. None of these extra
files belongs in the production overlay. Keep the original signer, STOP,
immutable block claims and the append-only publisher unchanged.

## What the checks establish

1. At the current test tip only, authenticate both witness statements. Preserve
   the signed block, witness policy, chain, state, transaction, validator
   certificate and every earlier object. Require strictly later issuance,
   uninterrupted validity and an expiry beyond both the old expiry and STOP.
   The transaction ID stays fixed. Its settlement digest changes because the
   receipt embeds the new witness checkpoint.
2. Keep the original durable block claim tied to the **first** statement.
   Verify later witness statements against that claim through retained signed
   bundles and distinct window and renewal claims. No journal entry is
   overwritten. A reference to an earlier settlement digest cannot replace the
   current proof.
3. Reconcile the original wallet policy and exact original request digest with
   the complete reservation, grant nonce, journal and claim projections. Check
   the signed wire identity, transaction ID, fee and nonce against native
   replay, including unrelated transfers. A reported zero count, a matching
   balance or amount alone never resolves a request. Every result has
   `retry=False` and `live=False`.
4. Reconstruct the published objects after the original producer exits.
   Separate Node.js processes exercise the transformed reader’s storage rules
   on natively verified rows. The final process must reject rollback to the
   older proof for the same height. This test uses a file for saved state.
   Full browser restart has its own acceptance test.

The checks use disposable identities and synthetic seat acceptance records
on a single host. The receiver stores each verified renewal before replacing the fixture snapshot. It never enables same-height publication in the running service.
The journal projection is generated only from temporary databases owned by
the test. Source digests need independent authentication. The caller would
also need a complete, quiescent projection, trusted head and floor, prior
claim inventory, signed renewal lineage, and independent binding to the
original wallet and request. The verifier has no live input or retry path.
An absent match is always a hold.

## Reproduction

Run the build steps in [LIGHT-CHECKS.md](LIGHT-CHECKS.md) first. Keep
`SITE` pointing only to that pinned public compatibility kit. Use no
operator directory. Node.js 24 is required for the saved-state check.

```sh
python3 -ISB renewal_review/check_tip_renewal.py "$work/build" "$SITE"
python3 -ISB renewal_review/check_grant_review.py "$work/build" "$SITE"
python3 -ISB renewal_review/check_renewed_cold.py "$work/build" "$SITE"
CHROMIUM="$BROWSER_PATH" python3 -IB renewal_review/browser_restart_lab.py "$work/build" "$SITE"
```

The last command must close the first Chromium process after verifying H7,
renew while the browser is closed and start a second browser on the same
temporary profile. Read back the saved floor before discovery. Require both
the original grant ID and the payment ID, a verified new proof for the same
payment, the 9 TEST balance and exactly two relay exchanges. A crash, timeout
or interrupted test earns no full browser restart credit.

## Français · Renouvellement et continuité des reçus

**Essais hors ligne avec des identités jetables. Aucune autorisation de
déployer, de migrer des clés ou de refaire une demande.**

Les commandes ci-dessus utilisent le même dossier public et le même
ensemble inactif de 37 fichiers que [la procédure bilingue](LIGHT-CHECKS.md).
Ne fournissez jamais le répertoire du signataire.

- Seule l’attestation du dernier bloc peut être renouvelée. La preuve doit
  conserver la chaîne, l’état, les signatures du bloc, la transaction et
  tous les blocs antérieurs. Sa validité doit être continue et dépasser à
  la fois l’échéance précédente et l’heure d’arrêt.
- L’identifiant de transaction demeure le même. L’empreinte du règlement
  change parce que le reçu contient la nouvelle attestation. L’engagement
  initial du bloc reste lié à sa première attestation. Chaque renouvellement
  exige ses propres preuves et son propre créneau.
- Le contrôle rapproche la politique du portefeuille, la demande d’origine,
  la réservation, les journaux du parrain et les preuves du registre. Un
  solde de 25 TEST ou une table vide ne suffit pas. Aucune réponse ne permet
  un deuxième envoi.
- La relecture à froid utilise un nouveau processus. Six lectures JavaScript
  avec stockage sur fichier vérifient la continuité et le refus d’un retour
  à une ancienne preuve. Le redémarrage complet de Chromium reste un essai
  distinct. Il faut fermer le navigateur, renouveler le bloc 7 et retrouver
  le même portefeuille, les deux opérations et le solde de 9 TEST.

Ces essais utilisent un seul hôte. Les dossiers d’acceptation des quatre
validateurs et la livraison locale de l’attestation sont simulés.
Ils ne démontrent ni la garde autonome ni le règlement de la demande réelle.

## Chromium · EN → FR → EN and FR → EN → FR

Each direction starts with fresh disposable identities and a new profile.
The visitor opens in the first language and transacts in the second.
Before the one allowed test request, the grant marker must be absent and
the button must wait for local re-entry. After renewal at H6 and after
reopening and checking H7, the correct code must leave the grant button
disabled while payment review remains available. The test reads the
chain-specific marker before rediscovery, preserves the profile and never
attempts a second grant. The two runs share no accounts, journals or funds.

Les deux parcours utilisent des profils et des identités de test distincts.
Le visiteur effectue le versement et le paiement dans la seconde langue.
Après la réouverture, le test vérifie les deux reçus dans la première langue.
Même après la saisie du bon code, un deuxième versement demeure bloqué
et le bouton d’examen du paiement reste disponible. Aucune deuxième
demande n’est envoyée. Le service de test est limité à la boucle locale.

## Recovery after interruption / Reprise après interruption

The same commands now exercise a separate receiver process at H6 and H7.
It rebuilds the previous content links from public objects, verifies the
signed extension and receipt through native replay, and only then installs
one record per predecessor with a no-replace hard link and directory sync.
The sender keeps the floor, previous link, checkpoint digest, header digest
and STOP outside the record. A fresh interpreter must verify the record
using those commitments before it can supply the three objects to the view.

At H6 the sender expects the header acknowledgement. At H7 the receiver
exits after commit but before acknowledgement. Recovery gets only public
pins and the saved record. No new signature, payment or submission is
permitted during recovery. Fault tests use private disposable directories
and deliberately leave an uncommitted staging file in a separate copy.
A partial record, stale pins, duplicate install and expired STOP must fail.
This tests receiver process loss on one Linux runner. The sender stays up.
It does not qualify host replacement, live storage, operator authority,
independent custody or changes to the production append-only protocol.

Un processus distinct vérifie les preuves puis conserve le résultat sur
disque. Au bloc 7, il s’arrête après l’écriture durable et avant l’accusé
de réception. Un nouveau processus doit retrouver le reçu à partir des
engagements conservés séparément. Aucun versement ni paiement ne doit être
réémis. Le test couvre la perte du processus récepteur sur un seul hôte.
La migration de la garde et le remplacement de l’hôte restent à qualifier.

## Ambiguous grant reply / Réponse incertaine

The browser command also covers two extra disposable accounts. The
loopback server returns HTTP 503 in both cases. In the first it stops
before the relay. In the second it withholds the success response after
one finalized registration. Neither case is retried. Reopen the original
profile in the other language and check the grant marker before discovery.
The first remains at H5 with no matching account and no proof. The second
must match the original request digest reconstructed from the certified
body and proof, the wallet account, sponsor nonce, transaction ID, receipt
digest and balance after a fresh native read. A browser hold alone gives no
answer about dispatch. No real request, operator journal or account is read.

Deux comptes jetables reçoivent la même erreur HTTP 503. Pour le premier,
le relais ne reçoit rien. Pour le second, le versement est déjà inscrit au
bloc 6. Après le redémarrage, le premier compte reste en attente et le second
retrouve son reçu vérifié. Une seule demande est autorisée par essai. Le
blocage local ne suffit pas à prouver qu’un versement a eu lieu.
