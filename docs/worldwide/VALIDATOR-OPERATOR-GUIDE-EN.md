# Validator operator guide

<a id="release"></a>

## Authenticate and install RC.5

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
for name in SHA256SUMS SHA256SUMS.sigstore.json "$WHEEL_NAME" operator-deployment.zip cross-host-4.zip; do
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
for name in ("cryptogenesis_omega-0.1.0-py3-none-any.whl", "operator-deployment.zip", "cross-host-4.zip"):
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

Expected output includes the authenticated workflow identity, three files marked OK and a doctor result with `ok: true` for enabled algorithms. Stop on a failed attestation, digest, missing provider or timezone discrepancy. Obtain the original signed file again through a trusted distribution channel. Qualify the installed runtime on each actual host. [Published release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.5)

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

```bash
: "${ROLE:?}"
PEER="cryptogenesis-native-peer@$ROLE.service"
WATCH="sovereign-testnet-watch@$ROLE.service"
BACKUP="sovereign-testnet-backup@$ROLE.service"
TIMER="sovereign-testnet-backup@$ROLE.timer"
sudo systemctl enable --now "$PEER" "$WATCH"
sudo systemctl start "$BACKUP"
sudo systemctl enable --now "$TIMER"
systemctl is-active "$PEER" "$WATCH" "$TIMER"
sudo cat "/var/lib/sovereign-history-input/$ROLE/health.json"
```

Expect active units, a successful backup and a fresh health poll whose chain ID, height and tip match the independently retained checkpoint. Check status after a controlled restart, monitor accepted work until it certifies, and require confirmation from a separately administered observer before claiming network operation. A single host cannot establish an international service envelope.
