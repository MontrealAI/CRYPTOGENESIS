#!/usr/bin/env bash
# Acquire a scoped public delivery, then execute without credentials or external networking.
set -euo pipefail
role=${1:?supply complete, missing, or receiver}
case "$role" in complete|missing|receiver) ;; *) exit 2 ;; esac
work=$(mktemp -d "$RUNNER_TEMP/contribution-review.XXXXXXXX")
chmod 0755 "$work"
source_base="https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/$GITHUB_SHA/qualification/hosted_contribution_0001"
inputs="$work/inputs"
public="$GITHUB_WORKSPACE/public"
mkdir -p "$inputs" "$public"
fetch() {
    curl --fail --location --retry 3 --proto '=https' --tlsv1.2 --silent --show-error "$1" -o "$2"
}
for part in kit.py rehearsal.py files.json historical-support.zip; do
    fetch "$source_base/$part" "$inputs/$part"
done
(cd "$inputs" && sha256sum --check <<'PINS'
eb17c639cb49e9e6dd62aa0d8b5b951f6c7e9ed96a627fea96b62ec7c948e782  kit.py
633ff4da63bc3adf8df1a51fcc0728c0641ba39790d1c2591e11993c3db9c6ec  rehearsal.py
ad82994dabd65d4b7e9ef157263c8023e820c0b49b05f31ceab01188f99893a5  files.json
6782a38d01dacd4dbb0491bb820c5fe54a41e4be9fd832fec09a02b181d7fb19  historical-support.zip
PINS
)
if [[ $role == receiver ]]; then
    fetch "$source_base/receiver.py" "$inputs/receiver.py"
    printf '%s  %s\n' e686370cf200e57a7e8c6ab9b6d5a907ed41b4dc822c49aaf7b00367cfca25d5 "$inputs/receiver.py" | sha256sum --check
fi
case_id=$role
if [[ $role == receiver ]]; then case_id=complete; fi
/usr/bin/python3 -B "$inputs/kit.py" prepare "$case_id" "$inputs/historical-support.zip" "$inputs/source"
image='python@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604'
vm="contribution-runtime-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT-$role"
trap 'docker rm -f "$vm" >/dev/null 2>&1 || true' EXIT
# The image is solely a package builder. No evidence files, repository checkout or credentials are mounted.
docker run --name "$vm" --entrypoint /bin/sh "$image" -ec '
  rm -f /etc/apt/sources.list /etc/apt/sources.list.d/*.list /etc/apt/sources.list.d/*.sources
  cat > /etc/apt/sources.list.d/frozen.sources <<EOF
Types: deb
URIs: https://snapshot.debian.org/archive/debian/20261125T000000Z/
Suites: trixie
Components: main
Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg
Check-Valid-Until: no
EOF
  apt-get -o Acquire::Retries=3 -o Acquire::https::Timeout=90 update -qq
  printf "%s  %s\n" bfacad4ca61899ce20d4a0d439f29339f66541561b67506364efb88e27dee870 /var/lib/apt/lists/snapshot.debian.org_archive_debian_20261125T000000Z_dists_trixie_InRelease | sha256sum -c -
  DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::Retries=3 install -y --no-install-recommends python3 bubblewrap libseccomp2 libsodium23=1.0.18-1+deb13u1 openssl=3.5.9-1~deb13u1
  /usr/bin/python3 -c "import hashlib,json,pathlib,subprocess,sys; print(json.dumps(dict(image=sys.argv[1], inrelease_sha256=sys.argv[2], packages=subprocess.check_output([\"dpkg-query\",\"-W\",\"python3\",\"bubblewrap\",\"libseccomp2\",\"libsodium23\",\"openssl\"], text=True).splitlines(),openssl_binary_sha256=hashlib.sha256(pathlib.Path(\"/usr/bin/openssl\").read_bytes()).hexdigest()),sort_keys=True))" "$0" bfacad4ca61899ce20d4a0d439f29339f66541561b67506364efb88e27dee870 > /runtime.json
' "$image"
docker cp "$vm:/runtime.json" "$work/runtime.json"
docker cp "$vm:/usr" "$work/usr"
docker cp "$vm:/etc/ld.so.cache" "$work/ld.so.cache"
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends bubblewrap
export C0001_RUNTIME_REPORT="$work/runtime.json"
/usr/bin/python3 -B "$inputs/rehearsal.py" context "$role" "$inputs/context.json"
# Binding the package image's /usr read only puts the same PQ-capable CLI at the historical worker's /usr/bin/openssl.
# The namespace maps only this ordinary runner UID to its own root. The three namespace-local
# mapping capabilities allow the unchanged historical worker to open a second user namespace.
# Its own Bubblewrap then drops every capability and enforces the historic socket filter.
sandbox=(/usr/bin/unshare --user --map-root-user --net /usr/bin/bwrap --die-with-parent --new-session
         --unshare-pid --unshare-uts --unshare-ipc --cap-drop ALL
         --cap-add CAP_SETUID --cap-add CAP_SETGID --cap-add CAP_SETFCAP --clearenv
         --ro-bind "$work/usr" /usr --symlink usr/lib /lib --symlink usr/lib64 /lib64 --symlink usr/bin /bin
         --symlink usr/sbin /sbin --dir /etc --ro-bind "$work/ld.so.cache" /etc/ld.so.cache
         --proc /proc --dev /dev --tmpfs /tmp --ro-bind "$inputs" /in --bind "$public" /out
         --setenv PATH /usr/bin:/bin --setenv LC_ALL C --setenv HOME /tmp --setenv OPENSSL_CONF /dev/null
         --setenv PYTHONDONTWRITEBYTECODE 1 --setenv CRYPTOGENESIS_LIBSODIUM /usr/lib/x86_64-linux-gnu/libsodium.so.23 --chdir /tmp)
if [[ $role == receiver ]]; then
    for part in complete missing; do
        test -f "$GITHUB_WORKSPACE/incoming/$part/$part.json"
        cp "$GITHUB_WORKSPACE/incoming/$part/$part.json" "$inputs/$part.json"
    done
    cp "$GITHUB_WORKSPACE/incoming/jobs.json" "$inputs/jobs.json"
    cp "$inputs/complete.json" "$inputs/missing.json" "$inputs/jobs.json" "$public/"
    "${sandbox[@]}" -- /usr/bin/python3 -B /in/receiver.py receive /in/complete.json /in/missing.json /in/source /in/context.json /out/receiver.json --registry /in/jobs.json
else
    "${sandbox[@]}" -- /usr/bin/python3 -B /in/rehearsal.py review "$role" /in/source /in/context.json "/out/$role.json"
fi
