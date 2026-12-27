#!/bin/bash
# Local metadata only. No file contents, decryption, network or writes.
set -eu
roots=("$HOME")
for volume in /Volumes/*; do
  [[ -d "$volume" && ! -L "$volume" ]] && roots+=("$volume")
done
# Skip symlinks and stay within each explicitly selected filesystem.
# Print local paths for the owner only. Never send the listing to a third party.
find -P "${roots[@]}" -xdev -type f \( \
  -iname '*.gpg' -o -iname '*.pgp' -o -iname '*.age' -o -iname '*.enc' \
  -o -iname '*00001*wallet*' -o -iname '*wallet*vault*' \
  -o -iname '*witness*backup*' -o -iname '*vault*backup*' \
  -o -iname '*sovereign*backup*' -o -iname '*00001*backup*' \
  -o -iname '*00001*vault*' -o -iname '*omega*vault*' \
\) -print || echo 'Some directories could not be read. Search is incomplete.' >&2
