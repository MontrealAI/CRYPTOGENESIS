# Fixed pending guest: root/boot-only staging

**No activation, AWS API, secrets, original state mounting, signer, key/user
or permission changes.** Run only through the already approved, measured
privileged guest bootstrap on the exact original VM. This tool does not create
or authorize that privileged channel; public #325 is deliberately not a
generic file transfer or remote shell. Do not use its fixed active command to
stage itself.

Before writes, compare the exact independently read-back NVMe root and
original data EBS serials, refuse a root alias or partition, require local
persistent destinations on the verified root filesystem and ephemeral files
on the host's /run tmpfs. Scan original-device mounts across observable host
process namespaces. A device/partition must not be mounted RW, even if a bind
is RO over a writable original superblock. Refuse direct writable block
handles and recognized native signer/gateway/old-resume services/processes.
Use executable/command name and cgroup metadata, never process argv/environments.
Unknown or unreadable evidence is HOLD. Maintain the already verified external
one-controller/no-writer fence; installer scans are not an IAM/provider lease.
Use host PID/mount visibility, not a nested installer container or chroot.

## Exact host invocation

Supply the independently raw-SHA-pinned mode-0600 manifest and private 0700
root-owned **code-only** directory already deposited through the existing
approved bootstrap. Pin the installer source separately from the package.
The OS Python runs only this stdlib staging code; stock entrypoints later
still use the authenticated bundled stock interpreter.

    sudo -n -- /usr/bin/python3 -ISB /ABS/REVIEWED/pending_boot_installer.py \
      preflight --manifest /ABS/PRIVATE/install.json \
      --expected-manifest-sha EXACT_INDEPENDENT_RAW_SHA \
      --code-only-bundle /ABS/PRIVATE/staged-code

Only if this returns `mode=read-only-preview` and the authenticated controller
independently confirms the actual device/STOP scope, use the same exact
command with `stage` in place of `preflight`. A successful `root-only-staged`
remains inert; this does **not** authorize or run #319, #323, any original
writable mount, owner witness signing, activation or public access.

## Input package (no operating secrets or disks)

Manifest top level `{schema,case,installed_kit,inventory}`.
`schema="community-00001-root-only-guest-stage/1"`.
`installed_kit` is the exact already authenticated on-boot inactive stock
kit absolute directory, never the original data disk. The exact existing
1448-file inventory is checked. If already at the fixed path, it is
verified and left untouched. Otherwise copy only manifest-listed, individually
verified installed bytes to the fixed boot path. No download or build.
Manifest pin
`37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626`.

`case` keys:
- `seat,run,identity,runtime,stop,frame_bytes`: exact approved #319 scope and
  existing native/runtime/controller frame constraints, no wider window.
  Identity is the #317 per-seat digest map
  `{host,volume,host_fingerprint,binding,journal}`.
- `observation_sha,review_sha,approval_sha,provider_plan_sha`: exact independent
  #313 original pending readback plan, approved public review, canonical
  historical stock approval digest for provenance only, and approved exact
  #317 provider plan. No native approval is read or altered by this installer.
- `node,volume,root_volume`: actual exact whole original NVMe device, original
  data EBS ID and different verified root EBS ID.
- All source/input directory destinations are fixed by code, not by the case.
  Current Ubuntu authority/scope/witness/STOP files must not be included.

`inventory` is an exact group → filename → raw SHA-256 map. The code-only
directory contains exactly these five groups, no links or extra files:

| Group | Exact allowable files |
|---|---|
| `field` | `pending_recovery_guest.py`, `pending_stage_guest.py`, `pending_courier_io.py`, `pending_remote.py`, `pending_mount_bridge.py`, `pending_kernel_mount.py`, `pending_two_phase.py`, `pending_eice_operator.py`, `pending_aws_eice.py`, `exact_id_evidence.py`, `h2_restore_readback.py`, `pending_round_preflight.py`, `pinned_stock_bootstrap.py`, all from the authenticated compatible stack. |
| `launcher` | Exact fixed `pending-recovery-guest` and `pending-recovery-stage` from #319/#320. |
| `controller` | Existing code-only historical controller `reconcile_guest.py` SHA `064572d2005b31ae401b31b849bae9035f81dc8aa8dd9ea7ec3e532f354d1359`; `commission.py` SHA `3c14a687ecfffbef035b233d91aa77d9cc2dd1491445a3ee87361a3feea85d6e`; `field_driver.py` SHA `b322642f20e7187ca1e71dac6dfa82349eac631fb17daafac70ed71c769a9ebe`. |
| `prerequisites` | `plan.json`, `review.zip`, `h1-seal.json`, `h2-seal.json`, `retained.json`. One exact persisted H2 observation; no alternate renewal or certified H3. |
| `proof` | Exact #304 `guarded_h2_round.py` SHA `6372855b982b077719166638d775d659ba49c78c96267298c6fa43c773d83a05` and already-qualified copy-only historical `reconcile.py` SHA `9fd6a38d0be50f5627131a060603cef272e99da3b2680526e679f738ac7ffc70`. |

Three historical controller sources and the copy-only WAL source are **not
reconstructed** here; use the existing pinned code-only reviewed archive.
The original signed public H1/H2/retained materials are authorized private
attachments, not public claims. Do not use live vault material or copy the
old historical active `guest-resume.sh` as the new fixed guest. #325
still requires the exact authorized independent EICE ephemeral principal and
original boot delivery mechanism; no new sudoers/authorized keys are staged.

New immutable root destinations are `/opt/sovereign/pending-field`,
`pending-controller`, `pending-proof`, fixed launchers and fixed stock kit.
Private claims are under `/var/lib/sovereign-pending/claims`. The guarded
`/run/sovereign-pending` subdirectories hold only pinned public inputs,
transient operator stage, lock inodes and an **empty** mountpoint. The pinned
`bootstrap.json` is the last atomic published marker; never writes to the
original. No existing files are overwritten or modes changed. Exact previous
inert bytes may be reverified; incompatible prior bytes or nonempty stage
are HOLD. Re-verify no original writer before every final publication.

## Evidence

    python3 -B -m unittest -v test_pending_boot_installer

Six tests passed with mock device/process observations and real disposable
atomic filesystem operations: correct root-only staging/identical readback,
wrong root and active signer/RW veto, malformed state/source rejection,
no-overwrite and no symlinks, late fence loss never publishing bootstrap.
Fixed launcher bytes matched the previously reviewed originals exactly.
No AWS, real host boot staging, original state, key, credential or vault
was accessed.

Pinned source: 20233ec81a03fb260c8c817196f8312751de608db94f7f4bc9f5e0e98f914b2f.
Pinned tests: fef9b87ffbf2f2b21fe782039d57aa02e6aab47a1bcbca99d1e7d711e9011cc8.
