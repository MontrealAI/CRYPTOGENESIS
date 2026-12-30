# GENESIS CONTROL Ω

**Experimental, isolated TEST.** A browser-first decision aid. No authority, network service, signer or wallet is attached. Do not enter credentials, names or confidential evidence. Keep any build containing private texts, trial files or history outside a public checkout. Never deploy it to Pages.

**Exercice TEST isolé.** Outil d’aide à la décision dans le navigateur. Aucun pouvoir, service réseau, signataire ou portefeuille connecté. Ne saisissez aucun justificatif, nom ou élément de preuve confidentiel. Conservez toute version contenant des textes, essais ou historiques privés hors du dépôt public. Ne la publiez jamais sur Pages.

## Quickstart

From this directory run the following command with Python 3.12. Open the resulting HTML locally in a current browser. The default build has the role workflows and calculators. Evidence views report absent inputs. No package download is needed for the build.

```sh
python3 build.py /tmp/genesis-control.html
```

1. Start at **Decisions**. Pick your perspective. The suggested continuity option is an unsigned policy question. No authenticated inbox is connected.
2. Set the authority phase and roster. Try a fifth seat on a four-seat vote. The new threshold changes and the affected yes count clears. Adjust the fee and shared reservation to see whether exposure fits.
3. Check **Who is still needed** where the TEST rules supply an actor list. Four seats per example independent body is a scenario assumption. A matching total or a local preference never grants authority. Review exact export before saving. Change any material fact to discard the earlier draft.
4. Choose **Lost access?** without authenticating. Save an unsent outline. Independently authenticate the appropriate protected service before sharing evidence. This aid cannot file, decide or certify a petition.
5. With a local evidence build, follow the claim at H12, H19, H40–46 and H49. Select an original proof to compare its file digest. Replay the original binder independently before relying on signatures, custody or certificates.
6. **Operating trials** collects anonymous observations in memory. Leave unknowns blank. Export JSON before closing. The English trial protocol and review text retain their language. Neither language has been authenticated by this interface.

## Démarrage

Depuis ce dossier, exécutez la commande ci-dessus avec Python 3.12. Ouvrez le fichier HTML localement dans un navigateur récent et choisissez **Français**. La version par défaut fournit les parcours et calculs sans dépendance externe. Les vues de preuves signalent les pièces manquantes.

1. Dans **Décisions**, sélectionnez votre point de vue. La question de continuité est une proposition non signée. Aucune boîte de réception authentifiée n’est connectée.
2. Choisissez la phase et l’effectif. Ajoutez un cinquième siège à un collège de quatre personnes. Le seuil change et le décompte des voix favorables est remis à zéro. Modifiez les frais et la réservation commune pour vérifier l’exposition.
3. Consultez les intervenants encore requis lorsque le modèle TEST en fournit la liste. Quatre sièges par instance indépendante est une hypothèse de l’exercice. Aucun calcul ou avis local ne confère de pouvoir. Relisez l’exportation exacte avant de conserver le projet. Une modification importante invalide le projet précédent.
4. Choisissez **Accès perdu ?** sans vous authentifier. Conservez un plan de demande non transmis. Vérifiez séparément le guichet protégé compétent avant de partager des preuves. Cet outil ne dépose, ne tranche et ne certifie aucune demande.
5. Dans la version privée, suivez la créance à H12, H19, H40–46 et H49. Sélectionnez une preuve originale pour comparer son empreinte. Rejouez indépendamment le dossier d’origine avant de vous fier aux signatures, à la garde ou aux certificats.
6. **Essais opérationnels** recueille en mémoire des observations anonymisées. Laissez les inconnues en blanc. Exportez les données JSON avant de fermer. Le protocole et les textes de référence restent en anglais. Aucune langue n’est authentifiée par cette interface.

## Private build / Génération privée

Set absolute paths to the extracted, independently authenticated proposal source directory, the historical #433 binder, the operating trial CSV and its Q22 map. Choose a private output outside the repository. The builder checks source digests, reciprocal links, pinned history files, continuity, exact amounts and settlement count. Its checks do not replace the native verifier.

Utilisez les chemins absolus du dossier source authentifié séparément, du dossier historique nº 433, du fichier CSV des essais et de sa correspondance Q22. Choisissez une destination privée hors dépôt. La génération vérifie les empreintes, les liens réciproques, les fichiers historiques, leur continuité, les montants exacts et le nombre de règlements. Le vérificateur natif reste indispensable.

```sh
python3 build.py "$OUTPUT" --sources "$SOURCE" --binder "$BINDER" \
  --trials "$TRIALS" --trial-map "$Q22_MAP"
```

## Test / Essai

Use an existing installation of Node, Playwright, Chromium and axe-core. For a custom local browser or axe bundle set CHROMIUM_PATH and AXE_PATH. No external service is used by the page. The test expects private data if the binder is present. Captured results are automation evidence only, including emulated CSS viewport widths. Real independent users, assistive technologies, hardware and continuity over time need separate evidence.

Utilisez une installation existante de Node, Playwright, Chromium et axe-core. CHROMIUM_PATH et AXE_PATH désignent les composants locaux si nécessaire. La page n’appelle aucun service externe. Si les preuves sont incluses, le test exige aussi les données privées. Les mesures automatisées incluent des largeurs d’écran simulées. Les personnes indépendantes, technologies d’assistance, appareils réels et essais de continuité exigent des preuves distinctes.

```sh
node test-control.cjs "$OUTPUT"
```

## Data contracts / Contrats de données

The exact API is exposed by the sibling engine’s `OmegaRules`. Browser exports use the following identifiers. A consumer must never accept these records as signed commands. Public builds carry no constitutional text, authenticated history or private trial protocol.

Le moteur voisin expose l’API exacte par `OmegaRules`. Les fichiers exportés emploient les identifiants suivants. Aucun lecteur ne doit les accepter comme commandes signées. La version publique n’embarque ni texte constitutionnel, ni historique authentifié, ni protocole privé.

| JSON schema | Interpretation | Interprétation |
| --- | --- | --- |
| genesis-control/preference/1 | Unsigned role preference, inputs, atom strings and stop reasons | Avis non signé, paramètres, montants en chaînes d’atomes et motifs d’arrêt |
| genesis-control/locator/1 | Historical origin, receipt, digest and roles for independent lookup | Origine historique, reçu, empreinte et rôles pour vérification indépendante |
| genesis-control/request/1 | Unsent request outline without personal details | Plan de demande non transmis sans renseignements personnels |
| genesis-control/observations/1 | Trial observations with no acceptance or independent review | Observations sans acceptation ni examen indépendant |
| genesis-control/regression/1 | Automated page checks | Vérifications automatisées de l’interface |


## Optional local histories / Historiques locaux facultatifs

Add the following arguments to the private build. HISTORIES is the directory holding the three isolated proof directories. PINS is a separately retained JSON object keyed by the relative name of every origin, summary, audit and numbered receipt. Each value is the lowercase SHA-256 of the exact file. Never derive trust from an archive alone. Use the original independent verifier and retain the provenance of these pins.

Ajoutez les arguments suivants à la génération privée. HISTORIES contient les trois dossiers de preuves isolés. PINS est un objet JSON conservé séparément. Chaque clé est le nom relatif d’une origine, d’un résumé, d’un audit ou d’un reçu numéroté. La valeur est son empreinte SHA-256 en minuscules. Une archive seule ne suffit pas à établir la confiance. Utilisez le vérificateur indépendant d’origine et conservez la provenance de ces empreintes.

```sh
python3 build.py "$OUTPUT" --sources "$SOURCE" --binder "$BINDER" \
  --trials "$TRIALS" --trial-map "$Q22_MAP" --histories "$HISTORIES" --pins "$PINS"
TEST_HISTORIES="$HISTORIES" node test-control.cjs "$OUTPUT"
```

Choose **TEST histories** and select an origin. Navigate by milestone or certified height. Compare the authority before and after the action, gross amount due, threshold, signers and exclusions. Expand the receipt panel and select the numbered public TEST proof locally. A digest match proves byte identity relative to the retained reference. A test certificate or a view of it cannot activate an unsigned proposal.

Choisissez **Historiques TEST**, puis une origine. Naviguez par jalon ou par hauteur certifiée. Comparez les pouvoirs avant et après l’acte, le montant brut exigible, le seuil, les signataires et les exclusions. Ouvrez le volet du reçu, puis sélectionnez localement la preuve TEST numérotée non confidentielle. Une empreinte concordante établit l’identité des octets par rapport à la référence conservée. Un certificat d’essai ou son affichage ne rend pas un projet non signé exécutoire.

