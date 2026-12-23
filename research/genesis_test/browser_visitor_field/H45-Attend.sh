#!/bin/bash
# Run only on Ubuntu with a live independent operator descriptor and the original private stage.
set -euo pipefail
export PATH=/usr/bin:/bin
unset PYTHONPATH PYTHONHOME LD_PRELOAD LD_LIBRARY_PATH
umask 077
ulimit -c 0
test "$#" = 1 && test -t 0 && test -t 1 || exit 1
kit=$(realpath -e -- "$(dirname -- "$0")")
cd -- "$1"
test ! -e STOP && test ! -L STOP || exit 1
S="$PWD/SOVEREIGN-Validator-TEST"
test ! -L "$S" && test "$(stat -c '%u:%a' .)" = "$(id -u):700" || exit 1
/usr/bin/python3 -ISB - "$S" <<'PY'
import sys,json,hashlib
from pathlib import Path
s=Path(sys.argv[1])
def check(ok):
    if not ok:raise SystemExit('Unverified runtime')
def digest(p):
    check(p.resolve(strict=True)==p and p.is_file())
    return hashlib.sha256(p.read_bytes()).hexdigest()
m=s/'MANIFEST.json'
check(digest(m)=='37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626')
check(not any(p.is_symlink() for p in s.rglob('*')))
check({str(p.relative_to(s)):digest(p) for p in s.rglob('*') if p.is_file() and p!=m}==json.loads(m.read_bytes())['files'])
PY
exec systemd-run --user --scope --quiet -p MemorySwapMax=0 /usr/bin/env -i PATH=/usr/bin:/bin HOME="$PWD" TERM="${TERM:-xterm}" LD_LIBRARY_PATH="$S/candidate/lib" CRYPTOGENESIS_BUNDLED_LIBCRYPTO="$S/candidate/lib/libcrypto.so.3" CRYPTOGENESIS_LIBSODIUM="$S/candidate/lib/libsodium.so.23" "$S/python/bin/python3.12" -ISB -c '
import sys,hashlib,types
from pathlib import Path
d=Path(sys.argv.pop())
def load(name,h):
    src=(d/(name+".py")).read_bytes()
    if hashlib.sha256(src).hexdigest()!=h:raise SystemExit("H45 source changed")
    m=types.ModuleType(name)
    sys.modules[name]=m
    exec(compile(src,name,"exec"),vars(m))
    return m
t=load("fresh_h45_terminal","e9d8125a4c4eeb9bdc961106003f1d721877bdcbfa4551ae62aaf42ac169f703")
measure=t.measure
def checked(stage):
    result=measure(stage)
    load("fresh_h45_attestation","4db3053bab24fc4c1bc43e1193185afb70aff335caa2ded8bc0ce0fc59c115b6")
    return result
t.measure=checked
try:t.run()
except BaseException:raise SystemExit("H45 HOLD. Preserve journals and reconcile before any retry.")
' "$kit"
