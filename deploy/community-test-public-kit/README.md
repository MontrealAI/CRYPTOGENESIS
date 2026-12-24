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
