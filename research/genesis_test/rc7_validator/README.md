# SOVEREIGN Ω NODE ∞ · 8.8.8rc7 · Linux x86-64 · unsigned TEST

**Local validator rehearsal only. Public commissioning remains on hold.**
The four validators run the installed native round protocol and process signed transactions. A fifth peer joins through a governed replacement. All roles share one administrator. This kit cannot join LIGHT, enroll a public validator, authorize an institutional action, or activate financial SOV. Never supply real credentials, a production database or a live wallet. Preserve the original 25 TEST request without a retry.

## Install and rehearse

Use an ordinary user on Debian 13 x86-64 with CPython 3.12.16, OpenSSL 3.5 with both native PQ providers, libsodium23, local SQLite with durable locking, IPv4 loopback and Linux Unix domain sockets with peer credentials. The application includes the pinned RC7 TEST runtime, browser files, Kubo 0.43.2, licenses and test helpers. No pip, npm, Docker, provider account or download at installation. Keep the interpreter and OS libraries installed. Allow space for the application, encrypted backups, journals and three temporary Kubo stores.

Obtain the **inner** application SHA-256 independently from the exact reviewed build before running any Python code. In a private folder set PIN to those 64 lowercase hexadecimal digits. This command installs into a new path and rehearses using disposable credentials.

```bash
set -eu
umask 077
ulimit -c 0
kit=SOVEREIGN-Validator-8.8.8rc7-Linux-TEST.pyz
dest="$HOME/omega-rc7-validator"
printf '%s  %s\n' "${PIN:?trusted SHA-256 required}" "$kit" | sha256sum --check --strict -
python3.12 -ISB "$kit" "$dest" --qualify
```

Omit `--qualify` to install and check providers without starting the fleet. Installation refuses a reused directory. Preserve any failed directory for investigation. Move the installer away after success. Keep program files private and state outside the installation. The inventory catches accidental changes and cannot authenticate itself against a hostile local administrator.

| Profile | Command after installation | Authority |
| --- | --- | --- |
| Runtime | `python3.12 -ISB "$dest/node.py" doctor` | Verify installed bytes and providers using temporary test keys |
| Validator rehearsal | `python3.12 -ISB "$dest/node.py" qualify --proof "$HOME/omega-public"` | Start fresh native peers, sign, replace, stop and retain only public TEST proofs in a new folder |
| Wallet | `python3.12 -ISB "$dest/node.py" wallet "$HOME/omega-wallet-test"` | Open an isolated local TEST wallet. Keep the printed launch link private. Use Ctrl+C to exit |
| Observer | `python3.12 -ISB "$dest/node.py" observer "$HOME/omega-public" "$ANCHOR" --restore "$HOME/omega-cold"` | Verify historical finality and restore a new keyless SQLite store |
| IPFS | `python3.12 -ISB "$dest/node.py" replicate "$HOME/omega-public" "$ANCHOR" "$HOME/omega-replica"` | Recheck the proof, use a private three-peer swarm, remove the temporary provider, cold-start the replica and check a fresh download |

Retain the qualification output and its `ipfs.anchor_sha256` independently. This is ANCHOR for the public evidence from that run. A second machine needs that independent pin, the same verified software, and the eight public JSON files. Copy no validator keys or vote databases. Never infer current freshness or authority from a historical receipt.

## What to check

The supervised peer starts with two voters available. A restored encrypted WALLET signs a seven-atom transfer. A forced process loss after durable intake triggers restart on the same journals. The queue commitment and wallet transaction ID use different encodings. The test validates both against the original envelope, then requires one settlement. After witness renewal at the same height, the native founder role approves a specific replacement. Two governors are refused. Three governors and incoming possession are required. The retired credential loses its vote. The incoming peer synchronizes the prefix, signs a new transfer with two survivors and a returning member catches up. The desktop wallet history reader verifies the original receipt. Look for height 4, 10^18 atoms, one supervisor restart, one replacement and a keyless cold readback.

The individual service commands accept an externally provisioned disposable TEST home and an independently supplied SHA-256 of profile.json. See the provisioning routine in rehearsal.py for the exact format. Use a mode-0700 role directory, separately pinned chain, CA and topology, signed consent bundle, private mTLS leaf and one authenticated local broker route per family. The operator must arrange broker availability, state retention, external fencing, fresh witnesses and a trusted clock. The harness supplies temporary software devices. They cannot establish independent production custody.

```bash
python3.12 -ISB "$dest/node.py" discover "$ROLE_HOME" "$PROFILE_PIN"
python3.12 -ISB "$dest/node.py" supervise "$ROLE_HOME" "$PROFILE_PIN"
# In a separate terminal with the same approved bindings
python3.12 -ISB "$dest/node.py" stop "$ROLE_HOME" "$PROFILE_PIN"
```

The supervisor launches the validator, reopens the same service after SIGKILL up to three times, and holds on ordinary validation errors. A STOP marker or profile expiry ends operation. Confirm actual exit and the released sockets. Never clear a STOP marker as a recovery shortcut. The supervisor cannot survive host loss by itself. Enrolled peers are selected by authenticated probing of the pinned topology. The rehearsal restricts sockets to loopback. There is no automatic Internet discovery. The deleted provider is a temporary replica source. A transport or wallet process on this host does not establish public availability. The wallet command starts an empty local profile. The rehearsal uses the native wallet SDK and desktop receipt reader, without a browser payment gateway.

## Reproduce the application

Use the reviewed recipe checkout, the byte-identical RC7 pair built by research/genesis_test/rc7_pair from software commit `629ff7ea3f0a60fb6fbcefb4d3803de4ae0be136`, and the untouched Kubo Linux amd64 archive from the [official release](https://github.com/ipfs/kubo/releases/tag/v0.43.2). The builder checks both input digests. From this recipe directory run the command below twice into new files, then use cmp. The archive timestamps and permissions are fixed. Generated enrollments and settlement proofs differ between runs.

```bash
python3.12 -ISB build.py "$PAIR" "$KUBO_ARCHIVE" "$NEW_OUTPUT"
```

## Français · Installation et répétition

**Validation locale avec des identités TEST jetables. Mise en service publique en attente.** Utilisez Debian 13 x86-64, un compte sans privilèges, CPython 3.12.16, OpenSSL 3.5 avec les deux familles de signatures, libsodium23, SQLite et les sockets Unix. Le logiciel inclut Kubo 0.43.2. Aucune installation en ligne. Conservez les bibliothèques et Python.

Vérifiez séparément l’empreinte SHA-256 du fichier pyz avant son exécution. Définissez PIN avec cette empreinte et utilisez le premier bloc de commandes. Le dossier doit être neuf. Sans `--qualify`, seule l’installation avec vérification locale est effectuée. Utilisez les commandes du tableau pour la suite.

- **Validation** · Le portefeuille restauré signe un paiement. Deux voix ne suffisent pas. Le superviseur relance le pair après une interruption et vérifie que la demande conservée aboutit une seule fois. La relève d’un siège exige l’autorisation prévue, trois gouverneurs et la preuve du successeur. Vérifiez la hauteur 4, les 10^18 unités de base et le reçu initial.
- **Portefeuille** · Gardez le lien local confidentiel. Fermez avec Ctrl+C. La commande ouvre un profil TEST distinct. La répétition utilise le module natif de signature et le lecteur de reçus du portefeuille.
- **Observation et IPFS** · Avec `--proof`, conservez les huit fichiers publics et, séparément, la valeur `ipfs.anchor_sha256` dans ANCHOR. La commande observer vérifie l’historique sans clé de signature. La commande replicate vérifie une copie récupérée après la perte du fournisseur temporaire. Utilisez toujours de nouveaux dossiers.
- **Arrêt** · Confirmez la sortie effective des processus. Conservez les journaux de vote, les dossiers interrompus et le marqueur STOP. Une copie de la clé seule ne permet pas de reprendre la signature. Les essais sur une machine ne démontrent ni garde indépendante ni exploitation publique.

Ne mélangez jamais ces données avec LIGHT ou un portefeuille réel. Préservez le bloc 5 original et la demande de 25 TEST sans la renvoyer. Aucune activation du SOV financier.

## Offline interruption test / Essai d’interruption

Use a new, private directory for the separate constitutional v888.2 exercise. This generates public disposable evidence. The helper runs a local SQLite reader through real commit interruptions at the three governed transitions, the first compressed storage height and order settlement. It requires the independently retained SHA-256 of the settled pins. Keep the review pin outside the proof directory. The issuer's report records that digest in the external pins file authenticated by `pins_sha256`. Never use a peer's unchecked value.

Ce scénario distinct simule une reprise du lecteur SQLite pendant trois changements autorisés, à la première hauteur du nouveau stockage et lors du règlement. Conservez l’empreinte approuvée de settled/pins.json séparément. Le calcul programmable reste désactivé par le profil constitutionnel.

```bash
python3.12 -ISB "$dest/liability_drill.py" --runtime "$dest/runtime" --output "$HOME/test-order"
python3.12 -ISB "$dest/interrupt.py" "$dest/runtime" "$HOME/test-order/settled" "$SETTLED_PIN"
```

## Wallet connection / Connexion du portefeuille

Run the following command after installation. The disposable desktop wallet API uses a local intake adapter to submit a real signed TEST payment. All four native peer processes restart from disk after the first block. A lost response, an attempted duplicate before synchronization, a change of intake seat and a gateway-free receipt check must all pass. This separate fixture uses temporary software keys inside the peer test processes. It does not qualify independent signing devices, an external browser or an Internet gateway.

La commande suivante relie l’API locale de WALLET à quatre processus de validation avec des clés TEST jetables. Elle vérifie la reprise sur disque, le blocage d’un doublon après la perte de la réponse, le changement de point d’entrée et la lecture des trois reçus sans passerelle. Ne fournissez aucune donnée réelle.

```bash
python3.12 -ISB "$dest/wallet_roundtrip.py"
```
