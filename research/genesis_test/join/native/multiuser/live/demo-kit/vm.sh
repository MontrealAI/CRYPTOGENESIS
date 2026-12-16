#!/bin/bash
# Actions runner only. No credential, repository checkout or signing state enters the base image.
set -euo pipefail
test -c /dev/kvm
test -z "${GH_TOKEN:-}"
test -f downloads/SHA256SUMS
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends qemu-system-x86 >/dev/null
cat > Dockerfile <<'DOCKER'
FROM debian:trixie-slim
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends systemd-sysv dbus libsodium23 udev kmod initramfs-tools python3 libnss3-tools libexpat1 libstdc++6 openssl unzip fonts-dejavu-core procps util-linux passwd ca-certificates linux-image-cloud-amd64 && rm -rf /var/lib/apt/lists/*
RUN echo virtio_blk >> /etc/initramfs-tools/modules && echo virtio_pci >> /etc/initramfs-tools/modules && update-initramfs -u -k all
DOCKER
docker build -t join1-test-guest - <Dockerfile >build.log || { tail -40 build.log;exit 1; }
id=$(docker create join1-test-guest)
mkdir disk
truncate -s 12G guest.img
mkfs.ext4 -q -F guest.img
sudo mount -o loop guest.img disk
trap 'sudo umount disk || true' EXIT
docker export "$id" |sudo tar -C disk -xf -
# The exported filesystem must boot as a virtual machine, without a
# container console login racing the qualification process on ttyS0.
sudo rm -f disk/.dockerenv disk/run/.containerenv
sudo mkdir -p disk/opt
sudo cp disk/boot/vmlinuz-* kernel
sudo cp disk/boot/initrd.img-* initrd
sudo chmod 644 kernel initrd
sudo cp -r downloads disk/downloads
sudo install -m755 guest.sh disk/guest.sh
if [[ ${1:-} == pending ]];then
  sudo install -m755 pending-guest.sh disk/pending-guest.sh
fi
sudo truncate -s0 disk/etc/machine-id
echo '127.0.0.1 localhost' |sudo tee disk/etc/hosts >/dev/null
echo 'join1-guest'|sudo tee disk/etc/hostname >/dev/null
echo '/dev/vda / ext4 defaults 0 1'|sudo tee disk/etc/fstab >/dev/null
sudo tee disk/etc/systemd/system/qualification.service >/dev/null <<'UNIT'
[Unit]
Description=Isolated TEST qualification
After=local-fs.target systemd-user-sessions.service join-room.service join-room-signer.service
[Service]
Type=simple
ExecStart=/bin/bash /guest.sh
StandardOutput=file:/dev/ttyS0
StandardError=inherit
[Install]
WantedBy=multi-user.target
UNIT
sudo ln -s ../qualification.service disk/etc/systemd/system/multi-user.target.wants/qualification.service
sudo ln -sf /dev/null disk/etc/systemd/system/serial-getty@ttyS0.service
sudo ln -sf /dev/null disk/etc/systemd/system/console-getty.service
sudo umount disk
trap - EXIT
# An actual guest reboot with the same virtual disk and a different kernel boot ID.
timeout 1080 sudo qemu-system-x86_64 -enable-kvm -cpu host -m 8192 -smp 4 -nic none -display none -monitor none -serial stdio \
 -drive file=guest.img,format=raw,if=virtio -kernel kernel -initrd initrd \
 -append 'root=/dev/vda rw rootwait console=ttyS0 quiet systemd.show_status=false systemd.getty_auto=no panic=-1' |tee serial.log
! grep -q '^FAILED AT' serial.log || exit 1
if [[ ${1:-} == pending ]];then
  for mark in ACCEPTED-PENDING INTAKE-CLOSED CHECKPOINT-VERIFIED DRAIN-VERIFIED PENDING-TEST-PASSED;do grep -q "^$mark" serial.log;done
  test "$(grep -c '^drained 3' serial.log)" -eq 3
  exit 0
fi
test "$(grep -c '^JOIN-TRACE .*"ready": true' serial.log)" -eq 2
for mark in SAMPLE-VERIFIED SHARED-VERIFIED PAY-ONE INTAKE-CLOSED CHECKPOINT-VERIFIED REQUESTING-ORDERLY-REBOOT REBOOT-DETECTED RESTORED-RECEIPT PAY-TWO GUEST-TEST-PASSED;do grep -q "^$mark" serial.log;done
test "$(awk '/^BOOT /{print $2}' serial.log|sort -u|wc -l)" -eq 2
test "$(awk '/^BOOT /{print $4}' serial.log|sort -u|wc -l)" -eq 1
