# Relire les états historiques et archiver les commandes ordinaires

[English](STELLAR-ORDINARY-INTEGRATION.md)

Le lecteur installé au commit `d7d1d2432a4960377dc2cb28162c8eb7bcf70c03` a qualifié les historiques d’origine des comptes financés et des domaines avec l’archivage facultatif des commandes terminales. Le commit de fusion `028a1b95df45d8bc2de7025cec5fa8162a96ca09` a pour parents `13ae47e0ce2e97a3491e01eb6aeb9782db8e03e2` et `02dd9d226c8a24b98e6bec36045bf1bfb5b6ff74`. Les deux proviennent de la base RC.7 corrigée `7b4762ba6c10e69e51f747d8b8d7858f4f32817f`. Chaque essai a utilisé des comptes natifs locaux sans valeur financière. [Qualification et empreintes publiques choisies séparément](evidence/stellar-ordinary-integration/)

| Historique | Résultat avec le code commun |
| --- | --- |
| 49 152 comptes d’origine | Le lecteur installé a mis 323,020 secondes à atteindre l’état terminal d’origine au bloc 7 032, retrouver les trois populations autorisées, reproduire huit refus de propositions signées et régler la commande initiale de 15 unités. Le processus a pris 323,864 secondes de bout en bout. Un lecteur natif distinct a parcouru la même chaîne en 328,302 secondes. |
| Séquestres des domaines d’origine | Les cinq blocs et les deux journaux archivés confirment les mêmes écritures. Un séquestre a payé 17 unités, un autre en a retourné 5 et le troisième en a conservé 11 avec une réserve de frais de 2. Une nouvelle cérémonie a obtenu ces résultats avec d’autres clés. |
| Portefeuille des 32 776 comptes d’origine | Au bloc 4 719, le portefeuille a vérifié la commande réglée d’un commanditaire pour 17 unités et la commande remboursée d’un autre pour 5 unités. L’instantané natif et trois votes terminaux ont authentifié l’état. Les deux séquestres sont à zéro. Le reçu complet est identique, octet pour octet, à celui du lecteur précédent. |
| Nouvel état gouverné | Les nouveaux titulaires ont atteint les paliers de 21, 35 et 63 comptes. La chaîne a réglé sa commande de 15 unités au bloc 17. La relecture a retrouvé les huit refus attendus. |
| Nouvelle archive terminale | Avec une réservation signée de 17 pages et 526 336 octets, le producteur a financé 258 commandes ordinaires distinctes sur 522 blocs. Sur 284 unités financées, il en a payé 17 et retourné 267. Les frais s’élèvent à 1 563 unités. La 259ᵉ commande a été refusée à la limite testée. Le retrait autorisé a conservé deux enregistrements réglés ou remboursés dont le séquestre était nul. L’historique antérieur distinct de 257 commandes a également été rejoué jusqu’au bloc 523. |

Un paramètre de genèse signé active l’archive. Les pages terminales conservent l’identifiant d’origine lié au commanditaire et l’enregistrement immuable du séquestre nul. Elles consomment les mêmes réserves de pages et d’octets. La lecture d’une commande retirée peut être authentifiée contre la racine d’état. L’intégration a modifié quatre des 23 fichiers vérifiés du lecteur des domaines, relatifs au codage des pages, à l’exécution native, aux commandes et au SDK du portefeuille. Les 462 modules Python installés et les 82 autres fichiers du paquet correspondent aux objets Git du commit choisi. [Archivage des commandes](ORDINARY-JOB-ARCHIVE-FR.md) · [Financement, réserves et historique antérieur](evidence/stellar-ordinary-integration/ordinary-job-replay.json) · [Inventaire du paquet](evidence/stellar-ordinary-integration/installed-wheel.json)

### Authentification du code

Les 15 fichiers du producteur historique des domaines conservent leur engagement initial. L’empreinte des 23 fichiers du nouveau lecteur est `521d0d8259df2fa2b38b13cb8075c7df1024dcc7c466aa47a8af0872f0d11fff`. Les trois profils précédents, reconstruits depuis leurs objets Git, ont été acceptés. Les 17 fichiers du producteur d’état d’origine conservent l’empreinte `68578daa88efff53879e44e7891ad7a0e54c98be8acf484f0b48fb2b98187afd`. Le nouveau lecteur correspondant porte l’empreinte `054b6ed22a52b3ba2cdd9ed6081702e9b322fa3cad183d4057c3ea17de92d771`. La substitution des véritables fichiers du nouveau lecteur à ceux déclarés par le producteur d’origine a échoué. Le remplacement du seul SDK par la version précédente, en conservant les trois autres modules mis à jour, a aussi échoué. [Refus observés et profils reconnus](evidence/stellar-ordinary-integration/source-profile-refusals.json) · [Producteur d’état d’origine](evidence/stellar-ordinary-integration/original-state-writer.json)

### Reproduction

Utilisez Python 3.12 ou ultérieur, `wasmtime==51.0.0`, libsodium et une bibliothèque OpenSSL 3.5 ou ultérieure offrant les deux familles postquantiques. Depuis la révision vérifiée, ces commandes construisent un paquet wheel neuf, comparent chaque fichier du projet installé aux objets Git, vérifient les preuves compactes et les domaines d’origine, exercent le portefeuille et les commandes ordinaires, puis inscrivent et rejouent un nouvel état réduit.

```sh
essai=$(mktemp -d)
bash scripts/stellar_state_wave_ci.sh "$PWD" "$(git rev-parse HEAD)" "$essai/ci" small
python="$essai/ci/environment/bin/python"
crypto=/lib/x86_64-linux-gnu/libcrypto.so.3
original=docs/evidence/stellar-state-waves
preuves=docs/evidence/stellar-ordinary-integration
(cd "$preuves" && sha256sum -c manifest.sha256)
```

L’archive complète des comptes d’origine, fournie séparément, mesure 1 843 445 270 octets. Prévoyez 1,9 Go supplémentaires pour l’extraction temporaire. Ces commandes rejouent chaque certificat et chaque refus d’origine avec le lecteur installé. [Mesures de l’état historique](STELLAR-STATE-WAVES-FR.md)

```sh
"$python" -I -m qualification.stellar_state_wave_archive unpack SOVEREIGN_OMEGA_49152_Account_State_History.zip "$essai/original" \
  --sha256 fc3a2e80ae6461e6425876a7415d14ff6d3f3132fed7a1de62a55896b03ca493
"$python" -I -m qualification.stellar_state_waves verify "$essai/original" \
  --source 9be4f644d76776a280388b81f98db1d242588146 --head "$original/head.json" --libcrypto "$crypto"
```

Les nouveaux historiques signés tiennent dans une archive distincte de 56 768 484 octets. Ses 624 fichiers ont été comparés aux octets d’origine conservés. Vérifiez son empreinte SHA-256 avant l’extraction puis récupérez ses six engagements externes dans le dépôt. [Inventaire de l’archive](evidence/stellar-ordinary-integration/fresh-archive.json)

```sh
printf '%s  %s\n' fb7e4271a834dd80308a6ad718af21371d01935ea8721836ab556b3ec6cc12a3 STELLAR_Combined_Signed_Ceremonies.zip | sha256sum -c -
"$python" -I -m zipfile -e STELLAR_Combined_Signed_Ceremonies.zip "$essai/nouveau"
source=d7d1d2432a4960377dc2cb28162c8eb7bcf70c03
empreintes="$preuves/fresh-pins"
"$python" -I -m qualification.stellar_state_waves verify "$essai/nouveau/state" --small --source "$source" --head "$empreintes/state-head.json" --libcrypto "$crypto"
"$python" -I -m qualification.stellar_domain_campaign verify "$essai/nouveau/domain" --source "$source" --head "$empreintes/domain-head.json" --authority-pin "$empreintes/domain-authority.json" --trace-pin "$empreintes/domain-trace.json" --libcrypto "$crypto"
"$python" -I -m qualification.ordinary_job_archive verify "$essai/nouveau/jobs/terminal" --source "$source" --pins "$empreintes/jobs-terminal.json" --libcrypto "$crypto"
"$python" -I -m qualification.ordinary_job_archive_scale verify "$essai/nouveau/jobs/scale" --source "$source" --pins "$empreintes/jobs-scale.json" --libcrypto "$crypto"
```
