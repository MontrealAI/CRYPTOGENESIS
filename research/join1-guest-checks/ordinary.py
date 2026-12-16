"""Harness only. Exercise systemctl poweroff without altering installed services."""
from pathlib import Path
guest=Path('guest.sh')
vm=Path('vm.sh')
def patch(path,old,new):
    data=path.read_text()
    assert data.count(old)==1
    path.write_text(data.replace(old,new))
patch(guest,'  "$K/control" reboot','''  echo REQUESTING-OS-POWEROFF
  systemctl poweroff --no-block''')
patch(vm,'timeout 1080 sudo qemu-system-x86_64','''guest_boot() {
timeout 1080 sudo qemu-system-x86_64''')
patch(vm,'|tee serial.log','''|tee -a serial.log
}
guest_boot
grep -q '^REQUESTING-OS-POWEROFF' serial.log
if grep -q '^FAILED AT' serial.log; then exit 1; fi
echo "Guest powered off. Booting the same disk again."
guest_boot''')
patch(vm,'REQUESTING-ORDERLY-REBOOT','REQUESTING-OS-POWEROFF')
