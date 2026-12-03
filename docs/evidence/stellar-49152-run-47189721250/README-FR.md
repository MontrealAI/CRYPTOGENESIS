# Nouvelle histoire de 49 152 comptes · Exécution hébergée 47189721250

Deux machines Linux hébergées par GitHub ont produit puis rejoué une nouvelle histoire native sans valeur financière. Le point de contrôle final contient **49 152 comptes** au bloc **7 032**. Le producteur et le lecteur avaient des identités de démarrage distinctes sous une administration GitHub commune. L’autorité financière était **désactivée**. Une mission de 15 unités a conservé son séquestre aux trois seuils de gouvernance de 32 776, 40 960 puis 49 152 comptes avant son règlement unique. Le lecteur a authentifié 49 138 nouveaux titulaires financés et 98 276 clés publiques distinctes. Cette édition conserve une preuve logicielle. L’indépendance des dépositaires et l’approbation financière demeurent hors du périmètre observé.

Le flux de travail correspond à la révision `10bd8cbb7bf87c378c50fb04249a17857829d410` et le code natif exécuté à `d3df0d8070f565a576dd78d08032e45286285b24`. Les quatre fichiers ZIP contiennent les octets originaux de la première tentative de l’exécution GitHub Actions 47189721250. L’histoire locale antérieure de 49 152 comptes possède une autre genèse et une autre racine terminale. [Exécution et deux tâches réussies](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47189721250) · [Code natif](https://github.com/MontrealAI/CRYPTOGENESIS/tree/d3df0d8070f565a576dd78d08032e45286285b24)

| Fichier | Contenu conservé |
|---|---|
| `stellar-49152-history-47189721250-1.zip` | Enveloppe GitHub originale de 1 843 448 985 octets. Son unique membre est l’archive native de 1 843 448 823 octets. |
| `stellar-49152-head-47189721250-1.zip` | Point de contrôle original conservé séparément avec identifiants de chaîne et de bloc, hauteur et racine d’état. |
| `stellar-49152-producer-47189721250-1.zip` | Paquet Python producteur, engagements d’origine, reçu du rejeu natif et inventaire de l’archive. |
| `stellar-49152-cold-47189721250-1.zip` | Rejeu du second hôte, restauration de l’instantané, inventaire du code, engagements des deux démarrages et qualification. |
| `TRACE.json` | Révisions, identifiants des pièces et des deux tâches réussies, dates d’expiration, point de contrôle et engagements du journal initial. |

Depuis un répertoire contenant les fichiers de cette édition, vérifier les empreintes avant d’ouvrir l’archive. Le SHA-256 de l’enveloppe est `c5e4ad84739118321c06750e5214c551b9b9e2edef86cfd1c9cb0759390a69c7`. Celui du point de contrôle terminal est `691f3c617d90ccb239be774195923cb0db84a70983d715b62fcee8ff5f881e54`.

```sh
sha256sum -c SHA256SUMS
unzip -p stellar-49152-history-47189721250-1.zip stellar-full-history.zip > stellar-full-history.zip
echo '55cbe0d10e0862d137f055909f6ef989410e263814f024eae7d1fdb7302d5766  stellar-full-history.zip' | sha256sum -c -
unzip -p stellar-49152-head-47189721250-1.zip fresh-head.json > fresh-head.json
echo '691f3c617d90ccb239be774195923cb0db84a70983d715b62fcee8ff5f881e54  fresh-head.json' | sha256sum -c -
```

L’archive native conserve 9 374 fichiers publics autorisés. Pour rejouer la chaîne, reproduire l’environnement Linux x86-64, CPython, Wasmtime, libsodium et OpenSSL du flux de travail original dans un environnement sans privilèges. Installer séparément le paquet Python original vérifié de l’enveloppe du producteur. Les commandes suivantes utilisent des répertoires vierges et le point de contrôle obtenu indépendamment. [Installation et commandes précises](https://github.com/MontrealAI/CRYPTOGENESIS/blob/10bd8cbb7bf87c378c50fb04249a17857829d410/.github/workflows/stellar-full-d3df0d8.yml)

```sh
python -I -m qualification.stellar_state_wave_archive unpack stellar-full-history.zip recovered \
  --sha256 55cbe0d10e0862d137f055909f6ef989410e263814f024eae7d1fdb7302d5766
python -I -m qualification.stellar_state_waves verify recovered --head fresh-head.json \
  --source d3df0d8070f565a576dd78d08032e45286285b24 --libcrypto /lib/x86_64-linux-gnu/libcrypto.so.3 > own-cold.json
python -I -m qualification.stellar_state_wave_proofs restore recovered --pins fresh-head.json \
  --libcrypto /lib/x86_64-linux-gnu/libcrypto.so.3 > own-snapshot.json
```
