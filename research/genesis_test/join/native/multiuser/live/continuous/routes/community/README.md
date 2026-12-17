# SOVEREIGN Ω ∞ · Private payments candidate

**HOLD.** No public endpoint or signing role. [Placement requirements](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7779169929) · [Debian baseline](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/join1-demo-test-v0.1.0-pre.1) · [Browser roles](../README.md)

**Essai privé sans valeur monétaire.** Aucune ouverture publique. La liste signée indique où trouver les preuves. Le portefeuille vérifie les certificats et les reçus. En pause, le dernier bloc vérifié reste visible et le solde courant est masqué. Une demande en attente conserve son identifiant. Si une autre attribution a consommé le même numéro du commanditaire, vérifiez que la première demande est écartée avant d’en créer une nouvelle. Les mandats publics, la gouvernance et la reconnaissance restent désactivés.

## Build and replay without any deployment

From live/continuous, use the pinned base assets in [live](../../..), Python 3.12.16, Wasmtime 51.0.0, aiohttp 3.14.5, cryptography 50.0.0, Playwright 1.62.0 and the matching Chromium executable. Tests used Linux amd64 and Chromium 158.0.8127.0 with binary SHA-256 `78af8b346e62fd075f14f898754c867a217302095cac0efb5560f9307aff3121`. The two archive inputs are the public h13 and h96 folders and companion JSON files in [mesh1](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/join1-tools-test-20261216.1). The field1 copy preserves these files. No address or wallet input is needed.

~~~sh
set -eu
umask 077
: "${CHROMIUM:?Absolute executable path}" "${ARCHIVES:?Absolute extracted archive directory}"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/routes:$PWD/..:$PWD/../..:$PWD/../../../web:$(git rev-parse --show-toplevel)"
D=$(mktemp -d)
python ../standing/assemble.py "$D/kit"
python assemble_work.py "$D/kit" "$D/work"
python routes/build.py "$D/work/client" "$D/site" > "$D/base.json"
cd routes/community
python build.py "$D/site" "$D/payments" > "$D/app.json"
cmp evidence/app.json "$D/app.json"
python build.py verify "$D/payments" f802c41a321f5cd5aae8837ebf0e62ada9e67e9805ea4e07c44cbf2feab004a5
python readback.py
python browser.py "$D/payments" "$ARCHIVES" h13 h96
python wallet_test.py "$D/payments" "$ARCHIVES" h13 h96
python viewer_test.py "$D/payments"
~~~

The app inventory covers all 30 files, with no active descriptor. Keep the pin and trusted verifier outside the serving site. An operator can verify the staged bytes before adding trust.json. The client checks that descriptor against the link digest and validates signed route versions and native ancestry. This still requires independent authentication of the executing app on a fresh device. An HTTPS page can replace its own verifier. No origin, release or trust root was provisioned here.

**Optional synthetic tests** use new disposable fixture keys in isolated browser contexts with intercepted requests. Never use these commands for installation or recovery. Keep the laboratory outside all web roots.

~~~sh
python jobs_test.py "$D/job-case" "$D/kit"
python overlap.py "$D/payment-case" "$D/kit" "$D/payments"
~~~

## Evidence boundaries

- [App manifest](evidence/app.json) · [Browser results](evidence/browser.jsonl) · [Viewer](evidence/viewer.json). The tip and account are derived by native streaming replay. Each extension checks the retained prefix and streams one triple at a time. Only a valid matching witness permits current status. A cold restart replays from the beginning. Warm catch-up timings include intercepted reads on a shared machine. Event metadata still grows and the trial stops above 512 blocks. No capacity or mobile conclusion follows.
- [Payment history](evidence/overlap.json) · [Public objects](evidence/overlap.json.xz). Two wallets race for one sponsor nonce. Exactly one original request can win. After proving that nonce spent and the second account absent, the losing wallet retains its superseded request ID and requires a new Get TEST action. Payment retries keep the original signed envelope. Playwright controls the single-slot response and dropped acknowledgment. The existing laboratory runs native voting. Real gateway concurrency, wallet recovery across physical devices and independent quorum loss remain open.
- [Jobs](evidence/jobs.json) · [Public objects](evidence/jobs.json.xz). The private fixture uses a different TEST chain. Escrow survives replacement and Commerce activation. The expired Job refunds independently of the settled Job. Native replay checks accounting, votes, receipts and fresh-nonce refusal. The incoming seat was installed in the fixture. The recorded certificates do not establish a counted vote by that seat. The participant build exposes no Job, governance or validator command.
- [Synthetic LEGACY](https://github.com/MontrealAI/CRYPTOGENESIS/pull/204) at `50544035a96c7fbf922aba4c979c1c7555290e68` · [Keyless audit](evidence/legacy.txt). The archived challenge is checked at its recorded time. This candidate permits historical reads for the exact h96 and LEGACY pre-registry anchors. Neither can activate writes. No real entitlements or physical portal-off recovery.
- The Debian build at `6148808897128d703144285a454a35f3af4f4765` remains a separate co-located private service. No installed bridge to it was used here. The #200 input was `8d504a7e979a0c054652c88bcddf7a2ddbc56204`. The web parent manifest was `fd2af96284cb27fa888d6cb5aa7851a2bbd0acf570996217a9f61a7ee1c036b9`. No compatibility with a live deployment follows from those pins.
- No automatic Next Day pass, public Job opening, production enrollment, protected release decision or Financial Genesis authority. Network testing requires independently accepted infrastructure, surviving authoritative journals, trusted fresh access and witnesses in #184.

## Reproduction notes

The automatic poll in viewer_test.py follows a simulated foreground event and a signed route replacement. Both test origins refer to a single intercepted archive. The projected quorum is two. This tests historical access and a disabled Join button. It cannot demonstrate validator outage, direct peering or independent provider retention.

A first LEGACY browser test failed to retrieve its proof because the HTTP test callback took an extra positional parameter. Separating the Playwright callback from the explicit provider selection fixed the harness. The audit also requires the recognition module from #204. The final run included it. Both archives replayed in a new directory with [these results](evidence/readback.txt). Use a separate checkout of #204 for the external four-block input. Load its mesh/legacy and mesh modules ahead of the above PYTHONPATH, provide the verified mesh dependencies, and run its audit.py on the accompanying evidence directory. To replay in the browser use proofs.retain on that history in a new directory, save the returned public anchor as the sibling JSON, then pass the parent and directory name to browser.py.

Only the web tree is the participant candidate. The laboratory inventory digest using build.inventory is `bec05dc23c757dad568f7dce838163ac6cc56dd7ec90b2737136a4a9c9c801ff`. Fixtures use the base laboratory before the participant changes. They are never part of startup. A correct independent record of the existing chain and exclusive custody must precede any operating change. Keep the failed Ubuntu disk offline.
