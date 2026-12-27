# Chromium process checks for the TEST wallet

Run from the repository root on Linux with the browser wallet workflow dependencies. Set `D` to `research/genesis_test/constitutional_testnet`. Keep proof and gate outputs outside the checkout.

```sh
set -eu
D=research/genesis_test/constitutional_testnet
R=$(mktemp -d)
python -B "$D/test_browser_gate.py"
python -B "$D/browser_gate.py" --output "$R/offline"
```

The standalone check uses a synthetic local file, no wallet or peers, and four offline contexts. Each context must see its own language, local storage and IndexedDB journal. Tabs sharing a relay context must retain that journal across closure and reopening. The test closes the first context while another is active and closes Chromium with three contexts remaining. A clean preflight only qualifies this control.

For the full journey, supply the already built wallet and relay directory in `release` and the reviewed commit in `EXPECTED_SOURCE`. The wrapper runs the preflight before invoking the unchanged browser driver. Use Playwright's installed Chromium by default. To select a local binary insert `--chromium /absolute/path` before the separator. Avoid single-process Chromium for these checks. Keep process isolation and require normal termination.

```sh
short=$(printf %.12s "$EXPECTED_SOURCE")
for setup in portable bound; do
  proof="$R/$setup"
  flag=--interruption
  replay=--interruption
  if [ "$setup" = bound ]; then
    flag=--bind-profile
    replay=
  fi
  python -B "$D/browser_gate.py" --output "$proof-gate" -- \
    --wallet "$release/SOVEREIGN-WALLET-$short-browser.html" \
    --relay "$release/SOVEREIGN-WALLET-$short-browser-relay.html" \
    --source "$EXPECTED_SOURCE" --output "$proof-receipt.json" --public-evidence "$proof" "$flag"
  python -B -m qualification.check_browser_recovery "$proof" "$proof-receipt.json" \
    --source "$EXPECTED_SOURCE" $replay > "$proof-replay.json"
done
```

Each stage requires Python success and one complete Playwright browser lifecycle with matching process IDs, normal shutdown, exit code zero and no signal. The wrapper enables Playwright diagnostics only in its child. It retains the lifecycle, selected failure markers and a digest of standard error. Raw wallet logs may contain disposable recovery material and are excluded. A missing exit record, an unexpected lifecycle format, a second browser or a recorded crash fails the check. This parser targets the workflow's Playwright 1.62.0 format. Review any format changes before accepting another version. These checks cover the observed browser process and reported faults, without claiming an operating-system audit of every subprocess.

Require successful commands throughout, including the fresh native replay of both histories. Treat partial outputs as diagnosis only. These synthetic and loopback TEST checks establish no operational custody or public release approval.

## Contrôle en français

Depuis la racine du dépôt, utilisez les commandes ci-dessus. Le contrôle hors ligne vérifie les langues et l’isolement du stockage de quatre contextes, puis la fermeture du navigateur. Les onglets du relais doivent retrouver le même journal après leur réouverture. Le processus Python et Chromium doivent tous deux se terminer normalement. Un signal, une fermeture non documentée ou une erreur invalide l’essai.

Conservez les rapports des deux parcours et exigez la réussite de chaque relecture native. Les journaux bruts peuvent contenir des données de récupération temporaires. Évitez de les publier. Ces essais TEST ne confèrent aucune autorisation opérationnelle.

## An interrupted TEST registration / Inscription TEST interrompue

The TEST relay checks the local file before dispatch. Once completion starts,
the button closes. If the reply is missing or malformed, registration may
already be recorded. Keep the original card, signed grant, wallet and local
store. Do not submit again or request another offer. The offer endpoint can
return a receipt **or resubmit a retained envelope**.

Use **Verify and download proofs** with the original account and trusted
gateway. This reads a witnessed account proof with GET. Check the original
account ID, chain, policy, balance and verified height. A balance is not
a transaction receipt. Verify the original transaction ID separately when
available. A missing proof or receipt does not clear a hold. Preserve the
original request for operator reconciliation.

Le relais TEST vérifie le fichier local avant l’envoi. Le bouton se ferme
au début de la transmission. Si la réponse manque ou est illisible,
l’inscription a pu être enregistrée. Conservez la fiche, l’autorisation
signée, le portefeuille et son dossier local. Ne soumettez rien de nouveau
et ne demandez pas une autre offre. La demande d’offre peut renvoyer
une enveloppe déjà signée.

Utilisez **Vérifier et télécharger les preuves** avec le compte et la
passerelle de confiance d’origine. Cette lecture par GET vérifie une preuve
de compte attestée. Contrôlez le compte, le réseau, la politique, le solde
et la hauteur. Vérifiez séparément l’identifiant de la transaction initiale
dès qu’il est disponible. Un solde ne constitue pas un reçu. Une preuve
manquante ne lève pas le blocage. Conservez la demande pour rapprochement.
