# SOVEREIGN Ω v1.0.0 founding qualification

[**SOVEREIGN Ω v1.0.0 — GENESIS ∞**](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-v1.0.0) is the immutable release for native SOV. Its publication authenticates the software. Constitutional adoption, financial activation and production commissioning each require separate evidence. Follow the [protected session](#genesis-control-ω-protected-session) for native SOV or consult the [public network record](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/status.html#genesis). The historical rehearsal below uses the [RC.13 TEST release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.13).

## Independent SLH-DSA public-vector comparison

The [recorded comparison](evidence/founding-qualification/SLH-PROVIDER-PUBLIC-VECTORS.json) derives ten public SLH-DSA-SHA2-128f NIST vector key pairs using the pinned `slhdsa-c` internal operation. It imports each raw private key using OpenSSL `EVP_PKEY_fromdata`, checks the exported public key, signs a test message, and verifies it using a separate public-only key. All ten wrong-message checks and both invalid-length checks refused. The comparison does not call the OpenSSL testing seed parameter. The upstream implementation is currently designated work in progress and this comparison accepts only published vectors.

From a Git checkout, select the exact upstream revision `4d41884ab277ad7511fdc54123744a565b79b9a1` and a verified OpenSSL 3.5.x compiler and runtime:

```sh
test "$(git -C "$slh_source" rev-parse HEAD)" = 4d41884ab277ad7511fdc54123744a565b79b9a1
test -z "$(git -C "$slh_source" status --porcelain)"
cc -O2 -Wall -Wextra -Werror -std=c99 -shared -fPIC -I "$slh_source" \
  qualification/sovereign_key_recovery/slh_provider_public_vectors.c \
  "$slh_source/sha2_256.c" "$slh_source/sha2_512.c" "$slh_source/sha3_api.c" \
  "$slh_source/sha3_f1600.c" "$slh_source/slh_dsa.c" "$slh_source/slh_prehash.c" \
  "$slh_source/slh_sha2.c" "$slh_source/slh_shake.c" -lcrypto -o "$work/slh-qualification.so"
OPENSSL_CONF=/dev/null python -I -B qualification/sovereign_key_recovery/slh_provider_public_vectors.py \
  "$work/slh-qualification.so"
```

The production recovery path still needs an admitted maintained backend, independent review of entropy and secret handling, and installed graphical and physical-device qualification. [Upstream SLH source status](https://github.com/pq-code-package/slhdsa-c/tree/4d41884ab277ad7511fdc54123744a565b79b9a1) · [Supported OpenSSL key import](https://docs.openssl.org/3.5/man7/EVP_PKEY-SLH-DSA/#common-slh-dsa-parameters)

## Owner proposal rehearsal on installed RC.13

The rehearsal accepts a private versioned proposal. It checks exact allocation shares, base units, and the native genesis limit. It generates disposable dual-PQ policies for four validators, four governors and five funded owners. It seals a new, explicitly TEST-only genesis and signs a one-atom transfer. A separate verifier with signing disabled reproduces the certified result. Replacing TEST in that genesis invalidates its original possession record.

The proposal JSON has schema `sovereign.founding-monetary-proposal.v1`, status `owner-review`, symbol `SOV`, an integer `decimals`, an integer `genesis_supply_whole_units`, zero `post_genesis_issuance_atoms`, and integer `allocation_basis_points` for `frontier-reserve`, `network-security`, `ecosystem`, `treasury` and `founder`, totaling exactly 10,000. The ceremony always substitutes TEST before it creates disposable keys. Its outputs cannot be used as a real-value identity.

Authenticate the public RC.13 wheel as described in the [reproduction guide](VALUE-TRANSCENDENCE-RC13.md). Run:

```sh
"$vault_python" -I -B qualification/founding_monetary_rehearsal.py \
  --proposal "$trusted_proposal" --wheel "$rc13_wheel" --output "$work/founding-test"
```

The actual financial genesis additionally requires approved monetary implementation, actual custody enrollments and external evidence under [the financial activation policy](SOVEREIGN-MAINNET-IMPLEMENTATION.md). The existing valueless monetary constitution remains subject to its original admission rules. [Commissioning record](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13) · [Value qualification](https://github.com/MontrealAI/CRYPTOGENESIS/issues/82)

### Constitutional founding admission

The first live SOV startup requires `cryptogenesis.financial-authority.v5` and the [authenticated Founder continuity profile](FOUNDER-CONTINUITY.md). The financial policy retains `monetary_terms`, with schema `sovereign.sov-monetary-constitution.v1`, the dual-hash `document` commitment to `monetary-constitution.md`, and the reviewed `allocation_accounts` for Frontier reserve, network security, ecosystem, treasury and founder. The genesis retains the policy pin. The native gate checks 9 decimals, exactly 10¹⁸ opening atoms, and the 50%, 20%, 15%, 9.78% and 5.22% allocations. Fee collection and validator payout use separate accounts. Governed payee changes and validator replacements keep all five opening allocation accounts separate from validator compensation under the chartered profile. Native accounting enforces conservation after genesis. The continuation verifier retains compatibility with witnessed historical policies.

Retain `validator-security-budget.json` under `founding-package/`. Its exact byte commitment becomes the `economics` entry of the signed founding review. The `sovereign.sov-validator-security-budget.v1` object identifies the `chain_id`, the reviewed `operator-costs`, `fee-floor` and `reserve-custody` evidence commitments in `evidence`, ordered `transition` intervals, and one `steady_state` interval. Each interval includes an `interval` identifier, a reviewed `gross_fee_floor_atoms`, and `operators` keyed by all genesis validator IDs. Each operator record gives `routine_cost_atoms`, `recovery_cost_atoms` and an approved `reserve_cap_atoms`. Amounts use nonnegative decimal atom strings.

The verifier computes conservative fee credit using the genesis payout share and all seats, checks coverage per operator, adds transition caps against the opening security reserve, and checks steady-state coverage using fees alone. Actual costs, fee demand, reserve custody and payout adoption require independent evidence and the enrolled decisions. Publication has its own authority, and operator continuation uses witnessed certified history under the commissioned founding identity.

Use the [protected validator economics stress review](SOVEREIGN-VALIDATOR-ECONOMICS-REVIEW.md) to compare zero fee demand, zero native purchasing power, reviewed cost and delay scenarios, and correlated control against that exact pinned budget. The tool reports modeled native shortfalls and quorum availability. Keep actual external funding, affiliated operators and approval evidence in the protected review.

## Offline readback of a sealed founding package

An independent reviewer can check the SOV denomination, funding accounts, exact opening supply, four-validator topology and sealed role consents without importing any signing keys. Prepare a `sovereign.founding-genesis-review.v1` record with `schema`, `chain_id`, the exact `source` commit, `topology_sha256`, the `proposal` digest using the proposal schema as its domain, and `allocation_accounts` mapping the five proposal roles to their reviewed account IDs. Retain the review commitment from `cryptogenesis.codec.digest` with the review schema as its domain through an independently authenticated channel.

```sh
python -m qualification.founding_genesis_readback \
  --genesis "$sealed/genesis.json" --consents "$sealed/consents.json" \
  --proposal "$trusted_proposal" --review "$founding_review" \
  --topology "$public_topology" --expected-review "$trusted_review_digest"
```

The receipt identifies the genesis chain and state, the reviewed source and topology, the authority policy commitment and the allocations in native atoms. The live commissioning evidence must separately establish who administers the observer and whether it verified certified progression and recovery. Financial activation uses its existing authorization procedure.

For a founding record that also attests the separate valueless history, add its independently authenticated genesis commitment as `test_chain_id` before retaining the review digest. Pass that public genesis file as `--test-genesis "$sealed_test/genesis.json"`. The verifier checks the TEST native asset and reports its distinct chain identity in the same receipt. The original SOV-only readback remains available with a review that omits `test_chain_id`.

Pour inclure l’historique sans valeur dans le dossier fondateur, ajoutez son engagement de genèse authentifié sous `test_chain_id` avant de calculer l’empreinte de revue. Passez la genèse publique TEST avec `--test-genesis`. Le reçu confirme l’identité distincte de la chaîne TEST avec celle de SOV.

## GENESIS CONTROL Ω protected session

<a id="founder-en"></a>

### Before you select INITIATE GENESIS ∞

**Looking for a wallet?** [Start here](GENESIS-PARTICIPATION-EN.md). Only the founding team uses GENESIS CONTROL Ω. [Français](#founder-fr)

1. **Use the designated computer.** The enrolled operator opens the local control panel on the computer assigned to the ceremony. Keep its browser link and working folder private. To resume a ceremony, use the same folder and confirm the ceremony ID. If either is uncertain, stop and check with the operator before starting another session.
2. **Check the release.** The operator installs the [verified v1.0.0 Python wheel](GENESIS-PARTICIPATION-EN.md#verify). Compare the source, Git tree, release ID and SHA-256 of `repository-software-manifest.json` with the independently confirmed values. The publication policy pin comes separately from the enrolled authority. The hash of `SHA256SUMS` cannot replace either value.
3. **Check both indicators.** Wait for **Software release** and **Ready to initiate Genesis** to show **GO · Verified**. If either is pending, ask the operator to resolve the release check. The button alone does not establish readiness.
4. **Start enrollment.** The Founder selects **INITIATE GENESIS ∞**. Confirm the ceremony ID and choose **Download enrollment request**. The operator shares this request only with authorized participants through the established private channel. Each participant returns public records and signatures from their own device. Never include recovery words, private keys or a session link.

For an Apple Silicon Mac, follow the [software preparation and local receipt procedure](MAC-GENESIS-PREPARATION.md#english).

The request tells each participant which ceremony to join. Public SOV payments remain closed through enrollment. The founding decisions, financial activation, commissioning, independent verification of the first block and current checkpoint, and authorization to open the network are separate steps. [Check the public record](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/status.html#genesis)

<a id="founder-fr"></a>

### Avant de sélectionner INITIER LA GENÈSE ∞

**Vous cherchez un portefeuille?** [Commencez ici](GENESIS-PARTICIPATION-FR.md). Seule l’équipe fondatrice utilise GENESIS CONTROL Ω. [English](#founder-en)

1. **Utilisez le poste désigné.** L’opérateur habilité ouvre l’interface locale sur l’ordinateur réservé à la cérémonie. Gardez le lien de session et le dossier de travail confidentiels. Pour reprendre une séance, utilisez le même dossier. En cas de doute sur le poste, le dossier ou l’identifiant, consultez l’opérateur avant de lancer une deuxième cérémonie.
2. **Vérifiez la version.** L’opérateur installe le [paquet Python v1.0.0 vérifié](GENESIS-PARTICIPATION-FR.md#verify). Comparez la révision, l’arbre Git, l’identifiant de publication et l’empreinte SHA-256 de `repository-software-manifest.json` aux valeurs confirmées par un canal indépendant. L’autorité habilitée fournit séparément l’empreinte de la politique de publication. L’empreinte de `SHA256SUMS` ne remplace aucune des deux.
3. **Vérifiez les deux indicateurs.** Attendez que **Publication du logiciel** et **Prêt à initier la Genèse** affichent **FEU VERT · Vérifié**. Si une vérification reste en attente, demandez à l’opérateur d’en déterminer la cause. La présence du bouton ne suffit pas.
4. **Ouvrez les inscriptions.** Le Fondateur sélectionne **INITIER LA GENÈSE ∞**. Confirmez l’identifiant de la cérémonie et choisissez **Télécharger la demande d’inscription**. L’opérateur transmet la demande aux seuls participants autorisés par le canal privé convenu. Chacun renvoie ses données publiques et ses signatures depuis son propre appareil. Ne transmettez jamais de mots de récupération, de clés privées ou de lien de session.

Pour un Mac Apple Silicon, utilisez la [procédure de préparation et de vérification locale du logiciel](MAC-GENESIS-PREPARATION.md#français).

La demande indique à chaque participant à quelle cérémonie se joindre. Les paiements publics en SOV restent fermés pendant les inscriptions. Les décisions fondatrices, l’activation financière, la mise en service, la vérification indépendante du premier bloc et d’un point de contrôle récent, puis l’autorisation d’ouverture au public constituent des étapes distinctes. [Consulter le registre public](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/etat.html#genesis)

### Operator procedure · Procédure de l’opérateur

For a new ceremony, use the independently confirmed values above with the command below. The browser session opens locally. Pour une nouvelle cérémonie, utilisez les valeurs confirmées par un canal indépendant avec la commande ci-dessous. La séance s’ouvre localement.

| When | Required work and authority |
| --- | --- |
| GO — SOFTWARE RELEASED | For the official repository-attested v1.0.0 software, the delivery team qualifies the exact canonical source and builds, publishes from the authorized release branch through `sovereign-production-publication` with deployment review independent of the dispatcher, and authenticates the immutable release and public installation receipts. This status covers software only; native financial admission is a separate signed review. See [repository-attested software distribution](SOVEREIGN-PRODUCTION-PUBLICATION.md#repository-attested-software-distribution). |
| GO — READY TO INITIATE GENESIS | The installed engine authenticates that distribution and can open the protected ceremony from an empty workspace. |
| Ceremony enrollment | Participants join through the protected enrollment and return public accounts, validator enrollments, exact instruments and independent commitments. The engine assembles the proposed SOV state and review and signing records. The founding approvals bind this instance. |
| Protected decisions | The Founder and personal custodian authenticate their respective opening consents. The Founder reviews the sealed Genesis and signs continuity adoption, constitutional adoption and financial activation separately. Enrolled reviewers and the founding quorum authenticate the actual founding package. |
| GO — GENESIS COMPLETE | Operators use the authorized initialization handoff. Independent witnesses attest the native first block and a current checkpoint. The founding quorum signs the commissioning receipt, and the governing authority handles the separate decision to open publicly. |

```sh
sovereign-genesis-control --workspace "$ceremony_workspace" --source "$approved_source" --tree "$approved_tree" \
  --repository-release-id "$approved_release_id" --repository-manifest-sha256 "$approved_manifest_sha256" \
  --publication-pin "$independent_publication_policy_pin" --open
```

| Operator intake | Generated record or protected action |
| --- | --- |
| **Initiation** | The workstation retains `ceremony.json` and `enrollment-request.json`. Each subsequent consent and authorization has its own decision. |
| `intake/enrollment.json` and the exact UTF-8 instruments `monetary-constitution.md` and `dynasty-charter.md` | The public enrollment uses schema `sovereign.genesis-enrollment.v1`, the ceremony ID, network name, allocation account map, public account and governor policies, financial review authority policies, distinct Founder identity and policy, reserve mandate terms, fee and validator payout policies, four signed validator registrations, peer and observer TLS pins, instrument commitments, capability profile, separate TEST Genesis and admitted native options. The engine fixes the constitutional SOV amounts and prepares the draft candidate, monetary proposal, topology, reviewer readback and exact opening signing requests in `genesis-package/`. |
| Independently retained `intake/genesis-pins.json`, `intake/financial-review-inputs.json` and `intake/observation/` | The pins contain the source, tree, Genesis review commitment, publication policy commitment, and opening and current witness commitments. The financial inputs contain the issuance and expiry, independent founding evidence commitments, continuity disposition and its evidence, and the security budget. The engine combines these with the verified software release and the independently reviewed runtime measurements. |
| `intake/opening-operator-runtime-approvals.json` and `intake/operator-runtime-approvals.json` | The measured opening and restart inventories bind each enrolled validator to its approved configuration and the published validator wheel. Their exact bytes enter the signed private founding package. |
| `intake/founding-review-pin.json`, `intake/founding-review.json` and `intake/opening-consents.json` | Retain the independent financial review commitment as a JSON string and return its signed quorum response and the other opening role consents. Include any separately authorized compute or commerce evidence required by the selected native profile. The protected decision screen opens after verification. The Founder and personal custodian return their separate consents there. |
| Protected signing devices | Exact requests appear in `genesis-package/handoff/decisions/`. The enrolled signer verifies the displayed decision and returns its signed receipt through `intake/protected-decisions/`, using the same request filename. The ceremony applies the same checks as for a browser upload. The sealed review still requires confirmation in the ceremony. |
| Verified Founder decisions and immutable release readback | The engine retains each signed decision and seals the native Genesis. It then writes the financial activation approval and `handoff/validator-initialization.json`, which names the verified software release, committed inputs and each seat's approved runtime. |
| Authentic first-block witness and quorum responses | The engine builds the signing request from the independently witnessed certificate. Return one signed bundle per enrolled authority in `intake/observation/commissioning-signatures/<authority>.json`. The engine verifies the historical authorization and responses, then assembles the commissioning receipt at quorum. A fresh independently signed checkpoint is required for commissioning readback. |

The workstation retains the decision journal and authenticates the immutable distribution on resumption, including after the software approval window expires. The financial approval window governs new founding effects. A valid historical first-block witness can support later receipt assembly using the originally retained activation approval. The engine writes `handoff/public-opening-review.json` after verifying current commissioning evidence. The founding authority uses that record for its separate authenticated public opening decision.

L’opérateur habilité authentifie et installe le [paquet wheel v1.0.0 publié](GENESIS-PARTICIPATION-FR.md#verify) sur le poste de cérémonie dédié. Il obtient auprès d’une source indépendante la révision publiée, l’arbre Git, l’identifiant de la version et l’empreinte SHA-256 du manifeste, ainsi que l’empreinte de la politique de publication conservée séparément. GENESIS CONTROL Ω authentifie cette distribution immuable avant l’ouverture de la séance. En sélectionnant **INITIER LA GENÈSE ∞**, le Fondateur ouvre une séance privée. Le système assemble le projet de Genèse et les demandes de signature au fil des inscriptions authentifiées. Chaque consentement et chaque autorisation fait l’objet d’une décision protégée distincte. Les titulaires des rôles et les témoins conservent leurs propres dispositifs.

### Resume a previously assembled package

The previously qualified stage-based workflow remains available for retained packages. The Founder reviews the records and returns detached signatures from the enrolled devices in the browser.

```sh
sovereign-genesis-control --workspace "$ceremony_workspace" --pins "$independent_pins" --open
```

| Input | Authenticated record |
| --- | --- |
| `candidate.json`, `proposal.json`, `genesis-review.json`, `topology.json`, `test-genesis.json` | Exact candidate, monetary terms, independent Genesis readback, production topology and the distinct TEST Genesis. |
| `opening-consents.json` | Array of complete signed consent records for the enrolled opening roles. Already authenticated Founder and personal-account consents can be included. |
| `admission/` | Financial admission inputs and signed founding review, including the exact Constitution, DYNASTY charter and matching release manifest. |
| `observation/` | Enrolled `opening-witness-policy.json` and `current-witness-policy.json`. The witness and commissioning teams deposit the signed checkpoints, native seals and commissioning receipt here as they become available. |
| Separately retained pins JSON | `source`, `tree`, `genesis_review`, `founding_review`, `publication_policy`, `staged_artifact_id`, `staged_artifact_sha256`, `opening_witness`, `current_witness`. |

The session verifies the exact protected stage, its enrolled publication approval, both signed validator runtime inventories, the financial review and the independent witness policies. It resumes from `decisions/` using the same enrolled inputs, validates every retained signature and rejects a receipt for a different step. The two opening consents use the existing Genesis consent statement and transcript. The three protected decisions use the existing founding signing request format and a response object with `decision`, `review_id` and `signatures`. The sealed Genesis review uses the exact authenticated ledger and roster commitments. Follow the protected signing procedure below to independently confirm the decision on its enrolled device.

For a retained native-signed stage package, the authorized release operation uses the protected repository workflow and its enrolled publication approval. Keep the staging receipt and its approved archive available for a restart. This legacy sequence does not republish the already released repository-attested v1.0.0 software. With either profile, the session verifies the applicable immutable release and exposes `admission/activation-approval.json` to enrolled commissioning operators only after the applicable financial admission and protected Founder decisions are authenticated. The operator checks the installed runtime before initializing. A verified commissioning receipt still requires the authenticated first-block witness, commissioning quorum, and an independently witnessed current checkpoint that replays from the same Genesis. A completed journal reauthenticates its already published release on resumption after the publication window expires. The operator retains `decisions/observation-anchor.json` through the authenticated continuity procedure. The founding authority records a separate authenticated public opening decision using the commissioning evidence.

L’opérateur habilité ouvre la séance protégée sur le poste local. L’interface présente la Constitution, l’état monétaire initial et les décisions distinctes en français ou en anglais. Elle reprend à partir des reçus déjà vérifiés. Les signataires utilisent leurs dispositifs enregistrés. L’interface vérifie la version immuable publiée et l’attestation indépendante du premier bloc. L’autorité fondatrice consigne la décision d’ouverture au public selon la procédure établie.

## GENESIS CONTROL Ω offline review

The release operator can prepare a bilingual founding review without opening a network connection. Use the independently authenticated readback tool and the same artifacts, with the TEST genesis included in the pinned review.

```sh
python -m qualification.founding_control \
  --genesis "$sealed/genesis.json" --consents "$sealed/consents.json" \
  --proposal "$trusted_proposal" --review "$founding_review" \
  --topology "$public_topology" --expected-review "$trusted_review_digest" \
  --test-genesis "$sealed_test/genesis.json" --output "$private_review"
```

Vincent can open `review-en.html` or `review-fr.html` directly. The source, topology, proposed allocations, sealed consents and chain separation are derived from the verified inputs. Each partial finding links to the keyless readback through `review.json`. An unset machine state means this packet did not establish a qualification status for that area. The output establishes an offline review. Live acceptance, formal monetary adoption and authenticated activation use their separately authorized mechanisms.

L’exploitant prépare le même dossier à partir des fichiers publics authentifiés. Ouvrez `review-fr.html` pour consulter les engagements et la répartition proposée. La qualification indépendante, l’adoption de la constitution et l’activation authentifiée demeurent des décisions distinctes du dossier hors ligne.

### Authenticated review and founder decisions

After the enrolled authority quorum verifies the evidence, the release operator can add `--admission "$financial_review"`. The directory holds `release.json`, `activation-policy.json`, `founding-review.json` with the signed quorum statement, and the exact files in `founding-package/`, including the continuity charter and instrument for v5. The review must match the chain, source and topology verified by the keyless genesis readback. The display includes the exact constitutional text and the verification time and expiry of the quorum's evidence.

If the same directory contains `activation-approval.json`, the viewer verifies the protected founder signatures and shows their separate receipt IDs in `review.json`. Version five adds a distinct continuity adoption signature. Startup authority remains in the financial peer and requires its operator and device controls. A static review reports evidence at verification time. Read the current operator and observation records for live network status.

L’option `--admission` vérifie les pièces et le quorum inscrits pour la genèse évaluée. Le dossier affiche le texte constitutionnel exact et la période de validité de la revue. Les signatures protégées d’adoption et d’activation sont vérifiées séparément.

### Verify a founder request in the protected environment

Run the verifier in the protected signing environment using authenticated software and an independently retained review pin. Use the same public inputs and `--admission` directory and replace `--output` with `--verify-signing-request "$request"`. For the chartered v5 profile, independently select `--decision continuity_adoption`, `--decision constitution_adoption` and `--decision founder_activation` on their respective requests. The sealed Genesis already includes a separate constitutional Founder consent and the consent for each opening account under its own key policy.

This mode revalidates the genesis readback and the current authority quorum and rebuilds the requested native transcript. It compares the complete export byte for byte and returns the verified decision, exact constitutional terms and genesis readback on standard output. The protected signer uses that locally verified result to display the decision for explicit approval. The verifier uses public inputs only. Signature generation and the native startup gate use their separate protected procedures.

Dans l’environnement de signature protégé, utilisez le vérificateur authentifié et l’empreinte de revue obtenue indépendamment. Remplacez `--output` par `--verify-signing-request "$request"`. Pour le profil v5, choisissez séparément `continuity_adoption`, `constitution_adoption` et `founder_activation` avec `--decision`. La genèse scellée contient déjà le consentement distinct du fondateur constitutionnel et celui de chaque compte d’ouverture selon sa propre politique de signature.

### Certified post-founding observation

After the first certified SOV block, provide the same independently pinned founding inputs and `--admission` directory. Add `--observation` with the public commissioning receipt, opening and current checkpoint bundles and policies, and the `seals/` directory. Use the filenames described in the [continuity procedure](SOVEREIGN-CONTINUITY.md#prepare-the-commissioning-receipt). Pass the independently retained policy commitments with `--opening-witness-pin` and `--current-witness-pin`. Supply `--minimum-height` or the previously retained `observation-anchor.json` with `--previous-checkpoint` when continuing an existing observation.

The application verifies the founding receipt at its authenticated observation time and independently verifies the current witnessed checkpoint at the present time. It replays every intervening native certificate, compares the state root, and checks ancestry against the retained checkpoint when supplied. The resulting English and French views show the certified height, block, roster size, and evidence validity. Retain the new `observation-anchor.json` through the trusted operator channel. The observation view uses public evidence and opens without node or wallet credentials.

Après le premier bloc SOV certifié, conservez les pièces fondatrices authentifiées et le dossier `--admission`. Ajoutez `--observation` avec le reçu de mise en service, les attestations et politiques d’ouverture et de contrôle courant, ainsi que le dossier `seals/`. Consultez les noms de fichiers dans la [procédure de continuité](SOVEREIGN-CONTINUITY.md#prepare-the-commissioning-receipt). Fournissez les engagements des deux politiques obtenus par un canal indépendant avec `--opening-witness-pin` et `--current-witness-pin`. Pour poursuivre une observation, utilisez `--minimum-height` ou fournissez le fichier `observation-anchor.json` conservé avec `--previous-checkpoint`.

L’application vérifie le reçu fondateur et l’attestation indépendante du premier bloc, puis le point de contrôle courant à l’heure de la vérification. Elle rejoue les certificats natifs et vérifie la continuité avec le point de contrôle conservé. La vue indique la hauteur, le bloc certifié, le nombre de validateurs actifs et la durée de validité de la preuve. Conservez le nouvel engagement `observation-anchor.json` dans votre canal d’exploitation authentifié.
