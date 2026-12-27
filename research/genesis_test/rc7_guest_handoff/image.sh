#!/bin/bash
# Build one clean boot filesystem in the pinned Debian Python container.
set -euo pipefail
cd /
apt-get update -qq
apt-get install -y --no-install-recommends busybox-static cpio kmod libsodium23 openssl
pkg=$(apt-cache depends linux-image-cloud-amd64 | awk '/Depends: linux-image-[0-9]/{print $2; exit}')
test -n "$pkg"
(cd /tmp; apt-get download "$pkg"; dpkg-deb --extract ./"$pkg"*.deb /; rm ./"$pkg"*.deb)
test "$(ls /lib/modules |wc -l)" = 1
ver=$(ls /lib/modules)
depmod "$ver"
cp "/boot/vmlinuz-$ver" /out/kernel
chmod 644 /out/kernel
sha256sum /out/kernel
mkdir /lab
install -m 0755 /src/init /init
install -m 0644 /src/guest.py /src/cold_restart.py /src/installer.pyz /lab/
printf 'lab:x:1001:1001::/work:/bin/sh\n' >>/etc/passwd
printf 'lab:x:1001:\n' >>/etc/group
apt-get clean
rm -rf /var/lib/apt/lists/*
# Do not include the container mounts, the host checkout or any running state.
find . -xdev \( -path ./proc -o -path ./sys -o -path ./dev -o -path ./boot -o -path ./run \) -print0 -prune -o \( -path ./out -o -path ./src -o -name '.dockerenv' \) -prune -o -print0 | cpio --null -o -H newc >/out/base
chmod 644 /out/base
