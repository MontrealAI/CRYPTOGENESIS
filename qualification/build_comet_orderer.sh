#!/bin/sh
# Build the optional CometBFT tool and proof verifier from immutable inputs.
set -eu

usage() {
    printf '%s\n' 'Usage: sh qualification/build_comet_orderer.sh OUTPUT_DIR' >&2
    printf '%s\n' 'Requires Linux amd64 or arm64, Git, curl, Python 3, sha256sum, and access to GitHub and the Go module proxy.' >&2
    exit 2
}

[ "$#" -eq 1 ] || usage
project=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
out=$1
[ "$(uname -s)" = Linux ] || usage
case "$(uname -m)" in
    x86_64)
        architecture=amd64
        go_zip_sha=fa1f92e41b70c6649bd78b1ab98b940f19adf3e71aeb0bcb5a177bcc25699df5
        go_module_sum='h1:/yCM7qVQu6sYYUewQ39rtTtRMYMHdbP9oNjgp+lEV9w='
        ;;
    aarch64|arm64)
        architecture=arm64
        go_zip_sha=3cfc9c4e6df7487d753692a704ac81e25fc07b0be4cd02d59c2f9884c1d114cf
        go_module_sum='h1:UHSk3bG/La7y0Yct6mGksNBsq5i/8jxM+TAKPjB6jUM='
        ;;
    *) usage ;;
esac

go_release=1.26.5
comet_release=v0.40.0
comet_revision=0880b4d378f347ab16e54ec677ff50d803f37d62
go_module="v0.0.1-go${go_release}.linux-${architecture}"
umask 077
mkdir -- "$out"
out=$(CDPATH='' cd -- "$out" && pwd)
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT HUP INT TERM

if [ -n "${COMET_TOOLCHAIN_ZIP:-}" ]; then
    cp -- "$COMET_TOOLCHAIN_ZIP" "$scratch/toolchain.zip"
else
    curl --fail --location --silent --show-error --retry 2 --max-time 180 \
        "https://proxy.golang.org/golang.org/toolchain/@v/${go_module}.zip" \
        --output "$scratch/toolchain.zip"
fi
printf '%s  %s\n' "$go_zip_sha" "$scratch/toolchain.zip" | sha256sum --check --status

# Check the normalized content hash independently recorded by Go's checksum
# database. Only the exactly pinned archive is ever unpacked or executed.
python3 - "$scratch/toolchain.zip" "$go_module" "$go_module_sum" "$out/go" <<'PY'
import base64
from hashlib import file_digest, sha256
from pathlib import Path, PurePosixPath
import shutil
import sys
from zipfile import ZipFile

archive, version, expected, destination = sys.argv[1:]
prefix = f"golang.org/toolchain@{version}/"
target = Path(destination)
target.mkdir(mode=0o700)
digest = sha256()
with ZipFile(archive) as source:
    files = [item.filename for item in source.infolist() if not item.is_dir()]
    if len(files) != len(set(files)):
        raise SystemExit("duplicate Go toolchain archive entries")
    for name in sorted(files):
        if not name.startswith(prefix) or ".." in PurePosixPath(name).parts:
            raise SystemExit("unexpected Go toolchain archive layout")
        with source.open(name) as stream:
            digest.update((file_digest(stream, "sha256").hexdigest() + "  " + name + "\n").encode())
    if "h1:" + base64.b64encode(digest.digest()).decode() != expected:
        raise SystemExit("Go checksum database hash does not match the toolchain")
    for name in files:
        output = target / name.removeprefix(prefix)
        output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with source.open(name) as stream, output.open("xb") as result:
            shutil.copyfileobj(stream, result)
        if name.removeprefix(prefix).startswith(("bin/", "pkg/tool/")):
            output.chmod(0o700)
PY

source="$scratch/comet"
git init --quiet "$source"
git -C "$source" fetch --quiet --no-tags --depth=1 https://github.com/cometbft/cometbft.git \
    "refs/tags/$comet_release:refs/tags/$comet_release"
git -C "$source" checkout --quiet --detach "$comet_release"
test "$(git -C "$source" rev-parse HEAD)" = "$comet_revision"
test -z "$(git -C "$source" status --porcelain)"

go="$out/go/bin/go"
export GOTOOLCHAIN=local GOWORK=off GOENV=off CGO_ENABLED=0 GOFLAGS="" GOEXPERIMENT=""
export GOPROXY=https://proxy.golang.org GOSUMDB=sum.golang.org GOPRIVATE="" GONOSUMDB=""
export GOMAXPROCS="${COMET_BUILD_JOBS:-4}" GOAMD64=v1
unset GOOS GOARCH GOROOT GOARM64
test "$("$go" version)" = "go version go$go_release linux/$architecture"
(
    cd "$source"
    "$go" build -mod=readonly -buildvcs=true -trimpath -o "$out/cometbft" ./cmd/cometbft
    "$go" mod verify
)
(
    cd "$project/qualification/comet-orderer"
    "$go" build -mod=readonly -buildvcs=false -trimpath -o "$out/bridge-helper" .
    "$go" mod verify
)
(
    cd "$out"
    {
        printf 'comet_release=%s\ncomet_revision=%s\ngo_archive_sha256=%s\ngo_module_sum=%s\n' \
            "$comet_release" "$comet_revision" "$go_zip_sha" "$go_module_sum"
        "$go" version -m cometbft bridge-helper
    } > provenance.txt
    sha256sum cometbft bridge-helper provenance.txt > SHA256SUMS
    sha256sum --check SHA256SUMS
)
