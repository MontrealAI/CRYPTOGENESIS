# Participant replay · Relecture des transactions

**Local fixture only · Parity HOLD**
**Essai local uniquement · Parité en attente**

Source [#429](https://github.com/MontrealAI/CRYPTOGENESIS/commit/e7dff542e8914a838584ff612ef77c0d77f77ae0) · [#401 lab](../../../qualification/prague/participants/README.md) · [Observed data / Données observées](receipt.json)

| Check / Vérification | Observation |
| --- | --- |
| Client | 9/9. Discovery and financial refusal used mocks. La découverte et le refus du profil financier ont été simulés. |
| WALLET | Chromium restored the owner backup and signed a deployment through the French interface. The English form verified an incoming transfer. Restauration et signature du déploiement en français. Vérification du virement reçu en anglais. |
| Prague | H1–2 admitted capabilities. H3–21 included 19 executions, 15 committed. H9, 10, 17 and 19 reverted and incurred fees. Deux capacités admises, 19 exécutions certifiées, dont 4 annulées avec frais. |
| Escrow / Séquestre | Two deposits of 20 units. H7 paid 7 to agent B, H8 paid 5 to the owner, H21 paid 3 to agent A, leaving 25 in escrow. Deux dépôts de 20 unités. Versements de 7 à B, 5 au propriétaire et 3 à A. Solde sous séquestre de 25. |
| Fees / Frais | The collector received 38,009,391 fixture units, including 8,000,012 for reverts. Le compte de perception a reçu 38 009 391 unités d’essai, dont 8 000 012 pour les exécutions annulées. |
| Recovery / Récupération | Simulated reply loss after local admission of the H7 packet. A new wallet and server reopened the same queue. The exact historical envelope yielded one plan and one verified execution. Réponse perdue simulée, file locale réouverte après redémarrage, une seule opération planifiée et exécutée. |
| Archive | Separate origin. After 32 newer calls, the original H3 receipt was verified at its historical root while the observer remained at H35. Sur une autre origine, reçu du bloc 3 vérifié après 32 autres appels, sans recul de l’observateur au bloc 35. |

The owner and a delegate each recorded one entry in the deployed Register. The contract reverted the overspend, an unauthorized stop, a stopped request and an obsolete revision. Concurrent repeats returned one signed packet per request. The original verifier checks round proofs, exact calls, revocation and receipts. [replay.py](replay.py) separately applies native block certificates to the ordinary Ledger and checks all 14 account balances plus escrow after each block. Both processes use the same execution core. This is a separate keyless replay under common administration. It supplies no independent institutional approval.

Le propriétaire et un délégataire ont chacun consigné une entrée dans le contrat Register déployé. Le contrat a annulé un dépassement, un arrêt non autorisé, une demande après arrêt et une ancienne révision. Les répétitions simultanées ont renvoyé le même message signé. Le vérificateur d’origine contrôle les preuves du consensus, les appels exacts, la révocation et les reçus. Une seconde relecture sans clés applique directement les certificats au registre ordinaire et contrôle les 14 comptes et le séquestre à chaque bloc. Les deux processus partagent le moteur d’exécution et la même administration. Aucune approbation institutionnelle indépendante n’en découle.

**Scope / Portée.** The source fixture opens with 300,260,000 undenominated units and pre-funded actors. Both agents are programmatic clients with locally generated test identities. Its evolution descriptor retains the historical BASE from run.py. It does not exercise TEST-Y, the R3.11 allocations, a public faucet, production or cross-host signer exclusivity. The outer fee cap depends on the local signer journal.

L’essai démarre avec 300 260 000 unités sans dénomination et des comptes préfinancés. Les deux agents sont des clients logiciels dont les identités d’essai sont générées localement. Le descripteur conserve la référence historique BASE de run.py. L’essai ne couvre ni TEST-Y, ni les allocations R3.11, ni la distribution publique, ni la production, ni l’exclusivité de signature entre machines. Le plafond de frais dépend du journal local du signataire.

## Reproduce / Reproduire

From the repository root, use a new temporary directory on Linux x86-64 with Python 3.12, Node 24, OpenSSL 3.5, libsodium and libseccomp. The system Chromium executable and default Playwright download were unavailable. This run used the pinned headless browser below. Each run creates fresh public IDs. This compact record omits the original seals. Authenticate the pin independently for evidence received from anyone else.

Depuis la racine du dépôt, utiliser un nouveau répertoire temporaire sous Linux x86-64 avec les dépendances ci-dessus. Le navigateur système et le téléchargement Playwright par défaut étaient indisponibles. L’essai utilise le navigateur sans interface graphique ci-dessous. Les identifiants changent à chaque essai. Ce relevé ne comprend pas les certificats d’origine. Pour toute preuve reçue d’un tiers, authentifier l’empreinte par une voie indépendante.

```bash
set -euo pipefail
CHECK="$PWD/research/parity/participant/replay.py"
RUN="$(mktemp -d)"
git archive e7dff542e8914a838584ff612ef77c0d77f77ae0 | tar -x -C "$RUN"
cd "$RUN"
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r sovereign_compute/prague-requirements.txt playwright==1.62.0
npm ci --prefix qualification/prague/developer --ignore-scripts --no-audit --no-fund
ln -s ../developer/node_modules qualification/prague/participants/node_modules
mkdir .browser
npm install --prefix .browser --ignore-scripts --no-audit --no-fund @sparticuz/chromium@158.0.1
node --input-type=module - <<'NODE'
import fs from 'node:fs'
import {brotliDecompressSync} from 'node:zlib'
const bytes=fs.readFileSync('.browser/node_modules/@sparticuz/chromium/bin/chromium.br')
fs.writeFileSync('.browser/chromium',brotliDecompressSync(bytes),{mode:0o700})
NODE
echo '78af8b346e62fd075f14f898754c867a217302095cac0efb5560f9307aff3121  .browser/chromium' | sha256sum -c -
export CHROMIUM="$PWD/.browser/chromium"
P=qualification.prague.participants
python -m unittest "$P.test_client"
E="$(mktemp -d)"
python -m "$P.run" "$E"
PIN="$(sha256sum "$E/pin.json" | cut -d ' ' -f1)"
python -m "$P.verify" "$E" "$PIN"
PYTHONPATH=. python "$CHECK" "$E" "$PIN"
if PYTHONPATH=. python "$CHECK" "$E" "$(printf '%064d' 0)" 2> "$RUN/wrong-pin.log"
then
    exit 1
fi
grep -F "unexpected head fingerprint" "$RUN/wrong-pin.log"
python -m "$P.recovery" "$E" "$PIN"
python -m "$P.archive"
```
