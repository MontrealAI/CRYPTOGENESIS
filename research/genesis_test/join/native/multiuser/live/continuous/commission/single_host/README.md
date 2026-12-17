# SOVEREIGN Ω ∞ · Private single-host preview

[Operating scope accepted](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7793802711) · [Published Debian inputs](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/join1-demo-test-v0.1.0-pre.1) · [Evidence](RESULTS.md) · [Guest procedure](GUEST.md)

**One host. Valueless TEST. Private qualification only.** The operator controls the Ubuntu machine and keeps exclusive custody of the Debian guest. Losing this host stops finality. These scripts never publish a URL, configure public transit, enroll validators on another network or change Pages. The separate [archive trial](../archive_trial/README.md), operational NODE release and [independent continuity challenge](../quorum/challenge/README.md) remain open.

**Un seul hôte. TEST sans valeur. Qualification privée seulement.** La panne de cet ordinateur suspend la certification. Conservez le logiciel NODE existant, ses données et les anciennes salles. Ne partagez ni la machine virtuelle, ni ses journaux, ni les données de récupération. L’accès public exige une approbation distincte de la voie HTTPS et la réussite des essais sur la machine retenue.

## Start with the Ubuntu check

Use a reviewed checkout of this TEST change. Run the read-only script on the existing **host** against the directory that will hold the guest disk. It reads OS, CPU, memory, filesystem and time-service status. No installation, signer reads, endpoint queries or machine identifiers. A failed automatic screen exits 2. It cannot determine encryption, backups, independent custody, power policy or billing.

~~~bash
cd research/genesis_test/join/native/multiuser/live/continuous/commission/single_host
python3 -I -B preflight.py host "$HOME"
~~~

Use the actual VM storage directory instead of the home directory if different. Leave mesh1 and all pre-existing VMs intact. Reserve a fresh Debian 13 amd64 systemd guest. The starting allocation is 4 vCPUs, 8 GiB RAM and at least 12 GiB encrypted persistent storage with 8 GiB free after installation. Budget separate build space and measure peak load, guest growth, backups and free space before accepting capacity. The 4 vCPUs and 12 GiB are planning figures. The guest must boot without interactive repair, keep time synchronized and avoid host sleep during operation. Configure local power and guest shutdown so the signer drains before the VM exits. Never enable automatic restoration of signing snapshots.

## Reproduce the exact private build

Use an ordinary account on a clean build machine. The tested builder uses Python 3.12.16 with zlib 1.4, Git, tar, gzip, unzip, Bash and sha256sum. Set ASSETS to a dedicated folder containing the five unchanged published files. The checksum file is pinned in [preflight.py](preflight.py). Authenticate its reference independently. This is a source test, with no signed add-on or release attached.

~~~bash
set -eu
umask 077
ASSETS="$HOME/TEST-downloads"
mkdir "$ASSETS"
base=https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/join1-demo-test-v0.1.0-pre.1
for file in SHA256SUMS Private-Linux-amd64.tar.gz Proof-Mirror-amd64.tar.gz Website.zip START-HERE.md
do
  curl --fail --location --proto '=https' --output "$ASSETS/$file" "$base/$file"
done
python3 -I -B preflight.py assets "$ASSETS"
BUILD="$HOME/TEST-build"
STAGE="$HOME/TEST-relay"
bash prepare.sh "$ASSETS" "$BUILD"
python3 -I -B stage.py "$BUILD" "$STAGE"
(cd "$STAGE" && sha256sum --quiet -c INVENTORY && sha256sum INVENTORY)
~~~

The build uses a fresh export of the checked-out commit. The base web inputs come from the authenticated Website ZIP. The phone2 base script is reconstructed and checked against its original manifest before the existing transformation is reapplied. The build verifies the #205 integration, FRONTS and Passage inventories. The stage contains only the relay and browser inputs. Keep it separate from any signing, proof or recovery directories.

## Optional reproducible software qualification

On an **empty disposable** Debian guest, use Python 3.12.16 with aiohttp 3.14.5, cryptography 50.0.0 and Playwright 1.62.0 plus the Debian dependencies in [GUEST.md](GUEST.md). Leave loopback ports 8765, 8871 and 8872 free. The browser uses the published Chromium. Never pass an existing service directory. Keep the new scratch directory private. This creates a distinct local fixture, uses three active TEST seats and stops them. It cannot resume or commission an operational history.

~~~bash
python3 -B -m unittest -v test_preview
python3 -I -B -u trial.py --fresh-lab "$BUILD/private" "$BUILD/fronts" \
  "$BUILD/builds/candidate/web" "$HOME/TEST-rehearsal"
python3 -I -B check_stage.py "$BUILD/private" "$STAGE" "$HOME/TEST-rehearsal/spool/out"
~~~

## What still keeps public access closed

1. **Installed evidence.** Prove the real guest's fencing, load, preflight records, host uptime and guest autostart. Observe the encrypted import, prior receipt, a second payment and a same-chain return the next day without manual startup. Exercise concurrent EN/FR phone and desktop use on the exact approved route. A mobile viewport is insufficient.
2. **Pages integration.** The selected browser checks its current origin against signed gateway and proof origins and submits to that same origin. It expects root paths, two distinct bootstrap origins and a current signed directory. Pages is the intended public entry. Preserve all existing content. A prominent bilingual link into an approved dedicated application origin is the simplest integration. Hosting the wallet directly under the Pages project path would require a separately reviewed path and cross-origin adapter. Never publish localhost links or forward the Debian listener directly.
3. **Costs and admission.** The laboratory ceiling is 12 total blocks, including activation. It survives a relay restart by counting the current feed. Local queues, time windows and an index quota cannot enforce the provider bill or prevent identity farming. The measured fixture starts the sponsor at 9,799 TEST. A grant consumes 100 plus 14. Even spending that entire opening balance on grants allows only 85 grants without returns. Before opening, approve the actual faucet budget and replenishment or exhaustion behavior, independent limits on connections, request size, traffic, storage, backups and overages, and a tested fail-closed C$0 cutoff. Preserve receipts on pause. No automatic mint or reset.
4. **Approval.** The Founder must separately approve the HTTPS route, responsible operator and no-overage terms. No public access until the exact deployment passes. One-host qualification never substitutes for the independent-network decision, protected founding actions or authorization to share proofs.
