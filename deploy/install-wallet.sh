#!/bin/sh
set -eu
umask 077
cd -- "$(dirname -- "$0")"
python_command=${SOVEREIGN_PYTHON:-python3}
python_executable=$("$python_command" -I -c 'import os,sys; assert sys.version_info >= (3,12); print(os.path.abspath(sys.executable))')
data_directory=${XDG_DATA_HOME:-"$HOME/.local/share"}
binary_directory=${SOVEREIGN_INSTALL_BIN:-"$HOME/.local/bin"}
release_home="$data_directory/sovereign-wallet/releases"

wheel=$("$python_executable" -I - <<'PY'
from hashlib import file_digest
import json
from pathlib import Path
import re
manifest = json.loads(Path("install.json").read_bytes())
name = manifest["wheel"]
if not re.fullmatch(r"cryptogenesis_omega-[A-Za-z0-9_.]+-py3-none-any\.whl", name):
    raise SystemExit("Invalid wallet package name")
with open(name, "rb") as stream:
    if file_digest(stream, "sha256").hexdigest() != manifest["wheel_sha256"]:
        raise SystemExit("The wheel differs from the verified package manifest")
print(name)
PY
)
revision=$("$python_executable" -I - <<'PY'
import json,re
from pathlib import Path
value=json.loads(Path("install.json").read_bytes())["source_commit"]
if not re.fullmatch("[a-f0-9]{40}", value):
    raise SystemExit("Invalid wallet source revision")
print(value)
PY
)

mkdir -p -- "$release_home" "$binary_directory"
staging=$(mktemp -d "$release_home/.install.XXXXXXXX")
cleanup() { rm -rf -- "$staging"; }
trap cleanup EXIT HUP INT TERM
"$python_executable" -I -m pip --disable-pip-version-check install --no-index --no-deps --no-compile \
    --target "$staging/runtime" "./$wheel"
case ${SOVEREIGN_REQUIRE_COMPUTE:-0} in
    0) ;;
    1) "$python_executable" -I -B - "$staging/runtime" <<'PYTHON'
import sys
sys.path.insert(0, sys.argv[1])
from sovereign_compute.isolated_vm import probe
probe()
print("Verified the selected Linux Compute worker and its isolation policy.")
PYTHON
        ;;
    *) echo "SOVEREIGN_REQUIRE_COMPUTE must be 0 or 1" >&2; exit 2 ;;
esac
cp -- launch.py update.py install.json "$staging"
"$python_executable" -I -B "$staging/launch.py" --help >/dev/null
"$python_executable" -I -B - "$staging" "$revision" "$binary_directory" "$data_directory" <<'PY'
import os
from pathlib import Path
import shlex
import sys
import tempfile

stage, revision, target_bin, data = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]).resolve(), Path(sys.argv[4]).resolve()
destination = stage.parent / revision
if destination.is_symlink():
    raise SystemExit("Release destination cannot be a symbolic link")
if destination.exists():
    if (destination / "install.json").read_bytes() != (stage / "install.json").read_bytes():
        raise SystemExit("An existing release has a different package identity")
else:
    stage.rename(destination)

def publish(path, text, mode):
    handle, draft = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(text)
            stream.flush()
            os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())
        os.replace(draft, path)
    finally:
        if os.path.exists(draft):
            os.unlink(draft)

binary = target_bin / "sovereign-wallet"
launcher = shlex.join([sys.executable, "-I", "-B", str(destination / "launch.py")])
publish(binary, '#!/bin/sh\nexec ' + launcher + ' "$@"\n', 0o700)
updater = shlex.join([sys.executable, "-I", "-B", str(destination / "update.py")])
publish(target_bin / "sovereign-wallet-update", '#!/bin/sh\nexec ' + updater + ' "$@"\n', 0o700)
if sys.platform.startswith("linux"):
    applications = data / "applications"
    applications.mkdir(parents=True, exist_ok=True)
    exec_path = str(binary)
    if any(c in exec_path for c in '"\\$`%\r\n'):
        raise SystemExit("The desktop launcher path contains unsupported desktop entry characters")
    publish(applications / "org.montrealai.SovereignWallet.desktop",
            '[Desktop Entry]\nType=Application\nName=SOVEREIGN Ω Wallet\nName[fr]=Portefeuille SOVEREIGN Ω\n'
            'Comment=Self-custodial wallet\nComment[fr]=Portefeuille en garde autonome\n'
            'Categories=Finance;\nTerminal=false\nExec="' + exec_path + '" --launch\n', 0o644)
print(f"Installed {binary}. Open SOVEREIGN Ω Wallet from your desktop menu.")
PY
