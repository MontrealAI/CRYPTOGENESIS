**RC4 integration · Intégration RC4**  The changes in field.patch are now
present in the source and the installed TEST distribution. Use the original
RC3 checkout only for the historical comparison below. Do not apply the patch
again to RC4. See [installed checks](../INSTALLED.md#field-review--contrôle-des-preuves).

Les modifications de field.patch font maintenant partie des sources et du
paquet TEST. Gardez la copie RC3 initiale pour la comparaison historique.
Ne réappliquez pas le correctif à RC4.

# SOVEREIGN Ω v8.8.8 · Field review and recovery checks

**Offline, disposable TEST only. Live decision remains HOLD.** No release or
signing authority. The existing RC3 and LIGHT builds remain unchanged.

## What changed

- An artifact cannot also be its own review report. The seven linked reviews
  for a complete operating window must be issued at or after its end.
  A preregistered baseline can still precede the measurements.
- Preparation reports, seat reviews, observations, custody sources and
  handovers require distinct file contents. Renaming a file is insufficient.
  These checks detect identical content. Independent review is still required
  for the truth, originality, dates and relevance of each record.
- The historical v1 reader can pass the same approved snapshot to the native
  witness audit and state observer. The separate v2 full-round mode cannot
  be combined with this option. See the staged field/FIELD.md for both.
- [Cold restart](COLD.md) removes the original process and its disposable
  source directory. Recovery still depends on the guard, backup and a local
  key directory under the same Linux account. Never use live credentials.

## Reproduce

Use trusted Linux amd64, Git, Python 3.12, cryptography 50.0.0, libsodium
and OpenSSL 3.5. Run in a fresh working directory outside both checkouts.
Use a disposable filesystem for temporary data. Authenticate the sources
and review the patch independently before execution. The pins cover only
the files used by the reviewer. They cannot authenticate their own publisher.

- RC3 reference 03aa939030ccaaabec74d6f57c4c86d5eaa39424 (#371).
- LIGHT reference bcf92d99beb1673aee1244bf099a530f7ef39924 (#361).
- Set RC, LIGHT and CHECKS to the absolute paths of those trees and this
  directory. Use a trusted EVP library for the Linux host. The command
  below uses the Debian amd64 path. The isolated bundle supplies the
  relevant subsets as rc3, light and checks respectively.

```sh
set -eu
umask 077
work=$(mktemp -d)
python3 -ISB "$CHECKS/prepare.py" "$RC" "$LIGHT" "$work/staged"
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
export PYTHONPATH="$RC"
(cd "$work/staged/field" && python3 -B -m unittest -v)
(cd "$work/staged/recovery" && python3 -B -m unittest -v check_cold_restart)
```

Expected results are 45 field tests and 4 cold restart tests. The field
suite includes synthetic signatures and mocked native boundaries. Test
counts do not measure the 29 live decisions. The ordinary 620-block
regression can exercise both archive passes with an independent snapshot
pin but cannot qualify the Constitutional Genesis. No Docker, AWS, endpoint,
live wallet, independent host replacement or real 25 TEST grant is tested here.

The original #374 correction was an isolated patch because the Python qualification
modules are inputs to versioned wheels. For the next build, apply the
reviewed field.patch from the repository root with
`git apply -p1 --directory=qualification/v888_evidence --check PATH_TO_PATCH`
first. After review, omit `--check` in a fresh integration checkout. Retain
prior release hashes and qualify the new artifact separately. Never infer
a valid installed release from the staged source checks.

## Français

**Essais hors ligne uniquement. La mise en service reste suspendue.**
La préparation vérifie les empreintes avant et après application du correctif
dans un dossier neuf. Elle ne modifie ni les sources d’origine ni les paquets
installés. Dans l’archive autonome, utiliser les chemins absolus de rc3,
light et checks pour RC, LIGHT et CHECKS, puis exécuter les commandes ci-dessus.

Un rapport ne peut pas reprendre à l’identique la pièce examinée. Les sept
avis couvrant l’essai doivent être émis au plus tôt à la fin de la période.
Les preuves de préparation, d’observation, de garde et de relève doivent
être distinctes. La vérification de l’archive v1 applique la même empreinte
aux deux lectures natives. Elle demeure distincte du contrôle des tours v2.

Les 45 essais du vérificateur et les 4 essais de reprise utilisent des
données fictives. La reprise nécessite toujours le stockage local et le
même compte Linux. Aucune autorité réelle, aucun transfert de garde, aucune
heure de disponibilité publique et aucun paiement réel ne sont établis.
