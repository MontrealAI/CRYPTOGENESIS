# Four NODEs • Private networking TEST only / Essai réseau privé uniquement

**HOLD. No activation from this archive.** Owner authorization for a precise
private placement and an independently supervised UTC interval are separate.
No public entry, browser, validator, chain, historical receipt or payment.
A disposable CID manifest has no monetary or finality significance.

**Attendre une autorisation distincte.** Cette archive ne donne aucun droit de
lancer EC2 ou d’ouvrir des ports. Essai privé à données jetables uniquement.
Aucune clé de portefeuille ni de validation. Avant toute exécution, vérifier
l’attestation, le plan approuvé, les limites et l’arrêt indépendant. Confirmer
l’arrêt de la source et du premier relais avant de libérer le client.

## Authenticity and isolation

For Linux x86-64 only. Independently pin the private TEST release record, the
archive digest and the source commit of the verified Actions workflow. Verify
the archive before extracting into a fresh directory.

~~~sh
gh attestation verify Four-NODE-TEST.tar.gz --repo MontrealAI/CRYPTOGENESIS --signer-workflow MontrealAI/CRYPTOGENESIS/.github/workflows/four-node-private.yml --source-digest "$PUBLISHER_COMMIT" --deny-self-hosted-runners
tar -xzf Four-NODE-TEST.tar.gz
cd Four-NODE-TEST
sha256sum --quiet -c FILES.sha256
~~~

Use a dedicated non-root user for each role and immutable installed files.
State is a separate canonical absolute 0700 directory, one per identity.
Clear all unnecessary environment variables, especially NODE_OPTIONS and
NODE_PATH. Do not distribute transport.pb, fixture contents, plans or stores.
Only the operators share public transport IDs, the fixture root CID and private
placement references through the approved channel. Never use a production key.

## Approved host procedure

Under a separately approved private host plan, enroll once per state directory
with `./node host.mjs enroll "$STATE"`. Only the original source invokes
`./node host.mjs fixture "$STATE"` once. It emits the root of nine disposable
objects. The role plan must bind this CID and all transport IDs. Use one
random 32-byte room identifier as lower-case hex. No other role starts
with content. Hash the approved compact UTF-8 JSON plan bytes, no trailing
newline. Supply that independently authenticated SHA-256 in PLAN_SHA256.
The digest comparison does not authenticate its own issuer.

Each plan.json contains v "four-test-1", room, start and end as UTC milliseconds
(maximum 600000 apart), root, role, me and peers. Endpoints have distinct id,
ip and numeric port 4401. The role graph is fixed.

| Role | Host | Allowed peer entries |
|---|---|---|
| a | 00001 | source, b, mirror, client |
| source | 00002 | a, mirror |
| b | 00003 primary | a, mirror, client |
| mirror | 00003 secondary | a, source, b, client |
| client | 00004 | a, replacement |

Replacement contains only target (mirror ID), relay (b ID) and circuitDigest,
the SHA-256 of the mirror reservation multiaddress. It does not include b's
address. A fresh signed mirror announcement via a supplies that route. The
client verifies the circuit hash and identities and closes its original
discovery session. Do not preconfigure a replacement endpoint. Require
observed source addresses and distinct identity, state, process and OS user
for the two roles on 00003. Use authorized private routing only.

1. Independent supervisor first. Enforce host-wide 256 MiB combined ingress and
   egress including overhead, 256 MiB writes, one CPU, 512 MiB and earlier of
   the approved host deadline or 10 minutes of service. Enforce across both
   00003 roles together. Application precharges do not meter total wire traffic.
   Stop on any lost control, out-of-scope traffic or uncertain C$0 coverage.
2. Initialize once per state with `./node host.mjs initialize "$STATE" "$PLAN_SHA256"`.
   On approved start use `./node host.mjs start "$STATE" "$PLAN_SHA256"`.
   Start a then b, then source. Wait for serving. Start mirror, require empty,
   fresh-signed-route, verified via a, serving. Start client. Require empty
   then learned-survivor. The client has no source content or peer cache.
3. The supervisor creates STOP in the source and a state directories. Confirm
   both processes and ingress withdrawn and their hosts offline independently.
   Only then write the client's plan SHA-256 to its WITHDRAWN file as one atomic
   action. The marker is an external witness handoff, never proof of EC2 state.
   Require a new signed reservation through b, verified via b, exactly ten
   CID checks at each recipient and a circuit charge at each relay.
4. Create STOP for each running role. Confirm clean exit, withdrawal, external
   meter records and private teardown. Restart never creates replacement
   identities or resets budgets. An interrupted transfer needs reconciliation.
   A stopped plan cannot be resumed. Keep host accounting and stop markers
   beyond process lifetime. Preserve the original host and remove only approved
   temporary resources according to the separately approved teardown policy.

The hosted test runs isolated processes inside one network namespace. The
witnessed AWS experiment, independent non-AWS replacement, trusted HTTPS,
gateway handoff and wallet finality require their own results. This archive
contains only the four-host transport trial. One AWS account is one custodian.
