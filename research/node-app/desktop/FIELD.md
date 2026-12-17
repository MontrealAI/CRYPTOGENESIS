# Independent disappearance trial · Essai de continuité indépendant

**PREPARATION ONLY.** The current unsigned desktop review supports private storage checks. It cannot enroll a participant, publish a public endpoint or approve a release. [Assignment record](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7813839552) · [Separate gateway work](https://github.com/MontrealAI/CRYPTOGENESIS/pull/217).

**Préparation uniquement.** La trousse non signée permet une vérification locale. Aucune autorisation de diffusion publique. Ne jamais arrêter le serveur de validation, le site GitHub Pages ou le réseau existant. Seul l’éditeur temporaire désigné peut faire l’objet de cet essai après autorisation.

## Private rehearsal

1. A coordinator obtains the application root and package digest over an independently authenticated channel. Two consenting custodians use separate machines, operators, networks and isolated accounts. Record physical independence separately. Each follows START-HERE.md and quits NODE after retaining 52 files. Do not expose the local service or forward its port.
2. The witness generates one fresh public challenge using `python3 -c "import secrets; print(secrets.token_hex(16))"`. Each custodian runs `node cold.mjs CHALLENGE > result.json` from their own extracted kit with NODE stopped. Substitute the same challenge. The check reads the retained store without loading the source CAR. Report only the small result file to the authorized witness.
3. The witness runs `python3 -I -B compare.py app.car CHALLENGE A.json B.json` using a separately acquired reference. Record the witness decision and package revision. A matching digest demonstrates consistent bytes. A reporter could copy the result or compute it directly from a public CAR. Independent observation of physical custody, isolation and origin removal is essential. Never accept this report as an authorization.
4. If a local check fails, keep serving off. Preserve the failed result privately and use Check and repair with an intact approved copy. Repeat with a fresh challenge.

## Operating record for #184

Record only public or redacted references. All assignments remain open unless explicitly accepted in #184.

| Assignment | Evidence before interruption |
|---|---|
| Temporary publisher P and restoration owner | Exact disposable process, permitted window, recovery test, cutoff |
| Independent custodians A and B | Separate control, power and network, consent, matching witnessed cold reads |
| Participant and witness | Uncoached clean browser on another connection, independent app verifier and current release floor |
| Access owners | Approved participant-only HTTPS origins, TLS renewal and rotation, hard C$0 traffic and backup limits, tested stop |
| Network owner | Authenticated existing chain, fresh native head, live quorum independent of P, scoped TEST grant and payment approval |

## Controlled field sequence after authorization

1. Authenticate the exact signed wallet release and network identity outside P and outside the delivery route. Use a dedicated wallet origin. Verify the actual application on the participant device before execution. The local review fixture cannot satisfy this step. Until the read-only route is qualified, stop here.
2. Baseline the certified head and a public historical receipt. Verify both surviving NODEs. Stop only P under the approved window. Confirm it is unreachable. Block original routes on the clean client, clear storage and caches and disable service workers. Record allowed origins and request counts without paths containing personal data.
3. On a separate connection open a surviving entry. Verify native finality and the earlier receipt. Without live quorum or explicit payment permission, record historical-only and skip all writes. Otherwise obtain valueless TEST, submit once, match its ID against the finalized transaction, fee, nonce and balance. If uncertain, reconcile by ID before retrying.
4. Check a separately authorized successor with a new manifest, version and predecessor. Use explicit encrypted export and restore at a new trusted origin. Never copy browser storage or send backups to operators. Confirm account, nonce, pending state, old receipt and new receipt on the same history.
5. Restore P as authorized. Stop on trust mismatch, fallback to P, lost quorum, duplicate submission, unbounded cost, consent withdrawal or resource exhaustion. Preserve history. Publish redacted observations in #188 with separate outcomes for delivery, authenticity, finality, recovery and commissioning. Do not make this trial a dependency of the ongoing Community gateway work.

## Reproduction for reviewers

Use the [application build](../../genesis_test/join/native/multiuser/live/continuous/mesh/passage/retention/application/README.md) at this revision to produce the CAR and its manifest, and install the retention npm lock in a clean directory. From research/node-app/desktop run the following with absolute paths.

~~~sh
python -I -B package.py "$D/one" "$D/desktop"
python -I -B check.py "$D/desktop" "$CHROMIUM"
~~~

The package contains the Helia dependencies. Node.js 24.24.0 remains a host prerequisite. Test approvals were generated with disposable keys for one fixed manifest. No signing key is included. Static reader and CAR bytes remain unchanged. The extended outage.py uses two HTTPS localhost origins on distinct ports. It restores a wallet from the retired origin before the payment and checks a one-comment update at the survivor afterward. See cross-origin.json for the single-host results. Real independent domains, Safari and independent administration remain open.
