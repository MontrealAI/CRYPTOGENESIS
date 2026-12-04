#!/usr/bin/env bash
set -euo pipefail

archive=${1:?Provide the original Linux Geth archive}
signature=${2:?Provide the detached signature}
resources=$(cd -- "$(dirname -- "$0")" && pwd)
fingerprint=FDE5A1A044FA13D2F7ADA019A61A13569BA28146
gnupg=$(mktemp -d)
trap 'rm -r -- "$gnupg"' EXIT

printf '%s  %s\n' '19e4491eb330572db19152b125360063a7dc7286684c6575831c0b356a0c3e0e' "$archive" | sha256sum -c
gpg --batch --dearmor --output "$gnupg/geth.gpg" "$resources/geth-linux-builder.asc"
gpg --homedir "$gnupg" --no-default-keyring --keyring "$gnupg/geth.gpg" \
  --batch --no-autostart --status-fd 1 --verify "$signature" "$archive" \
  | awk -v expected="$fingerprint" '$2 == "VALIDSIG" && $NF == expected { print; valid++ } END { exit valid != 1 }'
test ! -e evm
tar -xOzf "$archive" geth-alltools-linux-amd64-1.17.11-8f1cb155/evm > evm
printf '%s  evm\n' '80059f4a313234c29efdf86b3eacb3b8abf20c432cb50a1d867f8e0f37f29ed8' | sha256sum -c
chmod 0700 evm
