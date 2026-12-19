# Unsigned TEST desktop package

For engineering qualification only. Keep the u1 preview and its data in place.
The new package has its own ID, /opt tree and per-user state directory
`~/.sovereign-node-test-mirror`. No maintainer scripts, startup entries or
services are installed. Removing the package keeps the user's directory intact.

Build as an ordinary user in an isolated Debian 13 x86-64 builder with
dpkg-deb, Node.js 24.24.0, OpenSSL 3.5.10, libsodium23 and a managed standalone
CPython 3.12.16 environment containing the exact versions in requirements.txt.
Use a fresh public TEST assembly from the sibling assemble.py. Never point the
builder at a volunteer's state, a profile, an existing installation or a private
archive. The builder copies the assembly and selected runtime files. It neither
downloads dependencies nor invokes package installation scripts.

From this directory, with ASSEMBLY set to the absolute assembly path and OUT to
an absolute path which does not exist yet, run these engineering checks.

```sh
set -eu
python -I -B build.py "$ASSEMBLY" "$OUT"
(cd "$OUT" && sha256sum --check SHA256SUMS)
check=$(mktemp -d)
dpkg-deb --extract "$OUT"/*.deb "$check"
(cd "$check" && sha256sum --quiet --check opt/sovereign-node-test-mirror/FILES.sha256)
```

Run a second build from identical inputs in another fresh output directory and
compare SHA256SUMS. The package uses fixed timestamps, modes and ownership.
FILES.sha256 lists runtime, assembly and desktop assets relative to the extracted
root. SHA256SUMS covers that inventory, the package and the CycloneDX component
list. The list describes Python distributions, npm packages and primary runtime
versions. It does not enumerate all statically linked code or OS libraries.
These checksums detect changes given a trusted reference. They provide no
publisher authentication.

The launcher expects xdg-open, a desktop session and a default browser.
The build checks selected ELF glibc version requirements, starts the packaged
runtimes and checks imports. Extraction and headless API checks do not qualify
Ubuntu 24.04 desktop installation. Before distribution, verify upstream input
hashes and license coverage, authorize signing, and exercise signed packages on
clean and pre-provisioned targets including first launch, update and removal.
