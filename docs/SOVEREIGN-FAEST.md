# FAEST-128f v3 replacement reserve laboratory

The experiment qualifies the FAEST-128f v3 wire format for disposable replacement trials. The Round 3 submission specifies a 32-byte public key, a 32-byte secret key and a 5,170-byte detached signature. FAEST uses a symmetric one-way construction with AES and a VOLE-in-the-head proof. SQIsign relies on supersingular isogenies and ML-DSA uses module lattices. The portfolio still depends on sound hashing, entropy, implementations, hosts and custody. [FAEST specification and source distribution](https://faest.info/resources.html) · [Parameter sizes](https://faest.info/software.html) · [NIST Round 3](https://csrc.nist.gov/projects/pqc-dig-sig/round-3-additional-signatures)

## Evidence

| Check | Executed result |
| --- | --- |
| Published known answers | The NIST reference and AVX2 implementations each regenerated all 100 pinned records byte for byte. |
| Fresh interoperability | Both directions accepted three fresh detached signatures and rejected twelve controls each. The controls cover a different generated key, a changed message, a changed signature and a truncated signature. |
| Provenance | Both implementations came from the same pinned NIST submission. C reference and optimized C++ provide different implementation paths within the same submitter provenance. |
| Entropy and isolation | Every disposable operation ran with an isolated, socket-denying sandbox. The bridge obtained entropy from Linux `getrandom`, completed partial reads and terminated on failure. The deterministic KAT generator ran in a separate executable. |
| Timing | The report records three wall-clock samples per direction through the process-based bridge. Each measurement includes sandbox startup and file transport. |

The published evidence binds the source archive, official vector file, local harness and native executables. The bridge uses the upstream submission's algorithms and `message || signature` envelope and presents the detached bytes to its Python caller. The source distribution retains its notices. The submitted reference files identify MIT licensing. Review the actual optimized source, third-party notices and NIST intellectual-property statements before packaging anything beyond this lab. [Exact measurement](../evidence/continuum-faest-roundtrip.json) · [Reference source](https://github.com/faest-sign/faest-ref)

The raw-key bridge is scoped to isolated valueless qualification. Independent cryptographic and implementation review, parameter selection, protected operator custody and side-channel and fault resistance remain admission gates.

## Reproduce

Run on Linux x86-64 with GCC and G++ 14, Make, bubblewrap, libseccomp and OpenSSL development files. The AVX2 cross-check requires AES, AVX2, PCLMULQDQ and BMI2. Run the reference-only bridge for the ledger qualification.

```sh
python -m qualification.faest_bridge --fetch --archive runs/pq-sources/faest.zip \
  --samples 3 --output runs/faest-roundtrip.json
```

The fetched ZIP is accepted only if it matches SHA-256 `cd3d2228db4244a825e8931daf90c1ca6f795184339358f1b32c4f14fd64bc48`. The exact publisher mirror is available through the same pinned acquisition. With `--fetch` omitted, use a separately obtained copy of the same ZIP. [Official NIST archive](https://csrc.nist.gov/csrc/media/Projects/pqc-dig-sig/documents/FAEST_round3.zip)

The ledger qualification adapter uses the reference executable:

```python
from pathlib import Path
from qualification.faest_bridge import open_bridge

with open_bridge(Path("runs/pq-sources/faest.zip")) as bridge:
    public, secret = bridge.keygen()
    message = b"CRYPTOGENESIS/disposable-qualification"
    signature = bridge.sign(secret, message)
    assert bridge.verify(public, message, signature)
```

## Arm64 portability

The optional runner cross-compiles the pinned reference implementation into a static Armv8-A ELF with its bundled hash code. An isolated QEMU runtime verified 100 published signatures and accepted six fresh signatures across both directions with the x86-64 reference build. It rejected all 24 controls. [Reference Arm64 evidence](../evidence/continuum-faest-arm64.json)

The submitted optimized AArch64 C++ build initially reached the earlier 180-second compilation limit. The follow-up used `-O1`, kept the Arm crypto extensions, and linked against the supplied cross-toolchain sysroot. The optimized Arm build verified the same 100 published signatures. Fresh checks between that build and the x86-64 reference accepted six signatures and rejected all 24 controls. The published Rust crate describes compatibility with FAEST v2. An independently authored v3 verification path remains open. [Optimized Arm64 evidence](../evidence/unification-faest-arm64-optimized.json) · [Rust crate](https://docs.rs/faest/0.3.0/faest/)

Use trusted Debian 13 GCC 14 and binutils packages extracted into a private toolchain directory. The toolchain uses `gcc-14-aarch64-linux-gnu`, `cpp-14-aarch64-linux-gnu`, `binutils-aarch64-linux-gnu`, `libc6-dev-arm64-cross`, and their cross-runtime dependencies. The optimized build also needs `g++-14-aarch64-linux-gnu` and its target C++ development libraries. `ARM_EMULATOR` points to the host's trusted `qemu-aarch64` user-mode executable. The report records each resulting binary and the emulator digest.

```sh
python -m qualification.faest_arm64 --archive runs/pq-sources/faest.zip \
  --arm-toolchain "$ARM_TOOLCHAIN" --arm-emulator "$ARM_EMULATOR" \
  --samples 3 --output runs/faest-arm64.json

python -m qualification.faest_arm64 --archive runs/pq-sources/faest.zip \
  --arm-toolchain "$ARM_TOOLCHAIN" --arm-emulator "$ARM_EMULATOR" \
  --implementation optimized --samples 3 --output runs/faest-arm64-optimized.json
```

## Native Arm64 qualification

The native job builds both submitted variants directly on a Linux AArch64 runner. It enforces matching host, sandbox and executable architectures. It checks all 100 official signatures per variant and tests both directions with fresh disposable keys. The qualification artifact identifies the exact commit, the toolchain, the source archive, the vector file, and the executables. Temporary operation files live separately from the read-only executable. [Hosted workflow](../.github/workflows/native-arm-reserves.yml)

```sh
mkdir -p runs
sh qualification/build-pq-toolchain.sh runs/pq-toolchain.iid
python -m qualification.faest_native_arm --fetch --archive runs/pq-sources/faest.zip \
  --docker-image "$(cat runs/pq-toolchain.iid)" --samples 3 --output runs/faest-native-arm64.json
```

The job accepts an AArch64 Linux host with NEON, AES and PMULL. A hosted result establishes native guest execution against the exact input pins. It leaves physical-key custody, certification of a chosen operating platform, analysis of side channels and faults, and independent production approval open.

## Français

Le laboratoire prépare des signatures FAEST-128f v3 pour les essais sans valeur financière. Les versions de référence et AVX2 ont reproduit chacune les 100 vecteurs officiels. Les deux sens de vérification ont accepté six signatures fraîches au total et confirmé 24 rejets attendus. Les versions proviennent de la même soumission au NIST. La garde des clés, les canaux auxiliaires, la résistance aux fautes et l'examen indépendant restent à qualifier. [Résultats](../evidence/continuum-faest-roundtrip.json)

Les versions de référence et optimisée Arm64 exécutées sous QEMU ont chacune vérifié 100 signatures officielles. Pour chaque version Arm64, les deux sens d'interopérabilité avec la référence x86-64 ont accepté six signatures fraîches et rejeté les 24 contrôles. Un contrôle distinct exécute les variantes directement sur une machine virtuelle AArch64. La garde matérielle des clés et l'examen indépendant du code v3 demeurent ouverts. [Référence Arm64](../evidence/continuum-faest-arm64.json) · [Variante optimisée Arm64](../evidence/unification-faest-arm64-optimized.json)
