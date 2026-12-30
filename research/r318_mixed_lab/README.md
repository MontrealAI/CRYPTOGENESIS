# R3.18 · Mixed constitutional/native execution laboratory

**Status: research only. No commissioning or financial authority.** This isolated, disposable experiment tests the integration boundary between the R3.18 operating ledger and native programmable execution. It neither modifies nor replaces LIGHT, TEST-Y H15, RC9, a protected release, or the constitutional text. It requires the exact private R3.18 review archive; the audit authenticates all 210 clauses, 34 schedules and 163 cases without treating them as accepted.

The previous R3.18 research engine accepts only the isolated operating decision envelope; the stock native ledger requires four or seven Governors in Genesis. The combined lab uses a separate signed instrument, a unique network identity, zero Governors, 1 billion valueless TEST with five constitutional allocations, the original native dual-PQ verifier, and R3.18 decisions alongside native registration, payment and strict v4 Wasm execution. The normal ledger admission behavior remains unchanged; a narrow hook in a **copied, hash-pinned** core is selected only by the experimental subclass. No existing chain is admitted.

The test funds ordinary users through a personal-owner payment and sponsored enrollment, executes two participant transfers and seven fungible token/NFT operations, rejects duplicate payments, direct reserve debits, missing key proof, current/prospective office names, common keys, incomplete certificates and tampered origins. It proves retirement of founding authority when the first four Governors are constituted and resumes native payments after the change. It then replays every block from the same origin.

## Reproduce offline

Use the exact public base commit, Python 3.12, OpenSSL 3.5 with matching libcrypto, libsodium, Node 24, and the hash-pinned dependency inventory at `research/genesis_test/constitutional_testnet/compute/fork-linux-x64.txt`. Install dependencies in a disposable venv from trusted wheels using the existing `--require-hashes --no-deps` procedure. No secrets or credentials are needed.

```sh
umask 077
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
BOX=$(mktemp -d)
python -B research/r318_mixed_lab/prepare.py --review "$REVIEW" --runtime "$BOX/runtime"
python -B "$BOX/runtime/mixed_r318.py" "$BOX/history" "$BOX/runtime/private-source/R3.18-source-commitments.json"
```

Record the origin, final height and terminal pin via a separately trusted route. Use a fresh process to replay:

```sh
python -B "$BOX/runtime/verify.py" "$BOX/history" "$BOX/runtime/private-source/R3.18-source-commitments.json" \
    --origin "$ORIGIN" --height "$HEIGHT" --tip "$TIP"
```

Keep the private review, derived runtime and generated histories outside Git. The shared local experiment uses synthetic identities, calendar and independent-evidence fixtures, not real institutional consent. Native transaction families are deliberately restricted to the coverage under study. The lab does not implement independent validator replacement, full governance-native interoperability, continuous field operation, production financial rules, Osaka admission, custody recovery across separately administered hosts or public browser enrollment. General account rotation and recovery, native fee sponsorship and independent round/witness network transport are not newly qualified by this lab. A direct certificate is not proof of independently operated consensus. All 163 full operational dispositions remain HOLD. No C$ expenditure or infrastructure mutation.

## Français

**Recherche uniquement.** L'essai isolé associe le moteur de gouvernance R3.18 à l'inscription, aux paiements et à l'exécution programmable natifs, avec zéro gouverneur à la Genèse et un milliard de TEST sans valeur. Il vérifie la conservation monétaire, le transfert des pouvoirs à la première instance des gouverneurs et les refus de sécurité, puis rejoue l'historique complet. Aucun réseau existant, document constitutionnel, actif SOV ou logiciel protégé n'est modifié. La garde indépendante, la conformité à la production et l'acceptation opérationnelle restent à démontrer.
