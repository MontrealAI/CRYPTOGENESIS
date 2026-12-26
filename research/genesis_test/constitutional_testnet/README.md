# 🌌♾️ SOVEREIGN Ω v3.3.3 | THE LAST GENESIS

## CONSTITUTIONAL TESTNET ∞

*Beyond Quantum Resistance. Toward Superintelligent Cryptographic Resilience.*

**Final pre-production TESTnet qualification — not a public deployment.**
This separate workstream preserves Community TEST 00001's original chain. It
neither enables SOV nor supplies any standing authorization to operate a network.

[English](#english) · [Français](#français) · [♾️ NODE ∞ + WALLET ∞ integrated stack](STACK.md) · [Frontier productive qualification / Qualification productive](FRONTIER.md)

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

### Exact constitutional reference and complete clause register

The 14 December 2026, 57-page English candidate supplied by the Founder for
qualification is byte-identical to the PDF at the pinned
[publication candidate](https://github.com/MontrealAI/CRYPTOGENESIS/tree/6d88912193eb95ca9deca0f038273f8e8ad5cf74/docs/constitution/v3.3.3)
(SHA-256 `160af8233e9215ce7c51c57c2efd01f94812634fe90ed59825ba72e03f4f405d`).
The 110 Constitution clauses and 48 Dynasty Charter clauses were compared
with the corresponding English Markdown headings and narrative text; the
opening allocation table also matches. The candidate is unsigned; the English
reference, French reading translation and adoption assurance schedules are
retained, not treated as already adopted legal instruments.

The [machine-readable parity register](constitution-parity-register.json) maps all
**158 clauses and ten assurance schedules**, with exact source-section digests,
article-level evidence requirements, existing historical stock-test source
references, and explicit OPEN/PARTIAL_ISOLATED statuses. No clause is marked
fully accepted for the intended network. A historical test filename is a
review lead, not proof of enforcement. External legal, title, independence,
authority, consent and operational claims require appropriate independent
evidence rather than a code assertion.

Verify the complete register from the exact public reference revision:

```sh
git fetch --depth=1 --no-tags origin 6d88912193eb95ca9deca0f038273f8e8ad5cf74
python3 -I -B research/genesis_test/constitutional_testnet/constitution_register.py --repo .
```

Optionally pass `--pdf /path/to/the/exact-candidate.pdf` to verify a local copy
byte-for-byte. This is a read-only reference/coverage check. The stock
constitutional TEST authority boundary remains HOLD. No production gate is
changed. The two actual public TESTnets must ultimately be independently
identified in bilingual wallet/receipt views, operate concurrently under
separate custody, and refuse wrong-network state, authority and receipts.
No live operation or constitutional acceptance is inferred from this register.

### What is proven, and what is not

Five existing native governance and returning-wallet tests passed on the independently extracted
exact stock v3.3.3 source: Founder consent plus distinct custodian/governor
quorum, fee-inclusive reserve mandate limits, personal ownership and fee
distribution during suspension, and preservation of spent reserve budget and
veto after succession, plus the historical charter fixture returning from an
early checkpoint across two effective procedure changes and a third proposal.
See the [stock fixture receipt](stock-governance-fixture-receipt.json)
and dedicated CI. These are SOV-shaped disposable in-memory governance
fixtures, not real SOV, not the intended constitutional TEST authority profile,
and not a full clause acceptance result.

The retained [local qualification receipt](qualification-receipt.json) was independently regenerated twice with byte-identical results on Python 3.12.16 / OpenSSL 3.5.10. The original five intent tests and three reference tests passed. The [integrated native NODE/WALLET stack](STACK.md) adds two isolated TEST profiles, real wallet SDK payment and keyless cold NODE restoration. The [native browser proof bridge](STACK.md#browser-wallet--actual-native-proof-interoperability) additionally passed two profile checks, four witnessed balances and two settlement checks with the browser modules, refusing 18 invalid inputs. The [hosted Chromium check](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/51656438808/job/159674862860) at head `12d6eb11d25e939ab29541f54559fd27a3dd1a9e` passed the EN/FR offline proof-import UI (four displays, six refusals). The [real private IPFS transport test](STACK.md#node--real-private-ipfs-proof-transport) additionally retrieved both disposable proof histories after origin loss and replica restart, with two keyless native replays. These are not public availability or production authorization.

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

**Référence exacte :** le [registre de parité](constitution-parity-register.json)
recense les 158 clauses (110 Constitution, 48 Charte) et les dix annexes
d’assurance du dossier du 14 décembre 2026. Le PDF anglais fourni correspond
octet pour octet à la révision de référence; les textes et la traduction de
lecture sont épinglés. Le registre distingue les essais partiels des
exigences non qualifiées; il ne confère ni adoption, ni autorité, ni preuve
d’exploitation. Exécutez les commandes de vérification ci-dessus. Les deux
réseaux publics devront fonctionner en parallèle avec identités et garde
distinctes et refuser les données et reçus du mauvais réseau.

**En attente :** le noyau d’origine réserve l’autorité constitutionnelle à
la dénomination SOV financière. Il refuse son inscription pour TEST. Ne pas
contourner cette séparation. Un profil constitutionnel natif strictement TEST,
examiné séparément, doit reproduire les règles de garde, de mandats, de
succession, de gouvernance, de règlement, de reprise et de continuité avant
l’ouverture. Une nouvelle activation exige sa propre autorisation; aucune
opération n’est lancée par ce dossier. Le coût supplémentaire doit rester C$0.

### v8.8.8 NODE ∞ and WALLET ∞ · same-history recovery / reprise du même historique

From a clean reviewed commit on GitHub, run on Linux/amd64 with Docker:

```sh
sh research/genesis_test/constitutional_testnet/recover-test.sh
```

The build retrieves the public commit and stock TEST reference over the network.
The one-shot container runs offline, unprivileged, with temporary storage and
no host volumes. No local uncommitted changes are used. Record the commit and
image ID printed on stderr alongside the JSON on stdout. The image is a test
harness, not an authenticated operational release. Some build inputs (including
the Node image tag and system packages) still need immutable release pins.

For each disposable network, the runner removes the local browser packet before
IPFS retrieval. With the origin stopped, a fresh peer obtains history and the
public wallet packet from the restarted replica. Native replay restores a new
keyless NODE database. A new Python process reopens each database, checks integrity,
supply and state against local pins, reconstructs the settled receipt from disk,
and gives the recovered packet to the JS verifier and offline EN/FR Chromium UI.
No live enrollment, SOV authority, public availability, independent operator,
physical wallet recovery or unattended signing claim follows from this drill.
The v3.3.3 fixture name and its TEST authority refusal remain unchanged.

Depuis une révision publiée et vérifiée, exécuter la commande ci-dessus sous
Linux/amd64 avec Docker. La construction accède au réseau. Le test hors ligne
restaure deux historiques temporaires après le retrait de la source IPFS.
Le portefeuille vérifie les reçus récupérés en anglais et en français.
Aucune ouverture publique, autorisation financière ou garde réelle des clés.

### Native v8.8.8 rehearsal · Reprise constitutionnelle

The Docker command above now enables `--authority` on the reviewed candidate
commit. Without that flag the original stock comparison remains in force.
The new isolated profile binds the SHA-256 of the 158-clause and ten-schedule
parity register to genesis. It grants no legal or operational authority.
A different register, financial activation, missing authority, Community
denomination or shifted allocation must fail. The ordinary financial path
and the stock refusal of unmarked TEST founder authority remain in force.

| Height | Required native result |
|---|---|
| 1 | A replacement wallet process restores the encrypted disposable owner backup, rejects lock contention and signs one transfer. |
| 2 | The reserve custodian and three governors spend 100 atoms plus nine fees under a temporary mandate. |
| 3 | The holder vetoes further reserve payments to that recipient. |
| 4 | The outgoing holder authorizes a disposable software succession proposal. |
| 5 | Holder, incoming proof of possession and three governors establish generation two. The unused permit expires. The veto, spent budget and account state survive. |
| 6 | The incoming holder authorizes the proposal again. |
| 7 | A governor quorum and the new holder certify the decision against the current parent. No software is installed. |

All mandate terms, names, evidence commitments and deployment descriptors are
test inputs. The manifest field uses the exercise script digest as a stand-in.
This profile exercises reserve mandates and voluntary succession only.
It does not enroll the complete charter, incapacity adjudication or every
constitutional obligation. Each irreversible decision needs separate review.

Two bilateral witness policy changes connect heights 1, 4 and 7 under a
synthetic clock. A reader stops before an incomplete handover certificate
and rejoins on the complete certificate. The browser verifies the first
receipt under the final checkpoint. The native audit verifies policy history.
All processes share one administrative domain. Local file locking cannot
fence a signer on another host.

The integrated artifact contains the commit, image ID, receipt, checksums and
`outstanding.json`. Each of the 29 cases in #351 remains pending independent
live evidence. The inventory and signed review tools come from #351 at
`bb5e372db9996524fb28423decd7a88ed1c4745d`. Keep review keys separate
from custody. Never feed a laboratory receipt to the live evidence inventory.
Require a separately adopted TEST instrument, independently authenticated
release and custody, C$0 operating envelope, verified shutdown and cleanup,
and a continuous observed 72-hour trial with both Founder computers offline.
Reconcile every interruption, pending operation and outstanding obligation.

La commande Docker exécute sept blocs TEST temporaires. Deux renouvellements
bilatéraux des témoins utilisent une horloge simulée. Le changement de titulaire
préserve les comptes, le veto et les dépenses antérieures. Le portefeuille
vérifie le premier reçu après la reprise. La garde indépendante, la continuité
réelle et les 29 décisions de qualification demeurent à démontrer. Aucune
adoption, mise en service, distribution réelle ou activation financière.

### Distribution boundary and elapsed-time checks

The enrolled v3.3.3 package stays unchanged. The Docker runner extracts the
candidate source into temporary storage. `build_authority.py` checks both
original module digests, the reviewed patch and all three resulting module
digests. Any difference stops the build. Only the isolated TEST processes load
this variant. The original wheel cannot replay the new profile. Retain the
candidate source, build inputs and native variant digests for independent replay.

The seven-block recovery run uses the native live admission queue and four
separate validator processes over mutually authenticated loopback TLS. At
height four the test filters peer reads into two pairs, submits the same signed
handover twice, checks the duplicate ID and observes at least eight seconds
without advancement. After rejoining, all four stores must agree. One validator
process is stopped and restarted against its persistent store. The first wallet
receipt must remain verifiable after all four original processes exit.

A second disposable genesis runs an elapsed-time check for at least 120 seconds.
It repeats the split and restart, continues submitting payments, rotates process
restarts every ten heights and replays the first receipt at the final tip. Its
history is separate. Time on this chain cannot be added to another run. The
test filters peer delivery in software. It cannot establish geographic fault
isolation, independent administration or public availability.

For a longer private exercise on a clean, reviewed Linux checkout with Git,
Python 3.12, OpenSSL 3.5 and libsodium, run the following from the repository
root. This exercises the native processes without the IPFS or browser jobs.
The duration is a minimum. Allow extra time and temporary storage for replay.

```sh
python3 -IB research/genesis_test/constitutional_testnet/qualify_stack.py --repo . --authority --soak-seconds 600
```

La distribution historique reste intacte. Le banc d’essai vérifie les empreintes
avant et après la construction du profil TEST temporaire. Quatre processus
locaux valident les blocs, interrompent les échanges entre deux groupes puis
convergent. La seconde exécution mesure le temps réel sur une chaîne distincte.
Les deux essais partagent une seule administration et ne prouvent aucune
disponibilité publique.

### Height-120 recovery regression

Run `sh research/genesis_test/constitutional_testnet/recover-test.sh` from the
reviewed commit. The isolated Linux amd64 image selects the repository's
existing in-process OpenSSL EVP backend from the system libcrypto package.
It retains the complete native database, lock and signed-seal checks. No
trusted snapshot is substituted. The original wheel stays unchanged.

After the height-five restart, the second disposable history cycles through
all four validators at ten-height intervals. For planned maintenance it chooses
a seat outside the next two proposers. Peer reads omit that endpoint while
the certified roster stays fixed at four. Three validators must finalize one
new transfer before the fourth process is started. A second transfer proceeds
concurrently with its startup. Before another interruption, the replacement
process must report the original durable height and then the same new tip and
store height as its peers. A slow or absent returning peer can still delay
the next test step. This is scheduled maintenance, not arbitrary outage tolerance.

The container exercises the restart at height 120, removes the old three-second
pacing pause for this regression and continues through at least height 122.
The elapsed receipt reports monotonic milliseconds for stop, payment with
one seat absent, startup, and observed catch-up including the second payment.
Startup overlaps catch-up. Do not sum them. The gap series measures time
between observed finalized blocks, including test coordination. The largest
gap and each observed maintenance cycle must stay below the historical
91,000 ms observation. This is a regression check, not a service guarantee.
CPU, history length and chosen proposer affect timings. Compare like workloads.

For an isolated native-only check with the same installed library on Debian
amd64, run from a clean candidate checkout.

```sh
CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3 \
python3 -IB research/genesis_test/constitutional_testnet/qualify_stack.py \
  --repo . --authority --soak-seconds 120 --recovery-regression
```

La reprise programmée conserve le quorum de trois sur quatre et vérifie
le premier paiement avant le redémarrage du quatrième processus. La mesure
locale ne constitue ni une preuve de garde indépendante ni une observation
de disponibilité publique pendant 72 heures.
