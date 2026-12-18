#!/bin/bash
set -euo pipefail
# Build a read-only initial filesystem. Never include runner workspaces or credentials.
dir=$(realpath "$1")
kit=$(realpath "$2")
src=$(dirname "$(realpath "$0")")
cd "$dir"
ver=$(ls /lib/modules | grep -- '-generic$' | sort -V | tail -1)
test -n "$ver"
sudo cp "/boot/vmlinuz-$ver" kernel
sudo chown "$(id -u):$(id -g)" kernel
mkdir -p fs/{bin,dev,sys,proc,state,usr/lib,usr/bin,tmp,mods}
cp /bin/busybox fs/bin/
cp "$src/init" fs/init
chmod 755 fs/init
cp "$src/guest.py" fs/
cp -r "$kit" fs/kit
cp /usr/bin/python3.12 fs/usr/bin/
cp -r /usr/lib/python3.12 fs/usr/lib/
find fs/usr/lib -name __pycache__ -type d -prune -exec rm -r {} +
{ ldd /usr/bin/python3.12; find /usr/lib/python3.12/lib-dynload -name '*.so' -exec ldd {} \;; ldd "$kit/lib/libcrypto.so.3"; ldd "$kit/lib/libsodium.so.23"; } |
  awk '$2=="=>" && $3~/^\//{print $3} $1~/^\//{print $1}' |sort -u |
  while read -r lib; do cp -L --parents "$lib" fs/; done
for m in virtio_pci virtio_blk virtio_console virtio_rng ext4; do
  modprobe --set-version "$ver" --show-depends "$m"
done | awk '$1=="insmod"&&!seen[$2]++{print $2}' >paths
: >fs/modules
i=0
while read -r p; do
  i=$((i+1))
  case "$p" in
    *.zst) zstd -qdc "$p" >"fs/mods/$i.ko";;
    *.xz) xz -dc "$p" >"fs/mods/$i.ko";;
    *.ko) cp "$p" "fs/mods/$i.ko";;
    *) exit 1;;
  esac
  echo "/mods/$i.ko" >>fs/modules
done <paths
(cd fs; find . -print0 | cpio --null --quiet -o -H newc | gzip -1) >initrd.gz
sha256sum kernel initrd.gz
