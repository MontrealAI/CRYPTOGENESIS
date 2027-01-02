# SOVEREIGN Ω · Necessity successor / Successeur monétaire
**Isolated TEST only. Financial Genesis HOLD. Genèse financière en suspens.**

The Foundation is the existing [review kit](../README.md). Only the personal Founder holding of 52,200,000 TEST exists at the opening. The remaining 947,800,000 units are four unissued limits. Nothing here awards a real unit, changes the protected release, authorizes a seal, adopts a Constitution, requires a deposit or moves an existing network.

**Run the public edition** from this directory in a clean checkout on Linux x86-64 with Python 3.12, OpenSSL 3.5, libsodium and Node 24. The bootstrap verifies and extracts the earlier public kit under base/ and checks 19 unchanged Git objects. Source-only tests use ephemeral TEST identities and temporary local storage. Use Python with assertions enabled.

```sh
python3 -B bootstrap.py --tree
python3 -B finance/prove.py
python3 -B native/verify.py --fresh
python3 -B native/regression.py --fresh
python3 -B law/check.py --public
python3 -IB field/verify.py --fresh
node ui/logic.cjs
python3 -B ui/browser.py
```

For a newer integrated source checkout, preserve the historical comparator instead of pretending the current runtime is unchanged. Fetch the immutable #464 predecessor and explicitly run:
```sh
git fetch --no-tags --depth=1 origin 773b254d5b6702645566a241e036ad6ef5d23d1b
python3 -B bootstrap.py --tree --historical-revision 773b254d5b6702645566a241e036ad6ef5d23d1b
```
The 19 archived object checks still apply. The comparator separately checks the current tracked source bytes against its exact HEAD and reports changed files. Historical execution remains the archived TEST, not qualification of those new runtime files.

The last command needs Chrome and matching ChromeDriver. [Open the offline bilingual Observatory](ui/Successor-Observatory-EN-FR.html) by saving the HTML and opening the downloaded file. The contained accounting illustrations do not send transactions. See [Finance](finance/README.md), [signed control](native/README.md) and [process recovery](field/README.md). The CI transfer between hosted machines tests a signed archive and receipt under a single account. It cannot establish independent operation.

**Reprise en français.** Télécharger le dossier complet avec la [trousse antérieure](../README.md). Lancer les commandes ci-dessus depuis ce répertoire. Le premier programme contrôle 19 objets du dépôt. Les clés jetables ne représentent aucun participant réel. Les 52 200 000 TEST personnels restent distincts des quatre plafonds sans émission. Le rejeu sur plusieurs machines sous un seul compte ne démontre pas l’indépendance des exploitants. Le projet n’a aucun effet financier ou constitutionnel. Pour utiliser l’Observatoire, enregistrer le fichier HTML et l’ouvrir localement.

Earlier negatives are preserved. The shared-factor test applies only to a matched event with exact terms across the book. If that evidence vanishes, the tested order receives zero. Consent, solvency, rights, common control and the absence of a better omitted offer still need independent evidence. No external revenue or legal characterization has been established.
