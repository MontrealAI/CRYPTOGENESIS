#!/usr/bin/env bash
# Real Linux WebKit, single-origin private-minimal TEST fixture only. No live chain.
set -euo pipefail
umask 077
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
fixture_dir="${EXACT_HTTPS_DIR:-$here}"
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
cp -- "$fixture_dir/fixture.py" "$fixture_dir/run.sh" "$stage/"
cp -- "$here/driver_webkit.py" "$stage/driver.py"
/usr/bin/python3 - "$stage/fixture.py" <<'PY'
from pathlib import Path
import sys
path = Path(sys.argv[1])
text = path.read_text()
original = "subprocess.Popen(['python',"
if text.count(original) != 1:
    raise SystemExit('Expected the exact fixture driver selector; update this wrapper for a changed runner.')
path.write_text(text.replace(original, "subprocess.Popen(['/usr/bin/python3',", 1))
PY
bash "$stage/run.sh" private-minimal
