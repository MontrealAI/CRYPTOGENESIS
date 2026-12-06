# OpenZeppelin UUPS upgrade lifecycle

The fixture compiled 15 upstream imports from exact OpenZeppelin Contracts and Contracts Upgradeable 5.6.1 Git objects. Each imported Solidity file matched the authenticated npm archive. Eight transactions ran on both pinned REVM-backed Anvil and installed RC.11 Prague V5. In each run four committed and four returned the expected refusal. [Anvil receipt](readback.json) · [Native receipt](native-readback.json)

Each run preserved the same proxy and owner and the exact quantity **128 × 10³⁶** through the approved implementation change. The new implementation placed its new sequence field in the next slot and initialized it once. The checks covered disallowed implementation initialization, initializer replay, upgrade by an unprivileged account and replay of the new initializer. Native assertions checked normal revert bytes, unchanged EVM state, authorized fee and nonce progression, native supply conservation, expected runtime bytes and the upgrade event from the proxy.

The RC.11 fixture signed each operation with both enrolled post-quantum families. Keyless replay verified 13 certificates, the eight receipts and the terminal owner, implementation, storage value and new sequence. Reusing the supervised launcher reduced median fresh-process recovery from **26.72 s** stock to **4.64 s** supervised on that same pinned history, across two interleaved trials per launcher. This measures the bounded recovery path, including supervisor startup and shutdown. [Four paired replays](recovery-comparison.json)

The executed scope covers the registered UUPS/Ownable/ERC-1967 path. The broader upstream test suites, formal validation, distributed operating requirements and the remaining contract families have separate coverage statuses. The historical and current version inventory and npm integrity pins remain authoritative. [OpenZeppelin coverage inventory](https://github.com/MontrealAI/CRYPTOGENESIS/tree/0a0bfd0880c693d85a0ec3bdf9a6e3ce38740585/qualification/openzeppelin_transcendence)

## Reproduce

Prepare the locked Solidity toolchain using the [ERC-4626 instructions](../../erc4626_portability/README.md). Check out the two source revisions listed in the receipt. Prepare the two authenticated npm archives from the canonical integrity pins. Under `VERIFIED_NPM_ROOT`, extract their package contents into separate `contracts` and `contracts-upgradeable` directories. The script rechecks the pinned lock, compiler, Git revisions and imported bytes before compiling.

Run the fixture in an installed Linux qualification environment. The Python launcher checks the pinned Anvil binary and opens a fresh loopback-only Prague node. The ephemeral accounts sign valueless transactions. The JSON output path must be new.

```sh
"$RC11_PYTHON" -B - "$ANVIL" "$WORK" "$TOOLCHAIN" "$OZ_CONTRACTS_GIT" \
  "$OZ_UPGRADEABLE_GIT" "$VERIFIED_NPM_ROOT" <<'PY'
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path("qualification/erc4626_portability").resolve()))
from anvil_reference import anvil_node

anvil, work, toolchain, contracts, upgradeable, packages = map(Path, sys.argv[1:])
fixture = Path("qualification/openzeppelin_transcendence/uups/qualify.cjs")
with anvil_node(anvil, work / "uups-anvil.log") as (rpc, url):
    subprocess.run(
        ["node", fixture, toolchain, contracts, upgradeable, packages, url,
         rpc("web3_clientVersion"), work / "uups-readback.json"], check=True
    )
PY
```

Compile the same bytecode for the installed native verifier, produce a new valueless certified history, then restore it with either launcher. The commands exercise the signed native transaction path and the stock or supervised keyless reading path.

```sh
uups=qualification/openzeppelin_transcendence/uups
node "$uups/qualify.cjs" --compile-only "$TOOLCHAIN" "$OZ_CONTRACTS_GIT" \
  "$OZ_UPGRADEABLE_GIT" "$VERIFIED_NPM_ROOT" "$WORK/uups-compiled.json"
"$RC11_PYTHON" -B "$uups/native_lifecycle.py" --compiled "$WORK/uups-compiled.json" \
  --reference "$WORK/uups-readback.json" --wheel "$RC11_WHEEL" --output "$WORK/uups-archive"
for launcher in stock supervised
do
  "$RC11_PYTHON" -B "$uups/native_lifecycle.py" --archive "$WORK/uups-archive" \
    --wheel "$RC11_WHEEL" --launcher "$launcher" --output "$WORK/uups-$launcher-restore.json"
done
```

## Français

Sur Anvil et RC.11 avec Prague V5, les huit opérations ont donné quatre succès et quatre refus attendus. Les quinze fichiers Solidity importés étaient identiques dans les objets Git et les paquets npm authentifiés. Le mandataire a conservé son propriétaire, son emplacement de stockage et la quantité exacte à 127 bits pendant la mise à niveau. Le nouvel état a été initialisé une seule fois. Le rejeu natif sans clés a vérifié les huit reçus et les treize certificats. La durée médiane est passée de **26,72 s** à **4,64 s** avec le superviseur.
