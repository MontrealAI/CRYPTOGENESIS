# SOVEREIGN Ω · Ubuntu active-roster restart

[English](#english) · [Français](#français)

## English

### Stage the first active-only restart after a certified seat replacement

This route uses the original genesis and sealed consents, the approved active-only topology, the predecessor topology, an independently pinned roster restart manifest and the public backup seals through the checkpoint named by the manifest. The old roster certifies the transition. Keep the outgoing signer and its transport fenced for the restart.

Run the [Ubuntu installer](UBUNTU-TESTNET-SERVICES.md#prepare-the-host-and-public-inputs) in a fresh staging root. Supply the current enrolled identity and leaf, the active topology and its SHA-256, and add these options:

```sh
  --root "$STAGE" \
  --roster-restart "$RESTART_MANIFEST" --roster-restart-sha256 "$RESTART_SHA256" \
  --predecessor-topology "$PREDECESSOR_TOPOLOGY" --restart-seals "$PUBLIC_BACKUP_SEALS"
```

The installer verifies the certified history from genesis, the exact restart checkpoint, the active and retired roster, the predecessor leaf exclusions and the requested role's enrolled transport. It renders the pinned restart arguments into the staged service and records the verified checkpoint in its receipt. Review the staged service and files before applying them in the approved maintenance window. The installer refuses conflicting files in an existing installation.

The enabled peer still checks its own original private native database and retained round certificates against the independent floor before listening or signing. A keyless backup supplies the public staging evidence. Activation requires the operator's eligible, synchronized signer state and exclusive signing custody. The independent observer should verify new certified progress, the next scheduled backup and a keyless restore through the active topology.

### Configure restart supervision

For a new installation with a release that supports supervisor notifications, add `--watchdog-seconds` with an interval measured against the slowest qualified poll on that hardware. The service reports readiness after its first completed operator poll. A stalled poll stops watchdog notifications, allowing systemd to restart the same local role with its existing signer store. The startup timeout is twice the watchdog interval with a three-minute floor. Five starts within six watchdog intervals plus one minute stop the restart cycle for operator inspection. Keep independent checkpoint monitoring active. Local watchdog receipts establish loop health and the observer establishes certified progress.

## Français

### Préparer le redémarrage après le remplacement certifié d’un validateur

Dans un répertoire isolé, utilisez la genèse et les consentements d’origine, la topologie des rôles actifs, la topologie précédente, le manifeste de redémarrage et son empreinte authentifiée indépendamment. Fournissez les certificats publics jusqu’au point de contrôle inscrit dans le manifeste. Ajoutez les paramètres `--roster-restart`, `--roster-restart-sha256`, `--predecessor-topology` et `--restart-seals` à l’installateur avec `--root`.

L’installateur rejoue les certificats et vérifie la liste active, les rôles retirés et l’identité TLS. Il prépare la configuration du service et consigne le point de contrôle vérifié. Examinez la configuration avant de l’appliquer pendant la fenêtre autorisée. Le validateur conserve sa base et ses journaux de signature d’origine et doit atteindre le point de contrôle authentifié avant de signer. Maintenez l’ancien signataire et son accès réseau hors service. L’observateur indépendant vérifie ensuite la progression, la sauvegarde planifiée et la restauration sans clés.

### Configurer la supervision des redémarrages

Pour une nouvelle installation avec une version compatible, ajoutez `--watchdog-seconds` et choisissez l’intervalle en fonction de l’itération la plus lente mesurée sur ce matériel pendant la qualification. Le service se déclare prêt après avoir terminé sa première itération. Si la boucle se bloque, les notifications cessent et systemd peut redémarrer le même rôle local avec son journal de signature existant. Le délai de démarrage vaut deux fois l’intervalle du chien de garde, avec un minimum de trois minutes. Après cinq démarrages sur une fenêtre de six intervalles plus une minute, systemd bloque les tentatives suivantes pour permettre à l’exploitant d’intervenir. Maintenez la surveillance indépendante des points de contrôle. Le chien de garde suit l’état de la boucle locale et l’observateur établit la progression certifiée.
