# LIGHT · Disposable Docker drill / Essai Docker temporaire

Use a reviewed checkout on Linux with a local Docker Engine, Compose v2,
Python 3.12+, Git and GnuPG. Import the approved **public** key first.
Supply an independently approved full signed commit and its exact OpenPGP
signing fingerprint. The launcher and sibling bundle verifier must themselves
come from the reviewed checkout. No wallet, cloud account or personal signing
key is needed. Build downloads the pinned Python base and public packages.

Utiliser une copie du code vérifiée sous Linux avec Docker local, Compose v2,
Python 3.12 ou ultérieur, Git et GnuPG. Importer la clé **publique** approuvée.
Indiquer la référence complète du commit signé et l’empreinte exacte de la
clé de signature OpenPGP approuvée séparément. Vérifier également le lanceur
et le module de vérification du dépôt. Aucun portefeuille, compte infonuagique
ou secret personnel à fournir. La construction télécharge l’image Python
désignée par son empreinte et des paquets publics.

Run from the repository root. Add `--fr` to any command for French.
Depuis la racine du dépôt, ajouter `--fr` à toute commande pour le français.

```sh
tool=qualification/test_fleet/recovery/light.py
python3 -ISB "$tool" LAUNCH --source "$COMMIT" --signer "$FINGERPRINT"
python3 -ISB "$tool" STATUS
python3 -ISB "$tool" RECOVER --fr
python3 -ISB "$tool" STOP --fr
```

- **LAUNCH** builds from the verified Git tree. One isolated worker runs
  seven recovery and three native checkpoint tests. It removes its disposable
  source, restores the encrypted snapshot under a replacement process and
  renews the checkpoint. It exits automatically.
- **STATUS** authenticates both stored public checkpoints at issuance in a
  new read-only worker. **RECOVER** validates that same transcript before
  running a fresh qualification with unrelated disposable identities.
- **STOP** blocks further recovery, removes any matching drill container and
  checks Docker for survivors. Wait for the confirmed message. A new LAUNCH
  clears the stop and replaces the latest public record. Images, build cache
  and `~/.local/state/sovereign-light-drill-<uid>/public.json` remain.

- **LAUNCH** construit l’image depuis le commit vérifié et lance sept essais
  de reprise et trois essais de points de contrôle. Le processus supprime sa
  source temporaire, restaure la copie chiffrée et renouvelle le point de
  contrôle, puis se termine.
- **STATUS** vérifie les deux points de contrôle à leur date d’émission.
  **RECOVER** vérifie d’abord la preuve précédente, puis répète les essais
  avec de nouvelles identités temporaires.
- **STOP** bloque la reprise, supprime les conteneurs de cet essai et vérifie
  leur absence dans Docker. Attendre la confirmation. LAUNCH réarme l’essai
  et remplace la dernière preuve publique. Les images, le cache et le fichier
  public indiqué ci-dessus restent sur le disque.

Every runtime has networking disabled, a read-only root, temporary scratch
space and no host mounts. Trust the local operator, Docker daemon and retained
record. Its digest detects accidental changes and cannot establish independent
custody or protect against replacing the entire record. The encrypted backup
exists only inside a single drill. See [README.md](README.md) for limits.

Chaque exécution se fait sans réseau ni montage hôte, avec une racine en
lecture seule et un espace temporaire. L’opérateur, Docker et la preuve
locale doivent être fiables. L’empreinte détecte les modifications accidentelles.
Elle ne prouve aucune garde indépendante et ne protège pas contre le remplacement
de la preuve entière. La sauvegarde chiffrée ne dure qu’un essai. Voir
[README.md](README.md) pour les limites.

### Interrupted commands / Commandes interrompues

A failed build, worker or proof check preserves the previous STOP and
public record. Each new LAUNCH uses its own local image tag. A second worker
authenticates the proposed transcript before publication. Only a successful
LAUNCH clears a previous STOP. A newer STOP takes precedence. STATUS checks
the two signed checkpoints, runs no fresh custody tests and can read back a
stopped exercise. RECOVER remains blocked after STOP.

STOP records the instruction before checking the local Docker daemon.
A timeout or unavailable daemon leaves the instruction in place. Run STOP
again when Docker responds and require the confirmation of no remaining
drill container. A retained marker alone does not prove process termination.

En cas d’échec de construction, d’exécution ou de vérification, la consigne
d’arrêt et la preuve publique précédentes sont conservées. Chaque LAUNCH
utilise une étiquette d’image locale distincte. Un deuxième processus valide
la preuve avant publication. Seule une commande LAUNCH réussie lève un
arrêt antérieur. Un nouvel arrêt est prioritaire. STATUS vérifie les deux
points de contrôle signés sans relancer les essais de garde, même après
l’arrêt. RECOVER demeure bloqué après STOP.

STOP enregistre la consigne avant de consulter Docker. Si Docker ne répond
pas, la consigne reste en place. Relancer STOP une fois le moteur rétabli
et attendre la confirmation qu’aucun conteneur d’essai ne subsiste. La
consigne enregistrée seule ne prouve pas l’arrêt du processus.
