# LIGHT witness renewals at a fixed certified height

**Offline TEST review only.** The journal can retain successive public proofs of
the same transaction at H5 or a later certified height. It has no signer,
service, deployment or migration function. Keep the operational stores, H5
archive, consumed restore, pending 25 TEST request and existing STOP untouched.

## Inputs and trust

Use the independently measured Community TEST native reader `port`. Hold the
existing owner lock throughout the operation. Use a separate, private, absolute
Linux directory on storage that supports exclusive directory locks and durable
file and directory sync. An independent controller must authenticate the full
inputs, UTC observations, report origin, identity commitments and pins before
calling the verifier. The `guard()` callback checks that lock, authority, STOP
and protected time on each call, then returns integer UTC seconds or raises.

- `payload` contains the canonical JSON string `profile` and lists of canonical
  strings `seals`, `checkpoints` and `receipts`. Use the original confirmed
  public base on every reopen. Changing height requires a separately reviewed
  base and preservation of all earlier proofs.
- `identities` maps seat-a through seat-d to their four distinct public
  enrollment digests. `stop` is the unchanged absolute deadline.
- `base` has `observed_at` and `report` from a confirmed publication.
  Each `observation` adds a signed `checkpoint` and one public `receipt` object
  containing the native packet and validator certificate. The report is the
  exact four-row [persistence receipt](../browser_visitor_service/community_persistence.py).
  It binds the full profile, runtime, seats, height, tip, state, checkpoint,
  run and lease deadline. Authenticate reports outside this module. A hash
  alone cannot establish disk persistence or the origin of a measurement.
- Keep the authenticated scope and current and proposed event commitments
  outside the review directory. `scope_pin(payload, identities, stop, base)`
  and `event_pin(scope, previous, observation)` calculate those commitments.
  Local reconstruction cannot establish which copy is current.

## Append and reopen

The first `previous` is `scope`. Call
`append_locked(directory, payload, identities, stop, base, scope, previous, observation, expected, guard)`
with the proposed event pin as `expected`. Require fresh overlapping leases,
a distinct run for every renewal including the first after the base, later
issuance and expiry, and a matching rebuilt native settlement. Claims and
service schedules are never edited. Keep an interrupted operation on hold.
An exact retry of this **local evidence write only** can complete its matching
prefix while coverage remains valid or acknowledge identical complete bytes.
A different successor, gap, extra file, failed guard or invalid proof stops
review. Never substitute a new request or remove a journal entry.

`recover_locked(directory, payload, identities, stop, base, scope, expected, guard)`
requires the independently retained current pin. An optional keyword
`observe` receives a private copy of each intermediate payload and summary.
Discard all provisional observations if verification fails. Both functions
return the updated payload and a summary after successful review. The summary
distinguishes the current lease from the absolute STOP. No expired lease may
supply a current result. A missed interval requires separate incident review.
This checks evidence consistency. Exclusive custody, independent host recovery,
real availability and cost still require separate physical evidence.

## Reproduce on disposable inputs

Use the verified runtime from the [LIGHT workflow](../../../.github/workflows/light-grant-match.yml)
with Python 3.12, OpenSSL 3.5 and libsodium. Set `FIXTURE_RUNTIME` to the verified
`site/community/runtime` directory and `CRYPTOGENESIS_BUNDLED_LIBCRYPTO` to the
verified provider path. From this directory run `python3 -ISB check_continuity.py`.
The fixture uses its own keys and substitutes only its five public chain
commitments. It exercises H5 through H8, process loss, partial writes, exact
recovery, altered records and expired leases. It provides no live evidence.

## Français

Essai TEST hors ligne uniquement. Sous le verrou existant, vérifier la preuve
native, les quatre comptes rendus de persistance, les approbations des témoins
et le chevauchement des périodes autorisées. Conserver séparément les empreintes
authentifiées et le journal privé. Une interruption permet uniquement de finir
l’écriture locale des mêmes octets vérifiés. Toute divergence ou expiration
impose une suspension. Aucun transfert de garde, déploiement, renouvellement
d’autorisation ou nouvel envoi des 25 TEST.
