# Native developer execution · Linux x86-64

**Optional offline TEST installation.** Use a separate private environment.
The ordinary wallet and keyless NODE reader need no developer extras.
No credentials, account, RPC endpoint, standing service or external access
are required during installation. Never import a live wallet or mix origins.

### Why this layout matters

The normal Prague worker uses ethereum-execution 1.17.0. The warm Prague
and Osaka fork worker requires 2.20.0 and authenticates its own package
tree. When 1.17.0 and the engine share the same package directory, the
installed fork process can resolve 1.17.0 before its separate 2.20.0 tree.
A source checkout need not reproduce this collision.

The installer keeps the unchanged RC9 distribution in the virtual environment.
It places 1.17.0 in a subdirectory exposed by a one-line path file. The
isolated fork worker starts without site processing and uses only the engine
and its original, separately authenticated 2.20.0 tree. No worker or signature
rule changes. Four real read-only execution checks compare gas, output, logs
and effects at both sides of the transition. They also check the pre-Osaka
reversion. No chain or keys are created.

### Prepare the optional dependency cache

Use trusted Linux x86-64 with glibc 2.34 or newer, CPython 3.12 with venv,
pip 26.3, OpenSSL 3.5,
libsodium and libseccomp. Authenticate the kit and extract it before using
any included code. In its root set CACHE to a new private directory outside
the kit. A connected build machine can download the hash-pinned wheels
once. Alternatively supply an existing verified cache and skip this step.
The two dependency sets share files. Keep their lockfiles separate.

```bash
set -euo pipefail
umask 077
mkdir -m 700 "$CACHE"
for lock in compute/prague-linux-x64.txt compute/fork-linux-x64.txt; do
  python3.12 -Im pip download --only-binary=:all: --no-deps --require-hashes \
    -d "$CACHE" -r "$lock"
done
```

### Install without the network

Set DEST to an absent path outside the kit. Use a clean environment and
a local cache. Only the 25 distinct verified wheels are staged. The installer
refuses missing inputs, wrong runtime versions, reused destinations and
mixed lockfiles. A failed installation carries no approval. Preserve its log.
Use a fresh destination for the next run.

```bash
set -euo pipefail
umask 077
python3.12 -IB compute/install_compute.py ./*.whl "$CACHE" "$DEST"
"$DEST/bin/python" -IB compute/verify_profiles.py
"$DEST/bin/python" -IB check_desktop.py ./*.whl
```

A successful probe covers only the three named execution profiles and four
static cases. The public service, universal compatibility and the separate
direct-call experiment remain outside this installation. Never use a
rehearsal as the operating Genesis.

### Français

**Installation facultative pour développeurs.** Sur Linux x86-64 (glibc 2.34 ou ultérieure) avec
Python 3.12, vérifier l’archive avant son extraction. La première commande
prépare un cache de dépendances sur une machine connectée. Transférer ce
cache vers la machine isolée. La seconde commande installe et vérifie les
deux versions sans réseau, dans un nouveau dossier privé. L’installation
ordinaire du portefeuille et du lecteur ne change pas. Les quatre contrôles
mesurent les résultats et le gaz des moteurs Prague et Osaka. Aucune clé,
aucun compte, aucune mise en service ni autorité financière.
