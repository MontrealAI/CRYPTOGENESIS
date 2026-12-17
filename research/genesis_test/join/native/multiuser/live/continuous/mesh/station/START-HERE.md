# SOVEREIGN Ω NODE ∞ · station1
**Private TEST only · Essai privé seulement**  
Unsigned Linux amd64 candidate. Public writes and enrollment are closed. No wallet, validator or signing service runs here.  
Candidat Linux amd64 non signé. Écritures publiques et admission fermées. Aucun portefeuille, validateur ou service de signature ne s’exécute ici.

## 1 · Check and install / Vérifier et installer
Use a dedicated unprivileged account on a private Debian 13 amd64 host. See inventory.json for external runtimes. The JS tree is included. Keep the validator, signing journal and wallet off this account. Obtain the ZIP and its independent SHA-256 from the approved TEST handoff. A checksum alone cannot authenticate a publisher. Stop if uncertain.  
Utiliser un compte privé sans privilèges sous Debian 13 amd64. Installer les dépendances externes indiquées dans inventory.json. Les modules JS sont inclus. Isoler le portefeuille, les clés et les journaux de signature. Obtenir la somme SHA-256 par un canal indépendant approuvé. En cas de doute sur l’origine du fichier, arrêter.

Set ZIP to the absolute file path and SHA to the verified digest. Use a new directory or a stopped field1 installation made with this installer.  
Définir ZIP avec le chemin absolu et SHA avec la somme vérifiée. Choisir un nouveau dossier ou une installation field1 arrêtée, créée avec cet installateur.

~~~sh
set -eu
umask 077
printf '%s  %s\n' "$SHA" "$ZIP" | sha256sum -c -
work=$(mktemp -d)
python -m zipfile -e "$ZIP" "$work"
python "$work/install.py" "$ZIP" "$SHA" "$HOME/sovereign"
cd "$HOME/sovereign/current"
sh station.sh test
sh field.sh test
sh node.sh h96 audit
~~~

The self-tests use private temporary files and loopback. The two sample histories are separate. No service starts on installation.  
Les tests utilisent des fichiers temporaires et la boucle locale. Les deux historiques sont distincts. Aucun service ne démarre à l’installation.

## 2 · Observe / Observer
After approval in #184, obtain the independent trust file and its exact SHA-256 PIN. Use absolute paths. Create an empty persistent directory with mode 0700 only for first use.  
Après accord dans #184, obtenir le fichier de confiance et son empreinte SHA-256 indépendante PIN. Utiliser des chemins absolus. Créer le dossier persistant vide en mode 0700 uniquement au premier démarrage.

~~~sh
STATE="$HOME/sovereign/proofs"
TRUST="$HOME/sovereign/trust.json"
mkdir -m 700 "$STATE"
sh station.sh once "$STATE" "$TRUST" "$PIN"
sh station.sh observe "$STATE" "$TRUST" "$PIN"
~~~

HTTPS pull only by default. No inbound port. Logs show the verified height and actual path per received object. Unchanged can be healthy. Paused means refresh failed. Historical proofs cannot certify a current balance. Use Ctrl-C or SIGTERM and wait for stopped. For supervised restart see observer.service and the operating notes below.  
Par défaut, lecture HTTPS sans port entrant. Le journal indique la hauteur vérifiée et le trajet de chaque objet reçu. Un réseau calme peut être sain. Paused indique un échec de mise à jour. Une preuve historique ne certifie pas le solde actuel. Pour arrêter, utiliser Ctrl-C ou SIGTERM et attendre stopped.

## 3 · Check, back up and restore / Vérifier, sauvegarder et restaurer
Stop the process first. Keep the inspect result separately with the operator. Use its independently confirmed boundary value as DIGEST. TX is the transaction ID or receipt CID. COPY and NEW must be unused paths on private storage.  
Arrêter le service. Conserver le résultat inspect séparément. Utiliser la valeur boundary confirmée indépendamment comme DIGEST. TX est l’identifiant de transaction ou le CID du reçu. COPY et NEW doivent être de nouveaux chemins privés.

~~~sh
sh station.sh inspect "$STATE" "$TRUST" "$PIN"
sh station.sh receipt "$STATE" "$TRUST" "$PIN" "$TX"
sh station.sh backup "$STATE" "$TRUST" "$PIN" "$COPY" "$DIGEST"
sh station.sh restore "$COPY" "$TRUST" "$PIN" "$NEW" "$DIGEST"
sh station.sh inspect "$NEW" "$TRUST" "$PIN"
~~~

Reconcile the restored root and retention digest before switching. Copies include private signed route metadata. Only verified public CIDs may be shared. On damage, unexplained regression, expiry or conflicting roots, preserve evidence, pause and contact the operator through #184. Never reset the chain or recover a signer from this backup.  
Comparer la racine et l’empreinte restaurées avant de basculer. La copie contient des métadonnées de routage privées. Seuls les objets publics vérifiés peuvent être partagés. En cas de corruption, recul, expiration ou conflit, préserver les preuves, suspendre et prévenir l’exploitant via #184. Ne jamais réinitialiser la chaîne ni restaurer un signataire depuis cette copie.

## Operator notes / Notes d’exploitation
- Optional user unit observer.service reads PATH and TRUST_PIN from a private ~/sovereign/observer.env. Set RETENTION_FLOOR to the independent absolute path of a saved inspect JSON to enforce minimum version and ancestry at restart. Use a persistent user manager. Review logs for paused, repeated restarts and remaining disk. This unit has only been syntax checked. No reboot qualification.  
  Le service utilisateur facultatif lit PATH et TRUST_PIN dans ~/sovereign/observer.env privé. RETENTION_FLOOR désigne le fichier inspect indépendant qui impose la version et l’ascendance minimales. Exiger un gestionnaire utilisateur persistant. Surveiller les pauses, redémarrages et l’espace disque. Seule la syntaxe du service est vérifiée.
- The private transport extension accepts two additional signed directory fields. nextBootstrap lists 2–6 replacement HTTPS origins valid until expiry. node contains protocol /sovereign/test/raw/1.0.0 and up to eight routes in FIELD.md format. Use an approved private directory only. Never publish private routes. Fresh readers need a surviving trust bootstrap. Append a policy JSON path with allowed private IPv4 addresses and the separate identity path to observe. For mirror use the same arguments plus a local edge port and add listen and optional via to policy. Relay and gateway stay independent field.sh roles.  
  Le répertoire privé signé accepte nextBootstrap pour 2 à 6 origines HTTPS de relève et node pour le protocole et les routes de FIELD.md. Garder les routes privées. Au premier accès, une origine de confiance doit répondre. Pour observe, ajouter le chemin de la politique allowed et celui de l’identité de transport. Pour mirror, préciser aussi le port local et listen avec via facultatif. Le relais et la passerelle restent séparés.
- Maximum 512 blocks, 128 MiB object store, 1 MiB per object, native replay timeout 300 s. Full local replay on change. No unlimited history claim. Raw CID service only, no independent IPFS pinning guarantee.  
  Plafonds de 512 blocs, 128 Mio de stockage d’objets, 1 Mio par objet et 300 s de relecture. Relecture complète à chaque changement. Aucune garantie d’épinglage IPFS indépendant.
