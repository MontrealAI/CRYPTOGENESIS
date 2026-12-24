# Community TEST 00001 — public source kit

**Inactive release input, not live deployment.** The kit carries reviewed public source and the exact already-published inactive stock tar. It never reads a vault, original-chain database, environment credentials or local working-tree files. It does not start a network, issue TEST or supply operational authority.

## English

On a supported working machine with Git, Python 3 and Docker Engine, use the [existing publisher verification procedure](../../docs/COMMUNITY-TEST-00001-REPRODUCTION.md) to independently authenticate both stock release artifacts. The builder checks the published outer digest; this is not a substitute for publisher attestation. Obtain the exact reviewed public source commit separately from the [evidence register](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188). Fetch that commit into a clean repository. The tool reads only its committed paths, not the checkout contents. Supply a new output path.

```sh
python3 deploy/community-test-public-kit/package.py build . "$REVIEWED_COMMIT" /path/to/community-00001-TEST.tar /path/to/public-source-kit.tar
```

Compare the printed digest with independently reproduced or authenticated release evidence; do not trust an archive's self-declared hash. Verify without extracting or executing its contents:

```sh
python3 deploy/community-test-public-kit/package.py verify /path/to/public-source-kit.tar "$EXPECTED_KIT_SHA256" "$REVIEWED_COMMIT"
```

The equivalent Docker verifier can be built using the small context in this directory and run with network disabled:

```sh
docker build -t community-test-public-kit-verifier deploy/community-test-public-kit
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges --mount type=bind,src=/absolute/path/public-source-kit.tar,dst=/kit.tar,readonly community-test-public-kit-verifier /kit.tar "$EXPECTED_KIT_SHA256" "$REVIEWED_COMMIT"
```

A PASS means the kit and its entries match, not that the public chain is live or that the commit has been authorized for deployment. The exact approved provider/operator orchestration, authenticated state and custody, public endpoint and current-head recovery must be qualified separately. See the [portable launch handoff](../../docs/COMMUNITY-TEST-00001-PORTABLE-HANDOFF.md).

## Français

**Entrée de publication inactive, non déploiement réel.** Authentifier indépendamment les deux artefacts de publication selon le [guide de reproduction](../../docs/COMMUNITY-TEST-00001-REPRODUCTION.md), puis récupérer la révision publique exacte approuvée dans le [registre des preuves](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188). Le constructeur lit uniquement les chemins versionnés de cette révision; il ne lit ni coffre, ni état réel, ni données non versionnées. Utiliser un nouveau chemin de sortie. Comparer l'empreinte à une preuve indépendante; vérifier le paquet sans extraction ni exécution. Les commandes ci-dessus sont identiques pour les deux langues.

Le vérificateur Docker est isolé du réseau, sans privilèges supplémentaires et en lecture seule. PASS confirme l'identité des entrées, non l'autorisation ni la disponibilité de la chaîne publique. L'orchestration, la garde, l'état autorisé et la reprise réelle restent des qualifications distinctes. Consulter le [dossier de déploiement portable](../../docs/COMMUNITY-TEST-00001-PORTABLE-HANDOFF.md).

## Public runtime handoff / Correspondance des artefacts d’exécution publics

Create one reviewed, public-only inventory **per role** from the exact authenticated field payload and another from a clean independent build. Keep private operator inputs, live state, credentials, host addresses and environment-specific paths outside both inventories. A human reviewer must approve the public-only file selection; a file extension or filename does not establish that a file is safe to publish. The inventory describes only public bytes and is not deployment authorization. The artifact SHA-256 identifies its independently authenticated container/archive; compare the public executable file inventory even when the enclosing archive formats differ.

Schema (`source_revision` is a full Git SHA; all SHA-256 values are 64 lowercase hex digits):

```json
{"schema":"community-public-runtime-inventory/1","source_revision":"<40-hex-reviewed-commit>","artifact_sha256":"<64-hex-public-artifact-digest>","role":"validator","files":{"runtime/example.py":{"sha256":"<64-hex-file-digest>","bytes":123}}}
```

To generate an inventory from an immutable, already authenticated **public-only tar**, supply explicit publicly reviewed member names. This is not a secret detector and must not be pointed at a private deployment package. It hashes selected regular archive members without extraction or execution and refuses missing, duplicate or nonregular selected members. Repeat `--member` for every equivalent executable file, using the same reviewed list for both artifacts. The output path must not already exist.

```sh
python3 deploy/community-test-public-kit/release_evidence.py inventory \
  public-payload.tar "$PUBLIC_ARTIFACT_SHA256" "$REVIEWED_COMMIT" validator \
  field-public.json --member runtime/example.py
```

Obtain both inventory digests independently from the authenticated handoff, then compare:

```sh
python3 deploy/community-test-public-kit/release_evidence.py compare \
  field-public.json "$FIELD_PUBLIC_INVENTORY_SHA256" \
  rebuild-public.json "$REBUILD_PUBLIC_INVENTORY_SHA256"
```

Exit 0 / `MATCH` means the same source revision, role, exact inventory paths, byte counts and file digests. Exit 1 / `HOLD` means the inventories differ; exit 2 means invalid or untrusted input. No path names or file contents are printed. A mismatch is a review gate, not a reason to modify operational state or weaken authorization. The command never downloads, executes, launches or signs anything. Verify publisher provenance and all relevant roles separately, and record actual clean-machine deployment, live settlement, cost protection, recovery, and observed uptime separately. No synthetic result proves a working live service.

**Français.** Préparer deux inventaires publics examinés pour chaque rôle, provenant respectivement de l'artefact authentifié sur le terrain et d'une reconstruction indépendante. Exclure entièrement les secrets, les données réelles, les adresses et la configuration privée. L'identité d'un fichier seule ne prouve pas qu'il peut être publié. Obtenir les deux empreintes par un canal indépendant, puis utiliser la commande ci-dessus. `MATCH` (code 0) signifie que la révision, le rôle, les chemins publics, les tailles et les empreintes correspondent. `HOLD` (code 1) indique une différence; le code 2 indique une entrée invalide. L'outil ne télécharge, n'exécute, ne démarre et ne signe rien. Ce résultat n'accorde aucun pouvoir opérationnel et ne prouve pas un déploiement réel; vérifier séparément l'authenticité de publication, la reprise, le coût et la disponibilité observée.
