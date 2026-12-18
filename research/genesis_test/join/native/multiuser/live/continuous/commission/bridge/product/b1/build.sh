#!/bin/bash
# Run in an empty private working directory with the reviewed P1 tarball.
set -euo pipefail
umask 077
src=$(cd -P -- "$(dirname -- "$0")" && pwd)
[[ $EUID != 0 && ! -e B1 && ! -e NODE-P1 && ! -e B1.tar.gz ]]
echo "be1c2ad1b8d2846f7d8c5f35d27e5cec31c403007220d48edeb9e507fae28961  $1" | sha256sum -c -
tar xzf "$1"
p=NODE-P1
mkdir B1
cp -a "$p"/licenses "$p"/app/{node,node_modules,gossip,*LICENSE,entrance.mjs,relay-window.mjs,heads.mjs} B1/
cp "$src"/{README.md,nodectl,bootstrap.mjs,relay.mjs,mesh.mjs} B1/
chmod 755 B1
chmod 700 B1/nodectl
chmod 644 B1/{bootstrap.mjs,README.md}
(cd B1; find . -type f ! -name FILES.sha256 -print0|LC_ALL=C sort -z|xargs -0 sha256sum > FILES.sha256)
chmod 644 B1/FILES.sha256
tar --sort=name --mtime=@0 --owner=0 --group=0 -cf - B1|gzip -1n > B1.tar.gz
echo 'fc190e8124f7fda0a65d49a207de4bc328461696f7d1d18495cf13b08278b897  B1.tar.gz'|sha256sum -c -
