# Governed native migration

A valueless operator can opt in to governed intake with `qualification.live_peer run --governed-migration` and submit an already signed envelope with `qualification.live_peer submit --governed-migration --role-directory ROLE signed-envelope.json`. The normal operator mode admits signed transfers only. The governed mode admits transfers, owner recovery and rotation, validator rotation and replacement, reserve admission, and family retirement. The normal ledger checks current nonce, ownership, proofs of possession and the required validator approvals before a peer offers the body for consensus. A local receipt records admission. A native quorum and its applicable round certificate establish finality.

A timeout may use an ordinary route or a two-family prepared retirement route derived from the exact certified parent. It advances the round and conveys no transaction authority. Proposals, votes and the native certificate still require the exact pair for that candidate. Durable votes and locks remain bound to the existing parent and roster. The governed seal adds the independently replayable timeout policy to this profile. Install a compatible revision on the operating quorum before the first governed seal. Existing historical seal verification remains supported.

The rehearsal submits each intent after peer startup through the same private mailbox. Each role signs the real ledger and round messages with disposable research credentials. The controller stops the scheduled proposer and disables the affected suite at every restarted signer in each modeled retirement. Direct peer reads supply pending intents, authenticated proposals and catch-up. The preliminary seven-second round setting repeatedly reached the last allowed round with unavailable peers. Governed mode gives these reads and phase packets an 18-second laboratory interval. Individual role directories are on one machine. Physical key unavailability and cross-provider failover need their own evidence. The source also exercises an additional loss at the terminal state and checks that admission alone cannot advance the certified head.

## Reproduce

Stage the pinned reference SQIsign and FAEST inputs and the CMake runtime described in the reserve runbooks. Use fresh output directories.

```sh
python -m qualification.live_migration_campaign --validators 4 --first lattice --second hash-based \
  --sqisign-archive "$SQISIGN_ARCHIVE" --faest-archive "$FAEST_ARCHIVE" \
  --cmake-root "$CMAKE_ROOT" --output runs/governed-four
python -m qualification.live_migration_campaign --validators 7 --first hash-based --second isogeny-research \
  --sqisign-archive "$SQISIGN_ARCHIVE" --faest-archive "$FAEST_ARCHIVE" \
  --cmake-root "$CMAKE_ROOT" --output runs/governed-seven
```

Replay a public directory using `--verify DIR --chain-id GENESIS_PIN --tip TRUSTED_TIP` and the same pinned verifier inputs. Obtain the two pins independently of the archive in an operational ceremony. Keep the local role journals and checkpoints through restarts. The TLS trust lifecycle and the ledger migration lifecycle use separate authorities. [TLS renewal](EMERGENCE-TRANSPORT-RENEWAL.md) · [Native deployment](CONTINUUM-NATIVE-DEPLOYMENT.md)

## Public history monitoring and export

Add `--monitor` to a rehearsal to exercise live terminal export using the independently built public-only reserve verifiers. The observer checks a retained certified prefix, reads the successor from all available roles, compares independently verified commitments and exports the signed public archive. A stale or wrong checkpoint is refused before querying peers. The standalone `python -m qualification.native_monitor --help` command requires an enrolled TLS observer leaf, exact topology digest, genesis and independently supplied checkpoint. It reads the network and writes a new public output directory without opening validator or owner wallets.

The report records which peers served verifiable certificates, which proofs failed validation, and where no successor was observed. If two different valid successors are received for one parent, the observer stops at the parent and saves both proofs. Silence is an observation at the selected endpoints. Maintain a separate witness or custodian trust floor for restoring private validator state.

## Français

Le mode de migration reçoit des enveloppes déjà signées par les rôles autorisés. Le rejeu vérifie chaque certificat au regard de l’état précédent. L’observateur mTLS vérifie l’historique public depuis un point de contrôle approuvé et peut exporter les certificats avec les vérificateurs de réserve en lecture seule. Les essais utilisent des actifs sans valeur et un seul hôte.
