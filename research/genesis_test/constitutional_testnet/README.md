# 🌌♾️ SOVEREIGN Ω v3.3.3 | THE LAST GENESIS

## CONSTITUTIONAL TESTNET ∞

*Beyond Quantum Resistance. Toward Superintelligent Cryptographic Resilience.*

**Final pre-production TESTnet qualification — not a public deployment.**
This separate workstream preserves Community TEST 00001's original chain. It
neither enables SOV nor supplies any standing authorization to operate a network.

[English](#english) · [Français](#français)

## English

### The proposed valueless monetary profile

| Role | Share | TEST | Native atoms |
| --- | ---: | ---: | ---: |
| Frontier Reserve | 50% | 500,000,000 | 500,000,000,000,000,000 |
| Network Security | 20% | 200,000,000 | 200,000,000,000,000,000 |
| Ecosystem | 15% | 150,000,000 | 150,000,000,000,000,000 |
| Treasury | 9.78% | 97,800,000 | 97,800,000,000,000,000 |
| Founder | 5.22% | 52,200,000 | 52,200,000,000,000,000 |
| **Total** | **100%** | **1,000,000,000** | **1,000,000,000,000,000,000** |

Nine decimals; no issuance after opening. The intended final TESTnet is a
separate valueless network with separately authenticated origin, identities,
state, custody and routes, not a fork of Community TEST 00001. The unsigned
constitutional publication candidate remains a separate instrument under
[PR #193](https://github.com/MontrealAI/CRYPTOGENESIS/pull/193). Neither its
publication nor this profile is constitutional adoption or financial activation.

### Quick start: reproduce the exact native checks

Use a disposable supported Linux environment with Git, Python 3.12+ and
OpenSSL 3.5+ supporting the two standard post-quantum signature families, plus
libsodium. The tested native source is the original
[`f7cd5ed`](https://github.com/MontrealAI/CRYPTOGENESIS/tree/f7cd5edd2b927041df41a9d539f809f12424e3ea)
TEST validator source; fetch the stock tag into the checkout separately if
not already present. The command reads the pinned Git object rather than
uncommitted files, runs in process, and uses only disposable identities. No
network, infrastructure, vault, live keys or persistent ledger is used. Do
not run this against original-chain live state. No credentials are needed.

From the root of the qualification checkout:

```sh
# Obtain the independently authenticated stock revision from the published TEST tag.
git fetch --no-tags origin refs/tags/sovereign-validator-v3.3.3-test-f7cd5ed
python3 -B -m unittest discover -s research/genesis_test/constitutional_testnet -p 'test_*.py' -v
python3 -I -B research/genesis_test/constitutional_testnet/qualify.py --repo .
```

Fresh artifact provenance remains separate from Git source identity. The
qualification program checks the exact pinned Git object and emits a digest of
its selected archived source bytes. It does not create a deployable Genesis,
export identities, provide a wallet or issue real assets. The reported height
is a disposable fixture height, unrelated to either future operational network.

### What is proven, and what is not

The retained [local qualification receipt](qualification-receipt.json) was independently regenerated twice with byte-identical results on Python 3.12.16 / OpenSSL 3.5.10. Five intent tests passed. Hosted CI and actual public deployment must be verified independently.

The stock runtime certifies a one-atom TEST transfer and independently replays
it with key generation and signing disabled, preserving 10^18 atoms, the exact
opening allocation and native 3-of-4 finality. Duplicate and cross-chain
transactions are refused. The actual stock source also refuses enrollment of
Founder authority without the governed financial profile, and refuses TEST as
the denomination even when provided a disposable non-authority pin.

**HOLD — full constitutional TEST profile.** The existing
[`founder_authority.configure`](../../../cryptogenesis/founder_authority.py)
and [`sov_constitution.verify_terms`](../../../cryptogenesis/sov_constitution.py)
are bound to the financial SOV denomination. Never bypass those checks or
rename a SOV-shaped fixture as publicly spendable TEST. The existing
[`opening_continuity` research profile](../../../tests/test_opening_continuity.py)
exercises chartered succession with disposable SOV-shaped records;
[`financial_gate`](../../../cryptogenesis/financial_gate.py) explicitly
excludes those research configurations from financial startup. These are
related but not equivalent tests. Native security and software release
approval remain separate.

The final public pre-production network requires an explicitly reviewed
**valueless native constitutional profile**, exercising the intended rules
without the financial activation field or access to production custody.
It must have a distinct committed network identity, original-chain exclusion,
reserve and fee accounting, institutional mandates and independent quorum,
Founder succession and dispute review, signed governance changes, user wallet
recovery and verified settlement, qualified software succession, and real
operator and disaster recovery exercises. The correct solution is a scoped,
audited TEST-only enrollment, not relaxing production checks or substituting
strings in a production configuration. Any actual opening and origin, custody,
funding, infrastructure and spend decisions need their own authorization.

This last TESTnet is the final pre-production gate; public usability and
measured uptime must be demonstrated, not inferred from this isolated pass.
C$0 incremental spending remains a requirement. Community TEST 00001 operation
continues separately; no shared live signer, state or public port is implied.

## Français

### Le dernier réseau d’essai avant le déploiement

Un réseau distinct, sans valeur monétaire : **1 milliard de TEST**, neuf
décimales, aucune émission après ouverture. Les cinq allocations proposées
figurent dans le tableau ci-dessus (50 %, 20 %, 15 %, 9,78 %, 5,22 %).
La Constitution candidate n’est pas adoptée du seul fait de la publication de
ce dossier. Le SOV financier reste inactif. Community TEST 00001 conserve sa
propre chaîne, ses soldes, son historique, ses identités et son exploitation.

Pour reproduire la qualification isolée, utilisez un environnement Linux
jetable compatible doté de Git, Python 3.12+, OpenSSL 3.5+ et libsodium.
Récupérez la révision TEST authentifiée, puis exécutez les commandes ci-dessus.
Aucune infrastructure ou clé réelle n’est lue ou utilisée; aucune clé n’est
exportée. Les résultats décrivent un scénario en mémoire.

**Réussi :** répartition exacte, 10^18 atomes conservés, finalité native à
3 validateurs sur 4, paiement TEST et vérification indépendante sans signature,
refus du double envoi et de la transaction provenant d’une autre chaîne.

**En attente :** le noyau d’origine réserve l’autorité constitutionnelle à
la dénomination SOV financière. Il refuse son inscription pour TEST. Ne pas
contourner cette séparation. Un profil constitutionnel natif strictement TEST,
examiné séparément, doit reproduire les règles de garde, de mandats, de
succession, de gouvernance, de règlement, de reprise et de continuité avant
l’ouverture. Une nouvelle activation exige sa propre autorisation; aucune
opération n’est lancée par ce dossier. Le coût supplémentaire doit rester C$0.
