# LIGHT · Reproduction and recovery boundaries

[December 26 native readback](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8098266367)
used the original inactive runtime, five linked public settlements and no
signing keys. The historical v3.3.3 proof path is described
[here](../../browser_visitor_field/H5-RECOVERY.md). Keep that archive private.
The measured December 25 owner module already contained the checkpoint
correction restored in this branch. This difference in checked-in source
does not identify the cause of the disconnect.

## Reproduce without private inputs

Run from the repository root with Python 3.12, OpenSSL 3.5, libsodium and
cryptography 50.0.0. The library path below applies to Linux amd64 Debian.
Use only a trusted local EVP provider. No AWS or external identity is needed.

```sh
set -eu
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
d=research/genesis_test/browser_visitor_service
PYTHONPATH=. python3 -B "$d/test_owner_anchor.py" -v
(cd "$d/renewal_review" && python3 -B -m unittest -v)
python3 -B -m unittest -v qualification.test_fleet.recovery.test_recovery
python3 -B -m qualification.test_fleet.recovery
```

The first exercise certifies six disposable native blocks. It checks
the exact signed statement separately from the retained anchor and requires
the named witnesses. The second checks the recorded six-period incident
shape with synthetic records. The [third](../../../../qualification/test_fleet/recovery/README.md)
uses local locking, two fresh witness processes, a fixed synthetic commitment
and an encrypted backup. It removes only its disposable source directory.
Never insert the field witness set into the drill.

## Restore the operator view

Use the [signed-source procedure](../../../../qualification/test_fleet/README.md)
to install or recheck the console without resetting either network volume.
The [read-only observers](INCIDENT.md) operate only under their original host
locks. A missing journal, unknown request, ambiguous prior claim, stale
checkpoint or incomplete proof forbids automatic replay of an action.
Retain the consumed restore claim. The console cannot reactivate the old signer.

For deployment, the source of authority must survive a complete workstation
loss and exclude every older copy before a replacement can sign. The lab
lock is confined to one Linux filesystem. The retained H5 signer has no
authorized cloud transfer in this release. A live transition also requires
the original controller's consistent four-disk and grant-journal readback,
a current authorized checkpoint, independent STOP and cost coverage, then
trusted public HTTPS and fresh and returning wallet acceptance. No new
payment or original grant retry is part of this procedure.

## Français

Depuis la racine du dépôt, utiliser les mêmes commandes avec
`python3 -B -m qualification.test_fleet.recovery --fr` à la dernière étape.
Les six blocs sont temporaires. L’essai de reprise recrée les témoins à
partir d’une sauvegarde chiffrée et vérifie la continuité sans répéter la
demande en attente. Le verrou ne protège que le système de fichiers local.

Conserver les disques, les journaux et les demandes déjà enregistrées.
Installer la console depuis la source signée, puis vérifier les deux
volumes et les consignes d’arrêt. La console ne transfère aucune clé.
La reprise réelle exige une garde autorisée et exclusive, la concordance
des quatre disques et du journal, une attestation actuelle, les protections
d’arrêt et de coût, puis une vérification HTTPS des deux parcours.
