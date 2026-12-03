# Validator operator guide

<a id="release"></a>

## Historical example from 3 December 2026 · authenticate and install RC.5

From an empty working directory on Linux, use a trusted GitHub CLI with attestation support, curl, sha256sum, Python 3.12+ with venv, OpenSSL 3.5+ with the required provider, and libsodium. These commands authenticate a published testnet reference and install only into your working directory. Obtain the release and manifest pins through your organization’s trusted publication channel before operational use. An offline site can import the same files from an approved mirror.

```bash
set -eu
umask 077
REPO=MontrealAI/CRYPTOGENESIS
TAG=sovereign-testnet-v0.1.0-rc.5
RELEASE=2804e9019a705b4ba2ef26cc6242256f7c985040
MANIFEST_SHA256=630ec3244430cb862f610a1ec60ca1a6395150d21876ae07ba81499eeff69e5f
WHEEL_NAME=cryptogenesis_omega-0.1.0-py3-none-any.whl
WHEEL_SHA256=cf22e431b3c72d2ab5b4a88e5521a1dee14dd6264771a76ca4b0414bf44bc36d
ASSETS="$PWD/release"
mkdir -p "$ASSETS"
for name in SHA256SUMS SHA256SUMS.sigstore.json "$WHEEL_NAME" operator-deployment.zip operator-documentation.zip provenance.json cross-host-4.zip cross-host-7.zip; do
  curl -fsSL --retry 2 "https://github.com/$REPO/releases/download/$TAG/$name" -o "$ASSETS/$name"
done
gh attestation verify "$ASSETS/SHA256SUMS" --bundle "$ASSETS/SHA256SUMS.sigstore.json" --repo "$REPO" \
  --signer-workflow "$REPO/.github/workflows/testnet-prerelease.yml" \
  --source-ref "refs/heads/release/$TAG" --source-digest "$RELEASE" --deny-self-hosted-runners
printf '%s  %s\n' "$MANIFEST_SHA256" "$ASSETS/SHA256SUMS" | sha256sum --check --strict
(cd "$ASSETS" && python3 -I - <<'PYTHON'
import hashlib
from pathlib import Path
pins = {name: digest for digest, name in (line.split() for line in Path("SHA256SUMS").read_text().splitlines())}
for name in ("cryptogenesis_omega-0.1.0-py3-none-any.whl", "operator-deployment.zip", "operator-documentation.zip", "provenance.json", "cross-host-4.zip", "cross-host-7.zip"):
    with Path(name).open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != pins[name]:
            raise SystemExit("SHA-256 mismatch: " + name)
    print(name, "OK")
PYTHON
)
python3 -m venv "$PWD/sovereign-venv"
PYTHON="$PWD/sovereign-venv/bin/python"
"$PYTHON" -I -m pip install --no-index --no-deps "$ASSETS/$WHEEL_NAME"
"$PYTHON" -I -m cryptogenesis doctor
"$PYTHON" -I -m zipfile -e "$ASSETS/operator-deployment.zip" "$PWD/verified-kit"
KIT="$PWD/verified-kit/SOVEREIGN"
```

Expected output includes the authenticated workflow identity, six files marked OK and a doctor result with `ok: true` for enabled algorithms. Stop on a failed attestation, digest, missing provider or timezone discrepancy. Obtain the original signed file again through a trusted distribution channel. Qualify the installed runtime on each actual host. [Published release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.5)

<a id="select-release"></a>

## Select, authenticate and install a published release

Use the intended tag, for example `sovereign-testnet-v0.1.0-rc.6` or `sovereign-testnet-v0.1.0-rc.7`, only after its immutable publication. From a reviewed source checkout or an already authenticated, extracted worldwide kit, run this in Bash on Linux. Ask your release authority for its previously retained `operator-release-pins.json` containing the exact `tag`, full 40-character `source_sha` and 64-character `manifest_sha256`. Authenticate that record through a separate channel and place it in the working directory. Enter the separately requested tag at the prompt. The script checks the immutable release, the actual Git tag and the Sigstore workflow, branch and source, then authenticates the wheel, deployment kit, operator documentation, producer provenance and both validator-cohort replay archives. For RC.7 it also authenticates the standalone worldwide kit. A substituted tag or pin stops the procedure. The output directory must be new. [Review the selector](../../scripts/verify_operator_release.py) · [Publisher and three-platform consumer evidence](../PUBLISHED-RC-VERIFICATION.md)

```bash
set -eu
umask 077
read -r -p 'Release tag / Étiquette : ' TAG
PINS="$PWD/operator-release-pins.json"
SELECTOR="$PWD/scripts/verify_operator_release.py"
if [ ! -f "$SELECTOR" ]; then SELECTOR="$PWD/sources/scripts/verify_operator_release.py"; fi
OUTPUT="$PWD/selected-release"
python3 -I "$SELECTOR" --tag "$TAG" --pins "$PINS" --output "$OUTPUT"
ASSETS="$OUTPUT/assets"
WHEEL_NAME=cryptogenesis_omega-0.1.0-py3-none-any.whl
RELEASE=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["source_sha"])' "$OUTPUT/operator-release.json")
WHEEL_SHA256=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["operator_assets"][sys.argv[2]])' "$OUTPUT/operator-release.json" "$WHEEL_NAME")
python3 -m venv "$OUTPUT/venv"
PYTHON="$OUTPUT/venv/bin/python"
"$PYTHON" -I -m pip install --no-index --no-deps "$ASSETS/$WHEEL_NAME"
"$PYTHON" -I -m cryptogenesis doctor > "$OUTPUT/provider-doctor.json"
"$PYTHON" -I - "$OUTPUT" <<'PYTHON'
import json, platform, sys
from importlib.metadata import version
from pathlib import Path
out = Path(sys.argv[1])
release = json.loads((out / "operator-release.json").read_bytes())
doctor = json.loads((out / "provider-doctor.json").read_bytes())
required = {"ml-dsa-65", "slh-dsa-sha2-128f"}
if doctor.get("ok") is not True or not required <= {row["algorithm"] for row in doctor["algorithms"] if row.get("ok") is True}:
    raise SystemExit("required provider check failed")
receipt = {"release": release, "installed_wheel_version": version("cryptogenesis-omega"), "python": platform.python_version(), "platform": platform.platform(), "openssl": doctor["openssl"], "required_suites": sorted(required), "outcome": "wheel installed and provider diagnostic passed"}
(out / "operator-installation.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
PYTHON
"$PYTHON" -I -m zipfile -e "$ASSETS/operator-deployment.zip" "$OUTPUT/verified-kit"
KIT="$OUTPUT/verified-kit/SOVEREIGN"
```

Retain the selected tag, release ID, signed manifest, attestation, artifact hashes, `provider-doctor.json` and `operator-installation.json`. The installation receipt reports the genuinely observed wheel/provider outcome on this host. For site acceptance add the staging receipt, a verified independent checkpoint for the **same release and cohort**, a restoration receipt, and the site operator’s authenticated decision. Compare the RC.7 worldwide ZIP digest against its row in `operator-release.json`. A missing release, mismatched pin or unavailable provider leaves the site pending. The worked RC.5 section above gives a published example; obtain each later tag’s pins from its actual release authority.

The RC.6 installation on 3 December 2026 authenticated release ID `468111196` and exercised ML-DSA-65 and SLH-DSA-SHA2-128f. The RC.5 exercise remains available for comparison. [RC.6 installation and substitution controls](../../evidence/worldwide-operator-selector-rc6.json) · [Historical RC.5 receipt](../../evidence/worldwide-operator-selector-rc5.json)

<a id="validator"></a>

## Stage an enrolled validator

Use Bash. Continue with the variables from the release check. The enrollment authority supplies an absolute public input directory (INPUT) with genesis.json, genesis-possession.json, topology.json, ca.pem and the enrolled role certificate. ROLE is its exact registered name. LISTEN is its authorized numeric bind address. CHAIN_ID, TOPOLOGY_SHA256 and CA_SHA256 are independently confirmed values for the existing network. The live service requires a root-controlled interpreter and parent directories; use a verified administrator-owned installation for activation. The following first pass writes only under a new staging directory.

```bash
: "${ROLE:?}" "${LISTEN:?}" "${INPUT:?}" "${CHAIN_ID:?}" "${TOPOLOGY_SHA256:?}" "${CA_SHA256:?}"
STAGE=$(mktemp -d)
args=(--role "$ROLE" --listen "$LISTEN" --python "$PYTHON" --release "$RELEASE"
      --wheel "$ASSETS/$WHEEL_NAME" --wheel-sha256 "$WHEEL_SHA256" --chain-id "$CHAIN_ID"
      --topology-sha256 "$TOPOLOGY_SHA256" --ca-sha256 "$CA_SHA256" --genesis "$INPUT/genesis.json"
      --possession "$INPUT/genesis-possession.json" --topology "$INPUT/topology.json"
      --ca "$INPUT/ca.pem" --certificate "$INPUT/$ROLE.pem")
"$PYTHON" -IB "$KIT/deploy/install-ubuntu-testnet.py" --root "$STAGE" "${args[@]}"
```

Expected result identifies the role and chain, with `service_started: false` and `financial_authority: false`. Repeating identical inputs in the same stage preserves the installed public configuration. A conflicting file stops the operation. Keep and investigate the differing inputs. The operator separately provisions the validator wallet, authorized mTLS keys, independently pinned observer certificate and checkpoint through the enrolled custody procedures. A public certificate never substitutes for a private enrollment.

<a id="operate"></a>

## Start services and confirm operation

On the authorized systemd host, follow the detailed Ubuntu runbook for root-owned installation paths, service users, modes and credentials. Root is needed to install units, configure identities and start the system services. First inspect the rendered files in STAGE. The live installer validates its root-owned Python path; do not activate a service using the temporary interpreter above. Allow only the enrolled peers and observer sources on the topology’s agreed port. Retain the out-of-band management path, trusted clock and supervisor contact. [Host installation and custody checks](../UBUNTU-TESTNET-SERVICES.md)

Before activation, check the [release-specific scheduled-backup status](DISASTER-RECOVERY-EN.md#scheduled-backups). The unmodified RC.6 hourly timer launched a service that exited 1 on Ubuntu. Use the release-specific correction and retest on the target host before relying on scheduled backups. The commands below start the enrolled peer and watcher and report the backup unit and timer state for diagnosis.

```bash
: "${ROLE:?}"
PEER="cryptogenesis-native-peer@$ROLE.service"
WATCH="sovereign-testnet-watch@$ROLE.service"
BACKUP="sovereign-testnet-backup@$ROLE.service"
TIMER="sovereign-testnet-backup@$ROLE.timer"
sudo systemctl enable --now "$PEER" "$WATCH"
systemctl is-active "$PEER" "$WATCH"
systemctl show "$BACKUP" -p InvocationID -p Result -p ExecMainStatus
systemctl show "$TIMER" -p ActiveState -p LastTriggerUSec
sudo cat "/var/lib/sovereign-history-input/$ROLE/health.json"
```

Match the watcher’s reported chain ID, height and tip to the independently retained checkpoint. For backup acceptance, require a real service invocation, a successful exit, the completed snapshot and a keyless restore to the same head. `active (waiting)` for the timer alone records only its scheduling state. Verify the site after a controlled restart and obtain a separately administered observer’s confirmation before declaring network operation.
