# Verify the EMERGENCE archive · Vérifier les archives EMERGENCE

The external inventory in this checkout binds 93 original GitHub artifact ZIPs to three release runs on commit `bd17c8cc1ae60bee29af686e71feec09ddf78d02` and the four-job proof run on harness `a42c284972ad45142ea942fc42c38284c8824288`. The inventory records run, job, artifact and source identities. GitHub supplied the original ZIP digests. Obtain a trusted copy of the release revision before relying on the inventory.

L’inventaire conservé dans cette révision relie chacun des 93 fichiers ZIP originaux à son exécution GitHub. Il couvre les essais de publication, les cérémonies à quatre et sept validateurs, les deux essais Arm64 et les quatre tâches de preuve. Obtenez la révision de référence par un canal de confiance. La vérification lit les archives sans exécuter leur contenu.

[Download original archives · Télécharger les archives originales](https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/emergence-evidence-bd17c8c/EMERGENCE-hosted-originals.zip) · [Inventory · Inventaire](../evidence/emergence-hosted-inventory.json)

```sh
python3 -m qualification.hosted_archive verify EMERGENCE-hosted-originals.zip
```

The complete archive is 158,513,920 bytes. SHA-256 is `41889955bb00717a3ba7a969ba463e2dbf57e334ce78157156a878a15284118b`. To assemble it from GitHub Actions while originals remain available, use a GitHub CLI session with artifact read access.

```sh
python3 -m qualification.hosted_archive fetch originals
python3 -m qualification.hosted_archive pack originals EMERGENCE-hosted-originals.zip
```

The proof ZIPs, original run metadata and complete receipt also ship directly in Git. Reproduce the receipt against the publisher’s Git object as described in the proof instructions. The four original jobs performed the full kernel replay. The offline receipt checker re-examines their preserved inputs, outputs, identities and digests.

Les quatre archives de preuve, les métadonnées et le résultat détaillé sont aussi disponibles dans Git. Les instructions ci-dessous permettent de vérifier le résultat hors ligne avec une copie locale de la révision de l’éditeur. Cette vérification documentaire complète la relecture par Lean et nanoda consignée dans les archives.

[Proof reproduction · Reproduction des preuves](EMERGENCE-PROOF-REPLAY.md) · [Original proof ZIPs · Archives de preuve originales](../evidence/emergence-proof-originals/) · [Complete receipt · Résultat complet](../evidence/emergence-proof-complete.json)
