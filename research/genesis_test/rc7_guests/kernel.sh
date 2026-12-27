set -euo pipefail
k=$(find /lib/modules/ -mindepth 1 -maxdepth 1 -type d -printf '%f\n' |sort -V|tail -1)
cp "/boot/vmlinuz-$k" /lab/kernel
g=$(mktemp -d)
mkdir -p "$g"/{dev,proc,sys,tmp,run,bin,lab,lib64,lib/x86_64-linux-gnu,usr/local/bin,usr/local/lib,etc/ssl,usr/lib/x86_64-linux-gnu}
chmod 755 "$g"
chmod 1777 "$g/tmp"
cp /bin/busybox "$g/bin/busybox"
cp /lab/{quorum,custody,signer,guest,vote_guest}.py "$g/lab/"
cp -a /usr/local/lib/python3.12 "$g/usr/local/lib/"
cp -L /usr/local/bin/python3.12 "$g/usr/local/bin/python3"
cp -a /usr/local/lib/libpython3.12.so* "$g/usr/local/lib/"
cp -L /usr/bin/openssl "$g/bin/openssl"
cp -L /etc/ssl/openssl.cnf "$g/etc/ssl/"
cp -L "$CRYPTOGENESIS_LIBSODIUM" "$CRYPTOGENESIS_BUNDLED_LIBCRYPTO" "$g/usr/lib/x86_64-linux-gnu/"
cp /etc/{passwd,group} "$g/etc/"
find "$g/usr/local/lib/python3.12" -type d -name __pycache__ -prune -exec rm -rf {} +
ldd /usr/local/bin/python3 /bin/openssl "$CRYPTOGENESIS_LIBSODIUM" "$CRYPTOGENESIS_BUNDLED_LIBCRYPTO" > /tmp/liblist
find /usr/local/lib/python3.12 -name '*.so' -exec ldd {} + >> /tmp/liblist || true
awk '$2=="=>" && $3~/^\// {print $3} $1~/^\// && $2~/^\(/ {print $1}' /tmp/liblist |sort -u |
while read -r f; do
    case "$f" in /usr/local/lib/libpython*) continue;; esac
    cp -L --parents "$f" "$g/"
done
cp -L /lib64/ld-linux-x86-64.so.2 "$g/lib64/"
cp /etc/ld.so.cache "$g/etc/"
cat > "$g/init" <<'START'
#!/bin/busybox sh
set -eu
export PATH=/usr/local/bin:/bin HOME=/tmp LANG=C.UTF-8
export LD_LIBRARY_PATH=/usr/local/lib:/usr/lib/x86_64-linux-gnu:/lib/x86_64-linux-gnu
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
export CRYPTOGENESIS_LIBSODIUM=/usr/lib/x86_64-linux-gnu/libsodium.so.23
/bin/busybox mount -t devtmpfs devtmpfs /dev
/bin/busybox mount -t proc proc /proc
/bin/busybox mount -t sysfs sysfs /sys
exec </dev/console >/dev/console 2>&1
echo LAB_INIT
START
for m in virtio_pci virtio_rng virtio_console virtio_blk ext4; do
  modprobe --set-version "$k" --show-depends "$m"
done |awk '$1=="insmod" && !seen[$2]++{print $2}' > /tmp/mods
i=0
while read -r f; do
  i=$((i+1))
  case "$f" in
    *.xz) xz -dc "$f" > "$g/k$i.ko";;
    *.zst) zstd -qd -c "$f" > "$g/k$i.ko";;
    *) cp "$f" "$g/k$i.ko";;
  esac
  module=$(basename "$f")
  printf 'LAB_MODULE %s %s\n' "$i" "$module"
  printf "/bin/busybox insmod /k%i.ko || { echo 'LAB_MODULE_FAILED %s'; exit 1; }\n" "$i" "$module" >> "$g/init"
done < /tmp/mods
cat >> "$g/init" <<'END'
echo LAB_PORTS
if /bin/busybox grep -q voter_disk /proc/cmdline; then
  i=0
  while [ ! -b /dev/vda ]; do
    i=$((i+1)); [ "$i" -le 12 ] || exit 1
    /bin/busybox sleep 1
  done
  /bin/busybox mkdir /votes
  /bin/busybox mount -t ext4 -o nodev,nosuid,noexec /dev/vda /votes
  /bin/busybox chown 65534:65534 /votes
  /usr/local/bin/python3 -IBu /lab/vote_guest.py || echo LAB_GUEST_ERROR
else
  /usr/local/bin/python3 -IBu /lab/guest.py || echo LAB_GUEST_ERROR
fi
/bin/busybox poweroff -f
END
chmod 755 "$g/init"
(cd "$g" && find . -print0 |cpio --null -o --format=newc --quiet) | gzip -1 > /lab/ram.gz
ls -lh /lab/kernel /lab/ram.gz
rm -rf -- "$g"
