# GENESIS CONTROL Ω · Private local TEST strategic desktop launcher

**Research only.** The separate strategic alternative is unadopted; neither an actual allocation nor a recipient's rights are established. No production activation, automatic submission, server, RPC, browser signing or ordinary-wallet changes. The launcher does not replace constitutional adoption or the exact native multi-role approval rules. It relies on the previously qualified exact v2 candidate and unchanged protected local review/signing source from the prior public researcher package.

## Founder-local operation

An operator supplies the owner with an independently authenticated *local* case manifest and all exact evidence files under a private directory. It contains paths, not secrets. The signer independently compares the native review, source pins, exact Genesis or certified head and current authority before custody. The action remains locally detached; no transaction is submitted.

Start from a trusted local interactive terminal with Python/Tk installed and the exact candidate source:

```bash
python -m qualification.strategic_control_desktop --interactive --lang en
# Français : --interactive --lang fr
```

Choose the private case, sign or assemble, then the enrolled role and its matching encrypted TEST vault file (or previously collected detached role responses). Choose a **new file inside an owner-only directory**. The graphical screen displays exact native packet, commitment, transcript hash and role/purpose. Inspect it privately. A single explicit review checkbox enables only the local protected operation; cancel or close does nothing. For signing, the existing local signer prompts in the terminal for the local TEST vault passphrase. The browser never sees the vault or password; no server receives them. The detached output is independently verified after writing. The native graphical display is a new review candidate; actual native Tk interaction remains HOLD until exercised on an appropriate local display.

A direct single-case launcher is also available:

```bash
python -m qualification.strategic_control_desktop --case /private/case.json --lang en \
  --action sign --role ENROLLED-TEST-ROLE --purpose EXACT-ROLE-PURPOSE \
  --vault /private/test-vault --name EXACT-VAULT-NAME --output /private/response.json
```

Use assembly only for independently obtained detached responses with exact review context:
`--action assemble --responses /private/responses.json --output /private/package.json`.
Both paths recheck after graphical confirmation through the existing protected signer; no arbitrary shell command, key export or output overwrite is permitted.

### No native display? Portable read-only graphical review

```bash
python -m qualification.strategic_control_desktop --case /private/case.json --lang en \
  --action card --output /private/review-en.html
```

Open that local owner-only HTML file only in a trusted offline browser, not by uploading/sharing it. It is a read-only review card, not a signing or authorization button. There are no scripts, form actions or remote dependencies. Close a private review when finished. For actual approval the existing protected local signer is still required. Native GUI failure is a HOLD and does not silently fall back to signing.

### Lost confirmation or readback

Do **not** retry if an output file may exist. Read back and independently verify the existing detached response or assembled package with the original exact case and separate response set:

```bash
python -m qualification.strategic_control_desktop --case /private/case.json --lang en \
  --action readback --readback-kind assemble --responses /private/responses.json \
  --output /private/package.json --receipt-card /private/readback-en.html
```

For a detached role response use `--readback-kind sign --role ... --purpose ...` instead of responses. Readback never unlocks the vault, signs, modifies the original output or submits. Receipt card is a local verification record, **not** blockchain finality. It displays the exact approval commitment and canonical output SHA-256. If a readback-only operation fails, preserve existing files and reconcile against the exact original case. Existing signed packages do not acquire legal authority or production effects through this tool.

### Generic case manifest

All values below are placeholders. Paths are absolute, local and no symlinks. Keep the manifest directory and all outputs mode 0700. The case manifest does not include custody selections, passphrases, credentials, output actions or arbitrary commands.

```json
{
  "schema":"sovereign.private-local-strategic-test-launcher.v1",
  "mode":"later",
  "review":"/private/review.json",
  "draft":"/private/draft.json",
  "genesis":"/private/test-genesis.json",
  "source_pins":"/private/source-pins.json",
  "terms":"/private/terms.json",
  "head":"/private/independent-head.json",
  "seals":"/private/seals"
}
```

Opening requires mode `opening`, `roles` and independently authenticated `genesis_sha256` instead of head/seals. The existing protected/native rules still reject altered, stale, unauthorized and unqualified input. Only the valueless TEST research profile is admitted.

## Français — utilisation privée

Cette interface locale de recherche TEST ne crée aucun droit, aucune émission réelle ni aucune obligation. L’alternative stratégique demeure non adoptée. Démarrez depuis un terminal local de confiance avec `--interactive --lang fr`. Choisissez le dossier, la signature ou l’assemblage, le rôle inscrit et le fichier du coffre TEST correspondant (ou les réponses déjà collectées). La fenêtre présente la demande native complète, le rôle, la finalité et les engagements cryptographiques. Une confirmation explicite permet uniquement l’action locale protégée. La phrase secrète demeure dans le terminal du signataire natif; elle n’est jamais transmise au navigateur. Aucun envoi à la chaîne.

Sans interface graphique native, choisissez `--action card --lang fr` pour générer une fiche privée en lecture seule, à ouvrir dans un navigateur local de confiance et hors ligne; elle ne peut signer ni soumettre. Pour une confirmation perdue, utilisez uniquement `--action readback` sur la sortie détachée existante. Ne pas répéter une signature en présence d’une sortie non réconciliée. La fiche de relecture n’est pas une preuve de finalité. La garde réelle, l’interface graphique native sur appareil physique, l’autorité constitutionnelle et la mise en production demeurent à qualifier.

## Reproduce the isolated qualification

The native test harness uses newly generated, disposable encrypted TEST role vaults and the same exact v2 candidate. It deliberately preserves the inherited native refusal controls. Set `CHROMIUM_BIN` to independently authenticated Chromium, with Playwright Python installed:

```bash
PYTHONPATH=/path/to/exact-v2-candidate CHROMIUM_BIN=/path/to/chromium \
  python -B test-desktop.py
PYTHONPATH=/path/to/exact-v2-candidate python -B test-gui-failclosed.py
```

The fail-closed test removes the display environment and uses an actual pseudo-TTY. This confirms safe refusal rather than a fallback signer. The browser test uses actual local HTML files with an independently verified native review and a verified detached-output card, checks EN/FR, mobile width, zero network calls and no form/script/button, and the native test uses the existing actual protected signer with a generated disposable passphrase entered via a pseudo-TTY. A physical GUI display, physical touchscreen accessibility, independent operators and genuine production authority remain separate HOLDs. No real owner action is represented.
