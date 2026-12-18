# SOVEREIGN Ω | Validator host recovery trial

**Experimental TEST only.** The included results cover local process and controller restarts. No included result proves a new kernel boot or an independently operated quorum. These are isolated disposable chains, never Community TEST 00001.

## Verify on a second machine

Use the independently supplied ZIP and inventory SHA-256 values from #188. Inspect scripts first. Extract to an empty directory. Use Linux x86-64 with CPython 3.12, OpenSSL 3.5 or later and libsodium. The replay uses the local OpenSSL CLI and original #190 Python sources. It needs no keys or network.

```sh
python3 -ISB check.py "$REVIEW_PIN"
```

This validates the inventory, service and adapter bytes, each seat measurement, queue, three signatures, checkpoint authority, transaction inclusion, balances and supply at every height. The rotation run changes from A/B/C to B/C/D after settlement. The timeout run keeps A/B/C and progresses through a certified timeout in round 1. The first attempt stopped after 100 steps with 0.1-second waits, too short for the 18-second governed round. The controller allows 500 steps. No consensus timeout was changed. The control run shuts down the entire signing and client harness and starts a second process on the same kernel. Each run restores an admitted transfer, verifies it once and makes a second fresh transfer. Sender 100 → 84 → 70. Recipient 2 → 9 → 14. Fees 23 → 32 → 41. Total 10,000 TEST.

## Private field operator procedure

Only a consenting operator on an approved disposable, isolated non-AWS machine should perform this test. Use a non-root account on a persistent encrypted Linux filesystem with a stable clock and machine identity. Use the same machine, Python executable and absolute paths throughout. No ports, accounts, cloud resources, package installation or automatic reboot are requested. Never use existing chain directories. The trial creates four seats on one machine, so it tests a failure domain and cannot establish independent custody.

1. Check the package on that machine using the verification command above. Choose a new, empty destination name outside the extraction. The directory must not exist yet. Example

```sh
STATE="$HOME/isolated-omega-reboot-01"
python3 -ISB field.py prepare "$STATE"
```

2. Keep the printed state digest separately under operator control. The private directory contains disposable native key files protected by file permissions. Never share it, copy it to a second host, use it for value or start duplicate signers. The program stops with a signed 7 TEST transfer pending at three seats. It never reboots the host.

3. During the authorized maintenance window the operator performs a full operating-system reboot. Return within the native checkpoint lifetime of one hour. Restore STATE to the same absolute path. Supply the retained state digest as STATE_PIN and run in the unchanged extraction

```sh
python3 -ISB field.py resume "$STATE" "$STATE_PIN"
python3 -ISB check.py "$REVIEW_PIN" host "$STATE/public"
```

4. Require PASS host, a distinct boot commitment on the same machine, unchanged pending ID, certified heights 3 and 4 and the expected balances. The operator should independently witness the boot. Preserve only reviewed public records and return a redacted receipt via #184. No private locations or machine identifiers in GitHub. Dispose of the temporary encrypted volume under the operator's procedure. On failure retain the state privately for diagnosis. Never bypass the checkpoint deadline or recreate a failed validator with new keys.

A field build measures its interpreter independently. Its runtime hash may differ. No deployment authority follows from a successful test. Kernel commitments and process measurements are self-reported. They require operator corroboration. The service has no public listener or production key recovery interface.

## Separate virtual-machine trial

The controller directory includes source for the queued four-guest workflow and the local timeout variant. The workflow on test/boot-269-3d7191c5 creates independent ext4 images inside one standard runner, checks the same service and 770 modules, compares 12 guest boot identifiers and requires the same disk across each seat's three kernel sessions. It uploads only proof JSON. No disk image or key should be returned. Independently authenticate the CI artifact before passing its extracted proof directory to

```sh
python3 -ISB check.py "$REVIEW_PIN" guest "$GUEST_PROOF"
```

Guest mode and host mode reject the included process controls. The two modes have different runtime inventories. A guest result alone is not a physical power-cycle test. Neither mode substitutes for live acceptance by independent operators. The controller signs native transactions using Python and communicates over local pipes or virtio, without a browser or Internet path.
