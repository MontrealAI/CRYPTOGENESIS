#!/bin/sh
# Build a Linux/amd64 validator; paths in the resulting OCI archive are fixed.
set -eu
out=${1:?supply a new OCI archive path}
test ! -e "$out"
rev=$(git rev-parse HEAD)
epoch=$(git log -1 --format=%ct HEAD)
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
ctx="$scratch/context"
mkdir -p "$ctx/app" "$ctx/runtime" "$ctx/data" "$scratch/layout"
touch "$ctx/data/.keep"
git archive "$rev" cryptogenesis | tar -x -C "$ctx/app"
git show "$rev:deploy/validator.Dockerfile" > "$ctx/Dockerfile"
pkg="$scratch/sodium.deb"
curl --fail --silent --show-error --location --proto '=https' \
  'https://deb.debian.org/debian/pool/main/libs/libsodium/libsodium23_1.0.18-1+deb13u1_amd64.deb' -o "$pkg"
echo "9ff9d97bb7ce3aee7f6e6ec3a785cdbe237454a7b9fd84728121bc4ef2bebebe  $pkg" | sha256sum -c -
dpkg-deb -x "$pkg" "$scratch/sodium"
cp "$scratch/sodium/usr/lib/x86_64-linux-gnu/libsodium.so.23.3.0" "$ctx/runtime/"
cp "$scratch/sodium/usr/share/doc/libsodium23/copyright" "$ctx/runtime/libsodium-copyright"
find "$ctx" -type d -exec chmod 755 {} +
find "$ctx" -type f -exec chmod 644 {} +
find "$ctx" -exec touch -d "@$epoch" {} +
docker buildx build --no-cache --provenance=false --sbom=false --platform linux/amd64 \
  --tag cryptogenesis:sovereign --build-arg "REVISION=$rev" --build-arg "SOURCE_DATE_EPOCH=$epoch" \
  --output "type=oci,dest=$scratch/image.tar,rewrite-timestamp=true" "$ctx"
tar xf "$scratch/image.tar" -C "$scratch/layout"
mkdir -p "$(dirname "$out")"
# Canonicalize the outer transport wrapper as well as the content-addressed image.
tar -C "$scratch/layout" --sort=name --format=gnu --mtime=@0 --owner=0 --group=0 --numeric-owner \
  --mode=u=rwX,go=rX -cf "$scratch/canonical.tar" blobs index.json oci-layout
# link(2) on the target filesystem prevents overwriting another build's output.
stage=$(mktemp "$(dirname "$out")/.image-XXXXXXXX")
if gzip -n -6 -c "$scratch/canonical.tar" > "$stage" && ln "$stage" "$out"; then
  rm -f "$stage"
else
  rm -f "$stage"
  exit 1
fi
sha256sum "$out"
