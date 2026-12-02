# Public meter study chronology

This incremental Git bundle preserves the original research sequence. Its prerequisite is public Ω ASSETS commit `6f008ae98d63fe2149975e385b0a2a542719bb40`. The first study commit fixes the source dates, data selection and acceptance criteria. The second records the code and public data extracts. Both were produced on one machine. The sequence does not provide an independently witnessed timestamp.

From a clone with the prerequisite history, verify and inspect the exact Git objects.

```sh
git bundle verify evidence/public-meter-study/prospective.bundle
git fetch --no-tags ./evidence/public-meter-study/prospective.bundle refs/heads/recorded-public-study:refs/remotes/study/recorded
git log --reverse --format='%H %s' 6f008ae98d63fe2149975e385b0a2a542719bb40..refs/remotes/study/recorded
git show cca3f0aac70035bc1320afdf3073c269d5e9afa1
```

## Français

Ce paquet Git préserve les deux révisions originales de l’étude sur le compteur. La première fixe les dates et les critères d’acceptation. La seconde contient les extraits publics et le calcul. Les commandes ci-dessus vérifient la filiation et affichent les objets d’origine. L’ordre des révisions est vérifiable. La datation de l’expérience repose sur la machine de l’opérateur.
