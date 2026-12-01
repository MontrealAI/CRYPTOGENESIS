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

Run on Linux x86-64 with GCC, G++, Make, bubblewrap, libseccomp and OpenSSL development files. The AVX2 cross-check requires AES, AVX2, PCLMULQDQ and BMI2. The portable reference-only ledger bridge does not require the AVX2 cross-check.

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

## Français

Le laboratoire prépare des signatures FAEST-128f v3 pour les essais sans valeur financière. Les versions de référence et AVX2 ont reproduit chacune les 100 vecteurs officiels. Les deux sens de vérification ont accepté six signatures fraîches au total et confirmé 24 rejets attendus. Les versions proviennent de la même soumission au NIST. La garde des clés, les canaux auxiliaires, la résistance aux fautes et l'examen indépendant restent à qualifier. [Résultats](../evidence/continuum-faest-roundtrip.json)
