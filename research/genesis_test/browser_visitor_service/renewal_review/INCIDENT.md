# Community TEST 00001 · H5 grant review

[Controller evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8079481015)
and the [owner check](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8080693287)
showed zero reservations, grant nonces and journal entries, and no H6 admission
claim. Browser dispatch remains unknown. Preserve the original 25 TEST request,
local wallet marker, all claims and the existing sponsor nonce. Never clear or
resubmit the request on this evidence.

## Read-only reproduction

From this directory run `python3 -B -m unittest -v`. The tests use temporary
Journal and GrantGate databases and synthetic acknowledgements. They mock the
owner's archive and signatures. They cannot establish the current field state.

Use the following calls **only within the existing authenticated read-only
observers**, under their exclusive locks. The caller must authenticate the
original host, complete directory, retained inputs and software independently.
These routines cannot detect a substituted or rolled-back copy by themselves.
No data transfer or key access is required. Use the measured v3.3.3 interpreter
and baseline described in [H5 recovery](../../browser_visitor_field/H5-RECOVERY.md),
plus the reviewed service, field and renewal_review import directories.

1. On the owner, call `incident_review.owner_locked(root, descriptor, archive)`.
   Supply absolute Path objects for the original public-00001 directory and the
   private H5 proof archive, plus the original decoded deployment descriptor.
   The checker replays the five native blocks, verifies the six retained reports
   and both claims for each period, and authenticates the checkpoints in order
   at issuance. It checks the chain and tranche bindings and empty grant stores.
   The native replay message alone does not indicate completion. Require the
   function to return. Any WAL or sidecar requires separate fenced snapshot
   reconciliation. Never remove a journal, checkpoint or STOP marker.
2. On the controller, call
   `incident_review.gateway_locked(directory, checkpoint, acks, completed, publication, now)`
   with the absolute original PublicRound Path, the final H5 checkpoint, two
   authenticated four-seat record maps, publication record and actual UTC
   epoch seconds. The consumed restore must still exist. Any H6 or later
   admission, stage or settlement evidence interrupts the check.
3. Both results must identify the same pinned H5 checkpoint. An exception,
   missing input or disagreement leaves the request unresolved. Keep private
   records local. Compare the returned summaries over the existing authenticated
   channel. Their scope is historical. Four historical acknowledgements cannot
   establish current validator disk contents or independent custody. Use the
   separate [retained-store checks](../H5-DATABASE-RECOVERY.md) for that.

The historical calls do not select leases, enable signing, change STOP or
authorize recovery. The original schedule and successor checks remain separate.
An expired checkpoint cannot authorize live access.

## Vérification de la demande de 25 TEST

Conserver la demande, le marqueur du portefeuille et les journaux. Les derniers
contrôles ne révèlent aucune réservation ni admission au bloc 6. L’envoi par le
navigateur reste indéterminé. Ne jamais renvoyer la demande sur cette base.

Exécuter les contrôles du propriétaire et du contrôleur sous leurs verrous
existants, en lecture seule. Comparer les empreintes du point de contrôle du
bloc 5. Toute divergence ou pièce manquante impose de préserver les données
pour examen. Les résultats historiques ne permettent ni de signer, ni de
réactiver le service, ni de prolonger la période autorisée.
