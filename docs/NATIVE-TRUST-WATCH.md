# Watch an independently pinned native trust inventory

`qualification.native_trust_watch` records the active native authorization, validator and governor policies, grouped wallet and prepared recovery policies, and compute and EVM profiles from an independently pinned checkpoint. The watch also records the local verification backend version and its selected OpenSSL executable digest when available. Public enrollment names and policy commitments appear in the evidence. Raw credentials stay out of it.

Use a fresh private directory and an independently retained `chain_id`, `height`, `block_id` and `state_root` for each checkpoint. The verifier replays the certified native history including the last accepted checkpoint, then writes a content-addressed receipt and atomically advances the cursor. Supply the previously retained receipt digest via `--expected-latest` when resuming from an independently checked operator record. A repeated pin returns the existing receipt. To repeat verification against source bytes, use a fresh state directory. The per-run replay budget defaults to 128 seals and is selectable for each authorized run. The observer uses a streamed disk index and starts replay from genesis.

```sh
python -m qualification.native_trust_watch observe --state watch-state \
  --genesis /path/to/genesis.json --seals /path/to/seals --pin /path/to/retained-head.json
python -m qualification.native_trust_watch show --state watch-state --receipt "$RECEIPT_SHA256"
```

Export the receipt SHA-256 through the independently trusted checkpoint channel. A local receipt links exact bytes and the prior observation. Operator identity, private custody, peer transport, witness administration, external devices, interoperability and release signing have separate trust and qualification requirements. Section changes are advisory. Authorization, deployment, signing and protocol admission remain with the enrolled parties.

## En français

L’observateur rejoue l’historique à partir d’un point de contrôle natif obtenu par un canal indépendant. Il consigne les politiques des validateurs, gouverneurs et portefeuilles, les profils de calcul actifs et la version du vérificateur local, sous forme de reçus liés par des empreintes. Utilisez `--expected-latest` à la reprise avec la dernière empreinte conservée séparément. Pour relancer le rejeu depuis les fichiers sources, créez un nouveau dossier d’observation. Les changements signalés appellent une revue par les responsables habilités. Le service ne détient aucune clé de signature.
