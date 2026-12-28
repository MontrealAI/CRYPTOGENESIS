# SOVEREIGN Ω · Participants · TEST

[Français](#parcours-en-français) · [Wire format](participant.json) · [Wallet and RPC tools](../developer/README.md)

This is a disposable qualification lab on the native Prague profile. A participant is identified by its authorized keys. Biological identity, sentience and legal status have no role in authorization. Successful execution confers no legal or financial rights.

## Run both paths

Use Linux x86-64, Python 3.12, Node 24, OpenSSL 3.5, libsodium, libseccomp and Chromium. From a clean checkout, use a fresh Python environment. The script below creates new local keys and public evidence. It has no field network input. Point CHROMIUM to an existing browser binary or use the matching Playwright Chromium installation.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r sovereign_compute/prague-requirements.txt playwright==1.62.0
D=qualification/prague/developer
P=qualification/prague/participants
npm ci --prefix "$D" --ignore-scripts --no-audit --no-fund
ln -s ../developer/node_modules "$P/node_modules"
python -m unittest qualification.prague.participants.test_client
E=$(mktemp -d)
python -m qualification.prague.participants.run "$E"
sha256sum "$E/pin.json"
```

Record the digest separately and authenticate it before relying on evidence from another machine. Give a verifier the public directory and supply the trusted digest as PIN. Never derive trust from a digest inside an untrusted archive.

```bash
python -m qualification.prague.participants.verify "$E" "$PIN"
python -m qualification.prague.participants.recovery "$E" "$PIN"
```

The first command reconstructs every native head from the origin, checks both signature families, the exact call sequence, policy transitions, receipt proofs, credits, fees, rollbacks and final register. The second replays a historical packet against two successive loopback admission servers with the same durable queue. It simulates a lost response after admission and retries across a wallet restart. Neither command needs signing keys.

## Browser path

Open the local WALLET on the selected TEST profile. In Vault, create a wallet or restore the encrypted backup. Check the account and network before funding. For an existing account select its name in Overview. Use Send for a payment, or import the Compute proposal for contract review. Check the exact recipient, bytecode, argument bytes, value, expiry and maximum fee against a source you trust. Sign, assemble and retain the transaction ID. In Activity, verify the ID against locally certified history. Check the execution receipt too, since a reverted operation can still be finalized.

The automated run restores a funded disposable owner via the French forms, imports a reviewed deployment request, signs and assembles it in Chromium, then includes it in a local certified block. Later it checks the incoming transfer in the English wallet. Other owner steps use the same WalletApplication programmatically. The fixture provides the funding and block producers. There is no public faucet in this lab.

## Agent path

Run the command above for a complete two-agent example. See [run.py](run.py) for owner setup, human-to-agent funding and agent-to-agent payment. The caller may supply only a request. An isolated signer must own the encrypted vault, passphrase, approved chain, actor, escrow address, runtime commitment, fee ceiling and private database. Never supply these to the model. Do not expose the local Python objects as a public signing endpoint.

```js
import {request} from './participant.mjs'
const payment = request(1n, 0n, 7n)
// For a permitted call, supply ethers Interface.encodeFunctionData output as argument four.
```

```python
from qualification.prague.participants.sdk import parse, reconcile
order = parse({"schema":"sovereign.test.participant.v1", "revision":"1",
               "ticket":"0", "amount":"7", "data":""})
packet = signer.reserve(order, unlock)  # trusted service only
# After certification, verify against independently authenticated native history.
receipt = reconcile(history, chain_id, transaction_id)
```

The optional discover function iterates operator-provided origins through WalletNetwork.sync with an independently configured profile pin and chain. Supply a dedicated TEST network store. Use deliver only with a configured WalletApplication and authorized endpoint. It stages the exact envelope before submission. A report or timeout is never finality. Reconcile by ID before repeating a request. Use the wallet outbox for transport retries. Require complete verified history for fee reconciliation. A missing record from an incomplete archive cannot establish expiry.

## Scope and change

- Deploy one Mandate per delegate. The constructor binds the native owner and delegate. The owner deposits only the approved TEST. The delegate pays its own outer fees. No allowance to the owner's account is created.
- An owner calls replace with the previous revision and a complete rule. A rule chooses one payment recipient, one target with exact runtime and calldata hashes, or one creation input hash. Heights are inclusive. Unit, remaining value, call count and forwarded gas are explicit. Each replacement installs a fresh allowance against current escrow funds. Account for settled spending before renewing. Never treat arbitrary token calls, proxy upgrades or downstream effects as covered by a native TEST amount cap.
- The signer checks permits against certified state, simulates via the native wallet, then journals one signed packet per actor and next height inside a SQLite write transaction. Each packet lasts one height. Concurrent retries obtain the same packet. Other intents wait. The contract checks revision and ticket, reserves the amount and call before dispatch, and rolls back on failure. A reverted native call still costs its caller the native fee.
- Owner stop invalidates all outstanding requests when ordered on chain. It cannot undo a preceding settlement. Reclaim after stop to retire the escrow. A new delegate or different policy engine requires an explicitly approved replacement. No agent can rotate itself or authorize a successor. Protocol upgrades remain under existing constitutional governance.
- The SQLite lock covers one private local database. It does not fence cloned keys or separate hosts. Preserve the journal with the vault. Never start a second signer against an old copy. The outer fee ceiling is local to that signer. Settlement enforces escrow limits and native account balances. This profile does not implement general token accounting, arbitrary redelegation, or a protocol-wide agent classification.

## Parcours en français

Utilisez les commandes ci-dessus sur une machine de test. Le programme crée trois identités temporaires et conserve uniquement les preuves publiques dans le dossier de sortie. Conservez séparément l’empreinte de pin.json. Vérifiez-la par une source indépendante avant la relecture.

**Dans WALLET**, créez un portefeuille ou restaurez la sauvegarde chiffrée. Vérifiez le réseau et le compte. Dans cet essai, les comptes reçoivent leur solde à la création de la chaîne. Pour payer, choisissez Envoyer. Pour déployer un contrat, importez la demande, vérifiez le code, le destinataire, les paramètres, le montant, la durée et les frais, puis signez et assemblez. Dans Activité, vérifiez l’identifiant et le résultat d’exécution. Une opération annulée peut être certifiée et entraîner des frais.

**Pour un agent**, transmettez uniquement la demande JSON au service de signature isolé. Le propriétaire finance un contrat distinct par délégataire. Il fixe l’opération, la cible, les données, les blocs de validité, le montant cumulé, le plafond par opération, le nombre d’appels et le gaz. La commande replace renouvelle explicitement le budget. La commande stop invalide les demandes en attente dès sa certification. Utilisez reclaim pour récupérer le solde. Une nouvelle délégation exige l’accord du propriétaire.

Après une interruption, restaurez le coffre et son journal privé ensemble. Consultez le reçu avant toute nouvelle tentative. Conservez une seule instance de signature. Le verrou local ne protège pas contre la duplication sur une autre machine. Les essais utilisent un seul opérateur. Ils ne démontrent ni la garde indépendante, ni la disponibilité publique le lendemain, ni un droit financier.

## Historical verification / Vérification historique

Run `python -m qualification.prague.participants.archive` for an eviction regression. After 32 newer executions, reconcile uses RetainedHistory to replay public seals through the original certified block and returns its proof_height and root. Authenticate that root at the specified height. The current observer stays at its latest head. A checkpoint-only client without the original seals must obtain the archive (ARCHIVE_REQUIRED). Never interpret missing history as permission to resubmit.

Après 32 exécutions supplémentaires, la relecture retrouve la racine du bloc d’inclusion sans faire reculer le portefeuille. Vérifiez la preuve à la hauteur indiquée. Si les archives manquent, récupérez-les avant de décider du sort de l’opération.
