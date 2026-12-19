# BROWSER GENESIS · native validator handoff / Relève des validateurs natifs

**Valueless private TEST. Single host. No operational authority or public service.**
**Essai privé sans valeur. Un seul hôte. Aucun service public.**

This extends the separate experimental ledger in PR #241. It exercises the existing
SOVEREIGN native round protocol and wire encodings through the pinned Pyodide
worker. Four separate Chromium contexts generate disposable validator keys.
Only those workers can certify the first payment. Then four new native processes
generate their own keys, prove possession and replace the browser seats one at a
time through certified governance transactions. No validator key or journal is
copied. The browser wallet remains in use for governance and signing the second
payment intent until it too closes; it does not certify payments. After that
second payment the four native processes stop, reopen their exact separate
private stores and reject stale recovery or duplicate signer custody. Four
fresh processes then certify a third payment at height 7 on the same chain.

The harness relays public round messages out of band for this test. It is not
evidence of validator traffic over libp2p, browser-to-browser WebRTC or physical
independence. The browser fixture's governor and witness keys are temporary and
share its trust domain. The native peers are experimental, not a desktop
installer or a crash-resistant validator deployment. The ephemeral test PEMs
use the repo-native mode-0600 wallet format in isolated temporary directories;
this is not operational key-storage qualification. No keys are exported. Neither the installed chain,
existing wallet, founder custody nor any public origin is touched.

## Run / Exécuter

Use the branch's exact JOIN dependency locks. Prepare the pinned Pyodide,
dual-PQ JS bundle and core archive using the existing
[Browser TEST build](../../../genesis_test/join/native/README.md), sections
“Fixed target” and “Reproduce,” in a disposable checkout. The test uses the
existing Playwright runtime, Chromium and native OpenSSL 3.5 with ML-DSA-65
and SLH-DSA-SHA2-128f. Browser input is served on a temporary loopback-only
static origin, not through a signing API. Use a new private evidence directory.
Run the commands below from the repository root; quote any path with spaces.

```sh
root=$PWD
demo="$root/research/node-app/browser-genesis/native-handoff"
result=$(mktemp -d)
python3 -B "$demo/native_handoff.py" --source "$root" --receipt "$result/native.json"

# Read these from the trusted local experiment once and retain them independently.
# In a detached verification, supply the independently retained values instead.
pin=$(sha256sum "$result/native.json" | cut -d' ' -f1)
chain=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["history"]["chain"])' "$result/native.json")
python3 -B "$demo/check_native.py" "$result/native.json" --source "$root" --sha256 "$pin" --chain "$chain" > "$result/original-audit.json"

# Prepare pinned upstream sources in advance; the trial itself requires no Internet.
# Use the exact JOIN dependency directory. Do not commit node_modules or .vendor.
ln -s "$root/research/genesis_test/join/node_modules" "$demo/transport/node_modules"
node --no-warnings "$demo/transport/prepare.mjs" --retrieve-pinned
node --no-warnings "$demo/transport/trial.mjs" "$result/native.json" "$result/transport" "$chain"
cmp "$result/native.json" "$result/transport/retrieved.bin"
python3 -B "$demo/check_native.py" "$result/transport/retrieved.bin" --source "$root" --sha256 "$pin" --chain "$chain" > "$result/recovered-audit.json"
cmp "$result/original-audit.json" "$result/recovered-audit.json"
```

**English:** The three native payments are separate from the four governance blocks.
The final two payments must be certified only by the four replacement seats
(or their threshold subset); all browser signing contexts are closed. A new
browser process then replays the history through a replacement static origin.
The signer-free native verifier separately compares its full replay to the
browser replay. The transport experiment pins only the public export in Helia,
stops the original mirror, and redelivers the exact export through a replacement
Circuit Relay v2. GossipSub is a signed transport hint, not finality.

**Français :** Les deux paiements natifs sont séparés par quatre blocs de
gouvernance. Les nouveaux validateurs utilisent leurs propres clés, sans copie
des journaux ni des clés du navigateur. Un nouveau navigateur vérifie les sept
blocs; le vérificateur natif répète la vérification sans clés. Helia préserve et
redistribue l'archive publique, mais ne certifie aucun paiement.

## Still open / À qualifier

Sustained real-network operation; distinct physical machines; browser WebRTC
and cellular Safari; the signed operational NODE installer; unclean recovery during a vote and independent operator reboot; and live consensus transport over libp2p.
The circuit-relay recovery in this experiment transports verified historical
proofs, not live votes. No claim of public launch or independent hosting.

[Field and continuity acceptance / Réception terrain et continuité](FIELD-AND-CONTINUITY.md)

[EVIDENCE.json](EVIDENCE.json) describes the original six-block parent run at
`6792a8d`. [EVIDENCE-RESTART.json](EVIDENCE-RESTART.json) describes the new
seven-block run. Replay either archive with its matching version.

## Pending across restart / Paiement en attente après redémarrage

Run `python research/node-app/browser-genesis/native-handoff/pending_control.py`
from the checkout root on Linux with the native dependencies. This independent
control starts four native processes at a disposable Genesis. Only two remain
online for four exchanges. Both must stop without a decision. Four new processes
must find the original envelope on exactly those two disks. Retrying it must
yield two duplicates and two new admissions with one ID. The control checks
one certified inclusion, matching tips and four drained queues.

The browser trial now applies the two-seat pause after block 6. Its evidence
records the recovered admission ID for comparison with the block 7 envelope.
Only the harness observes process and queue behavior. Replay independently
checks the signed history. Neither proves crash recovery or host independence.

Le contrôle natif utilise un réseau jetable. Deux validateurs sur quatre
conservent le paiement sans le finaliser. Après redémarrage, les quatre
processus doivent retrouver le même identifiant, certifier un seul paiement
et vider les files. L’essai navigateur applique cette pause après le bloc 6.
Aucune intervention sur le réseau installé. Aucun accès public.
