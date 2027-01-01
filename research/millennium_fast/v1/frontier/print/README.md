# FRONTIER Ω ALPHA · 2026-12-31.1

[English report](Frontier-EN.pdf) · [Rapport en français](Frontier-FR.pdf) · [Typesetting / Composition](report.py) · [Checks / Contrôles](check.py)

Both five-page editions contain original vector figures, selectable text, navigation bookmarks and 15 source links. Pages 1 through 5 cover the watch selection, delivery and offline recovery, inference, economic sensitivity and the size constraint on signature collections. The underlying research is in [history](../history.md), [replays](../replays/README.md), [comparisons](../context/README.md), [simulation](../engine/README.md) and [admission rules](../guard/README.md). The two historical watch examples come from the public records linked on page 1. The frame measurement is cited on page 5. The numerical checks cover selected printed values, page geometry, links and language tags. All ten rendered pages were reviewed visually. Neither the layout test nor the text extraction is a PDF accessibility certification.

Les deux éditions de cinq pages comprennent des figures vectorielles originales, du texte sélectionnable, des signets et 15 liens vers les sources. Les pages présentent la sélection des veilles, la livraison et la récupération hors ligne, l’inférence, la sensibilité économique et la taille limite des ensembles de signatures. Consulter [l’historique](../history.md), [les essais](../replays/README.md), [les comparaisons](../context/README.md), [la simulation](../engine/README.md) et [les règles d’admission](../guard/README.md). Les sources des deux exemples antérieurs figurent en première page. La page 5 renvoie à la mesure de la taille des messages. Les contrôles portent sur certaines valeurs imprimées, la géométrie des pages, les liens et les codes de langue. Les dix pages ont été examinées visuellement après rendu. Ces vérifications ne constituent pas une certification d’accessibilité des PDF.

## Rebuild · Reproduction

Use Python 3.12, ReportLab 4.4.10 and PyMuPDF 1.26.6 in a copy of the full collection. Run from this directory. The first command rewrites both editions. PDF metadata uses a fixed UTC edition time. Platform or dependency changes can alter file hashes.

Utiliser Python 3.12, ReportLab 4.4.10 et PyMuPDF 1.26.6 dans une copie de la collection intégrale. Exécuter les commandes depuis le présent répertoire. La première remplace les deux éditions. Les métadonnées indiquent une heure fixe d’édition en UTC. L’environnement ou la version des bibliothèques peuvent modifier les empreintes.

~~~sh
python3 -IB report.py
python3 -IB check.py
~~~

The bundled typefaces are carried over from the original MILLENNIUM design kit. Les polices proviennent de la trousse graphique de MILLENNIUM. [Cormorant Garamond · SIL OFL](fonts/cormorant-garamond.txt) · [DM Sans · SIL OFL](fonts/dm-sans.txt)
