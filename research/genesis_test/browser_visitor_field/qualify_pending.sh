#!/bin/bash
# Disposable lab. No provider commands or field inputs.
set -euo pipefail
umask 077
ulimit -c 0
[[ $# == 1 ]] || { echo 'usage: bash qualify_pending.sh KIT'; exit 64; }
kit=$(realpath "$1")
cd "$(dirname "$0")"
python="$kit/python/bin/python3.12"
sh test_stock_isolated_startup.sh "$kit" "$PWD"
"$python" -ISB -c '
import sys,unittest
sys.path.insert(0,sys.argv.pop(1))
import pinned_stock_bootstrap as stock
stock.attach_stock_baseline()
unittest.main(module=None)
' "$PWD" test_pending_aws_eice test_trusted_sole_operator test_pending_eice_operator test_pending_mac_native test_pending_remote test_pending_kernel_mount test_pending_mount_bridge test_pending_recovery_guest test_pending_courier_integration test_cloudshell_host_bridge test_pending_host_contract test_pending_boot_installer
for test in test_native_composite_tip_in_stock.py test_remote_stock_ssh.py; do
    "$python" -ISB "$test" "$kit"
done
