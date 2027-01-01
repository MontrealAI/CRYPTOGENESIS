# The garden beyond the sky · Le jardin au-delà du ciel

Four original AI-generated concept plates for this edition, 31 December 2026. The creative direction uses monumental optical scale and dreamlike botanical light. The violet city, the refracted droplet, the orbital port and the final garden form a visual sequence. No technical diagram or empirical claim is derived from an illustration.

Quatre illustrations conceptuelles originales produites avec l’aide de l’IA le 31 décembre 2026. La ville violette, sa réfraction dans une goutte, le port orbital et le jardin final relient les différentes échelles. Aucune illustration ne sert de preuve ni de schéma technique.

| Original · PNG | Plate · Planche | Use · Usage |
|---|---|---|
| [eclipse.png](eclipse.png) | The city of the dawn · La cité de l’aube | Cover · Couverture |
| [leaf.png](leaf.png) | The pocket archive · La mémoire dans une goutte | Block 8 · Bloc 8 |
| [tide.png](tide.png) | The continent that blossomed · Le continent en fleurs | Orbital industry · Industrie orbitale |
| [harvest.png](harvest.png) | The orchard of the Sun · Le verger du Soleil | Heat and scale · Chaleur et échelle |

All four masters are 1,672 × 941 pixels. Generated with OpenAI image generation. [Creative instructions](Prompts.json) and master hashes accompany this edition. Two earlier visual studies from the same collection informed the material and lighting direction. Their original files are excluded. Reproduction of stochastic art from the prompts alone is not deterministic. No external stock licence, exclusive rights or copyright registration is asserted. This publication authorizes no use of organizational marks as an endorsement. Fonts are Cormorant Garamond and DM Sans, redistributed with their SIL Open Font Licence notices under [fonts](../design/fonts/).

Chaque fichier maître mesure 1 672 × 941 pixels. Création avec l’outil de génération d’images d’OpenAI. Les [directives de création](Prompts.json) et les empreintes des fichiers maîtres sont fournies. Deux études visuelles antérieures de la même collection ont inspiré la matière et l’éclairage. Leurs originaux ne sont pas redistribués. La création visuelle est non déterministe. Aucune exclusivité ni inscription de droits d’auteur n’est revendiquée. Les marques ne constituent pas une autorisation de présenter un appui. Les polices Cormorant Garamond et DM Sans sont accompagnées de leurs licences SIL.

~~~sh
for plate in eclipse leaf tide harvest; do
  convert "$plate.png" -quality 88 "../design/plates/$plate.webp"
  convert "$plate.png" -strip -sampling-factor 4:4:4 -quality 92 "../design/plates/$plate.jpg"
done
~~~
