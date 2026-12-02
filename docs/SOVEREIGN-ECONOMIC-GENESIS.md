# SOVEREIGN Ω · Economic Genesis

[Français](#français)

The opt-in Linux v3 profile adds a separated Compute worker and atomic milestone funding to the existing valueless execution lanes. The foundation, v1 and v2 remain independent. Financial genesis continues to reject native Compute. The existing dual post-quantum authorization and separate foundation activation authority stay in force.

## Commission and deliver

Keep the validated participant roster, scope, signed evidence and explicit review policy for each Job. A sponsor can fund one sequence of two to sixteen milestones in a single signed transaction. The Job page size sets the maximum sequence length. Each stage freezes its ID, worker, reviewer, arbiter, scope digest, native amount and deadline. Every stage reserves its full escrow. Earlier stages must settle before the next stage can submit evidence. A worker can cancel an open phase. A refunded prerequisite lets the sponsor or worker refund the next stage early. Each deadline remains an independent recovery route if the earlier participants disappear.

Use `sovereign-economy enroll-milestones` to prepare the whole plan from a scoped signed FRONTIER artifact and separately retained docket pins for each Job. The local workbench stores the plan atomically. Once the commission certifies, `next` prepares an unsigned proposal based on the selected role, verified head and exact phase. The reviewer must make an explicit decision. The sponsor separately accepts the exact verdict. A certified settlement authenticates those actions and their amount. Reviewer administration and technical correctness remain distinct obligations.

Start the wallet with a private local inbox under your approved configuration.

```sh
sovereign-wallet --proposal-inbox /absolute/private/handoffs --launch
```

A paired local companion can stream the exact protected MCP handoff document to the inbox with `sovereign-handoff --inbox /absolute/private/handoffs -`. The same command accepts a local file. Carry the protected document as text to preserve 64-bit amounts. Never pass wallet secrets or browser session tokens to the companion. In the wallet open **Send → Compute applications → Companion proposals**. Check for proposals, choose the intended account and review the collection of milestones, exact escrow, fee, total debit, identities, and verified head. The wallet constructs and simulates the transaction locally. Manual signing and submission use the existing vault and separate confirmation. A stale proposal has to be regenerated at a new head.

The existing member resource checks its signed token and server-side eligibility before returning a scoped Job document. Operator commissioning requires the approved deployed issuer and resource, the intended authenticated member, a preconfigured member-to-Job binding and a paired HARNESS client permitted to write only to the inbox. The live member journey requires those external credentials and hosts. Local public capture and local fixtures remain separate evidence.

## Execute and verify

The isolated process receives the signed call's named contracts, pinned dependencies, caller and a bounded account eligibility vector. The worker receives no private keys, wallet files or operator role material. The pinned Wasmtime engine and Python dependencies load before the Linux syscall filter is applied across the process threads. Child address space, CPU time and output are bounded separately from consensus fuel. Transfers reported by the worker are re-checked by the host against vault balances and recipient policies. An engine or host failure makes the operator unavailable. A guest revert follows the signed fee rule. Independent isolation and resource-exhaustion review is still required for financial admission.

The profile requires Linux and libseccomp for Wasm. On Arm64 the filter permits only Wasmtime's two process-local instruction synchronization commands with zero flags. Legacy profiles retain their existing runtime behavior. A v3 wallet that needs to replay isolated execution requires that worker. Windows, macOS and executors that refuse the isolation policy fail closed.

The proof SDK makes one commitment manifest and one witness per page. It verifies the exact requested record list against a root you obtained separately. Build from independently pinned native seals. Supply the exact same selection to the verifier. Proofs authenticate public state and preserve integer amounts.

```sh
python -m pip install -e '.[compute]'
sovereign-proof create /path/to/seals-directory pins.json selection.json proof.json
sovereign-proof verify proof.json selection.json --state-root VERIFIED_DUAL_COMMITMENT
```

The seals directory contains `genesis.json` and `seals/`. The pin file names `chain_id`, `height`, `tip` and `root`. Use strings for dual commitments and an integer for height. Each selection is a two-element JSON list containing the section and record ID.

The workbench can retain a canonical artifact when the exact sponsor-signed terms, certified settlement and evidence commitment agree. It verifies local availability at discovery and reuse. Dependencies identify prior Jobs in the typed frozen terms. An authorized graph lane can invalidate their availability for reuse without moving money. The declaration `authorized-local-replay-v1` covers the scoped local verification artefact. External licences and cross-host retention still require explicit authority and operational evidence.

## Qualify an environment

```sh
python -m pip install -r sovereign_compute/requirements.txt
python -m unittest tests.test_economic_genesis -v
python -m sovereign_compute.native_campaign run isolated-results --isolated
python -m sovereign_compute.native_campaign replay isolated-results --pins separately-retained-report.json
```

Use libseccomp, OpenSSL and libsodium from the qualified environment. Replay the exact same signed inputs on each target architecture. Preserve source and certificate pins outside the downloaded dossier.

The public campaign uses the actual pinned FRONTIER catalogue and two retained certified dossiers. The first audit checks historical native Job settlement. The successor checks a separate installed-wallet collection and transaction receipts. A matched conventional verifier uses independent fully certified replay and existing self-contained proofs.

```sh
python -m sovereign_compute.economic_campaign run output --frontier /path/to/pinned-frontier \
  --jobs /path/to/retained-hosted-batch --wallet /path/to/retained-installed-wallet-public
python -m sovereign_compute.economic_campaign replay output --pins separately-retained-report.json
```

The campaign settles valueless milestones under local administration. Contribution 0001 continues to require its actual external authenticated verdict.

## Français

Le profil de recherche v3 fixe une séquence de jalons dans une seule proposition signée. Le portefeuille affiche les fonds réservés, les frais et le débit total. Chaque jalon doit respecter ses critères, ses rôles et son échéance. Le jalon suivant peut soumettre ses preuves une fois le précédent réglé. Un jalon annulé ou remboursé donne accès à un remboursement du jalon suivant.

Le compagnon jumelé peut déposer la proposition non signée dans la boîte locale. Ouvrez **Envoyer → Applications Compute → Propositions du compagnon** et relisez l’opération à la hauteur vérifiée. La signature et l’envoi exigent une décision explicite dans le portefeuille.

Le moteur isolé exige Linux et libseccomp. Le portefeuille protège les clés et refuse de remplacer silencieusement le moteur isolé. Le vérificateur de preuves exige un engagement d’état obtenu par un canal indépendant. Le parcours membre réel, la garde matérielle, la qualification indépendante et l’autorisation financière demeurent des opérations distinctes.
