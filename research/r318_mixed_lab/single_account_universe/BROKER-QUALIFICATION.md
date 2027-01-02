# R3.18 participant entry candidate — local research only

Exact runtime: sovereign-omega-isolated-test 8.8.8rc9+r318.bridge1, wheel SHA-256 61a0af8f68c5e9ee861f3692e7a3f7e9ae5a4d481c70ce48edd228515c10f86b; Wasmtime 51.0.0 wheel SHA-256 cb4a48bae3de3c0ca99a67e05debbe4bfe48bea7f25ac71ee42fb3fd681ef93c. Original R3.18 review package SHA-256 45ea0d04b54b3d5b508b0ac07260f0b73d0cc93fd9afdf2530a89aad5738810d. Exact four text source commitments validated by the native research manifest. Private bridge, original private fixture and ephemeral role/client keys are not a part of public distribution.

## Evidence and scope

- public_read_poc.py + test_public_read_poc.py: genuine keyless archived H1–H16 replay, independently pinned custom origin and roster, native certificate and witness verification, native receipt comparison and conservation, historical original H4 888-atom transfer.
- native_intake_poc.py + test_native_intake_poc.py: durable native TransactionPool using the historical fixture, exact signed sponsor/participant scope, queue, restart and duplicate receipt recovery. This is not a newly executed payment.
- public_broker_poc.py + test_public_broker_poc.py: new disposable local TEST universe, fresh native human and AI key policies, new signed enrollment and transfer. Single authoritative in-process broker, exact native witness checkpoint after each certified block, deliberate lost response after certificate and replay/recovery. The test runtime is common administration, not independent custody, public Internet or next-day field acceptance.
- The broker's native consent budget counts certified sponsor-account principal plus actual protocol registration fee. One grant per policy, not one grant per identity, device or person. No external identity gate or Sybil-resistance claim. Remaining balance alone cannot authorize a larger sponsor budget.
- Native canonical wire constraints and existing relay MAX_ACTIVE backpressure only, no artificial account-count limit. A 429 is temporary retry, not exclusion. Funding depletion is explicit 409, not failed registration or implied permission to mint.

## Agent/API path (pure dispatcher; no HTTP listener)

1. GET /v1/contract/en or /v1/contract/fr — public-safe human/agent instructions, exact origin, TEST-only status. Server-side native verification, **not browser verification**.
2. Generate/recover a dual-PQ local wallet. Export ONLY the public policy, never seed or secret key.
3. POST /v1/enrollment/prepare {"origin": "<independently pinned origin>", "policy": <native public policy>}. Receives canonical native sponsor_account body. Participant identifier derives from public policy.
4. Client signs canonical native possession message (CRYPTOGENESIS/possession/v1 plus NUL and canonical body) with both registered keys. POST /v1/enrollment/prove {"body": <exact body>, "proof": <dual-PQ proof>}. Internal verified sponsor callback only signs the approved exact grant. Duplicate/recovery returns original certified response.
5. Client constructs and signs participant-scoped native transfer or compute envelope according to current same-chain head and native rules. POST /v1/submit <canonical signed envelope>. All private keys stay client-side.
6. GET /v1/receipt/{transaction_id}. Verify exact native block, receipt, state and witnessed checkpoint. Never automatically resubmit after uncertain finality; reconcile original ID first.

Les étapes sont bilingues : ouvrir, découvrir, créer ou récupérer localement un portefeuille, recevoir des TEST, envoyer, vérifier le reçu. Les TEST sont dépourvus de valeur et de conversion. Le prototype vérifie côté serveur, pas dans le navigateur; aucune ouverture publique.

## Before any live scope (actual dependencies, not artificial requirements)

- Install only a qualified exact live TEST profile and independently pin the intended custom origin, signer roster, endpoint identity and head; no repurposing archived TEST-Y or private AWS H16.
- The private sponsor callback must be independently scope-enforced and authorized by the actual TEST ledger funding owner. A single authoritative writer must own its key and durable pending envelope/nonce state. RLock is only a process-local demonstration; do not run multiple signer/broker copies. Preserve the actual native queue across crashes and reconcile witnessed certification before offering conflicting signatures. Healthy live witness publication and fresh head must be authenticated, no arbitrary role APIs reachable.
- Use a separate least-privilege HTTPS gateway, no public validator/witness/signing service, no sensitive data or private ledger material beyond authorized public-safe proof. Confirm actual no incremental obligation and stop protections before exposure.
- Adapt the existing browser signing/wallet UI and independently verify custom origin, roster, native signatures and state proof in the client, not a historical TEST-Y generic verifier. Browser user must not have to paste private keys. This candidate does not implement browser PQ verification or actual public HTTPS.
- Demonstrate external human and AI clients independently from the broker/administration, same intended live chain, ordinary enrollment/settlement/receipt, next-day return to exact wallet and chain without founder intervention, failures and budget depletion honestly.

No live service, real SOV, actual economic value, financial activation, external contact, AWS mutation or protected historical chain change occurred.

## AWS fresh-chain adaptation (source-only, not executed)

Use the existing approved seven private TEST hosts with distinct directories, fresh role-specific key policies, distinct service ports and fresh origin/roster for the participant experiment. Keep the current H16 chain/processes and both STOP protections untouched. Do not duplicate role keys or widen public ingress. The existing approved R3.18 native role transport constructs and verifies this new trial. After lawful isolated owner funding, initialize FieldBroker(trial, origin_pin=..., roster_pin=..., edition=..., approved_amount=..., approved_budget_atoms=...). Supply actual pinned origin/roster from this experiment and actual authorized budget, not assumed or copied H16 values. The adapter requires two authenticated private witness endpoints agreeing with the current signed chain, replay of native proof, exact coordinator state, a single host-local exclusive writer lock, and a durable native TransactionPool. It fails closed if an envelope remains queued without witnessed certification; recover via the existing native proposal/vote reconciliation before signing another operation. No live field test or public listener is invoked by the adapter. Cross-host cloning remains unqualified and prohibited.
