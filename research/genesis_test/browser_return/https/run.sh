#!/usr/bin/env bash
# Run inside a disposable private directory with authenticated, already verified archives.
set -euo pipefail
umask 077
ulimit -c 0
here=$(cd "$(dirname "$0")/.." && pwd)
stock=$PWD/SOVEREIGN-Validator-TEST
python3 -ISB "$here/stage_ui.py" site/community "$stock" browser-site >/dev/null
mkdir browser-lab
cp "$here"/https/{package.json,package-lock.json,visit.mjs} browser-lab/
cd browser-lab
npm ci --ignore-scripts --no-fund --no-audit
export HOME=$PWD TMPDIR=$PWD
export XDG_DATA_HOME=$HOME/.local/share XDG_CONFIG_HOME=$HOME/.config XDG_CACHE_HOME=$HOME/.cache XDG_STATE_HOME=$HOME/.local/state
unset DEBUG PWDEBUG NODE_DEBUG
mkdir -p .pki/nssdb .local/share/pki/nssdb
openssl req -new -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=Disposable-TEST \
  -keyout ca.key -out ca.pem -addext basicConstraints=critical,CA:TRUE 2>/dev/null
openssl req -new -newkey rsa:2048 -nodes -subj /CN=localhost -keyout leaf.key -out leaf.csr 2>/dev/null
openssl x509 -req -days 1 -in leaf.csr -CA ca.pem -CAkey ca.key -CAcreateserial -out leaf.pem \
  -extfile <(printf 'subjectAltName=DNS:localhost,IP:127.0.0.1\nextendedKeyUsage=serverAuth\n') 2>/dev/null
for db in .pki/nssdb .local/share/pki/nssdb; do
  certutil -N --empty-password -d "sql:$PWD/$db"
  certutil -A -d "sql:$PWD/$db" -t 'C,,' -n TEST -i ca.pem
done
node visit.mjs "$here" "$stock"
