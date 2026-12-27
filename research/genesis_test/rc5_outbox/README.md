# RC5 · Interrupted desktop payments / Paiements interrompus

**Offline TEST only.** A process can exit between the file sync and publication of a signed payment. The usual pending list then omits the only remaining file. Exiting just after publication can leave two names for one file. Neither observation tells us whether the payment was sent.

This companion reads a **frozen, private Linux copy** of the selected desktop wallet’s `pending` directory, including hidden files. It never opens a live wallet, signs, submits, deletes, renames or reissues an operation. The original signed bytes stay in place. Only identifiers, file counts and verified receipt coordinates are reported. Keep this output private.

The [isolated procedure](../../../.github/workflows/rc5-outbox-review.yml) uses the original RC5 source `d37e36e4130af21227073d7869d2114cdccaa4ed` and installs the pinned TEST wheel with SHA-256 `dc740950a2ef6c606044b13aeca1a5591d414716cc8de8f9b132ce61b30eb825`. These review scripts sit outside the wheel. There is no change to the desktop application, either history or any deployed service.

## Reproduce with disposable identities

In this directory, use the installed RC5 environment with the reviewed OpenSSL 3.5 backend. Run `python -Bu trial.py`. Sixteen separate processes stop on either side of the hard link. Independent in-memory fixture inputs produce a mix of finalized and unconfirmed transfers. Four validators share one test operator. The [trial](trial.py) compares all IDs, receipt heights, block commitments, supply and the unchanged source inventory. It also runs the [reader](recover.py) in fresh processes. No live endpoint is used.

## Review a frozen TEST copy

Supply the absolute private directory, original public genesis JSON, native seal directory and **independently retained** chain ID, height and tip. Use the original operator-approved checkpoint. An older tip can hide later history. This procedure does not authenticate a checkpoint source, establish freshness or prove a snapshot is complete. It accepts native TEST transfers only. Keep the frozen evidence private and unchanged throughout. Preserve hidden names, links, ownership and permissions. Never select a vault or send a key.

```sh
python -B recover.py "$PENDING" "$GENESIS" "$SEALS" \
  --chain "$CHAIN" --height "$HEIGHT" --tip "$TIP" \
  --expected "$ID_A" --expected "$ID_B"
```

Repeat `--expected` once per independently recorded transaction ID. Without those IDs the reader can recover an inventory for comparison. Never treat its own output as independent evidence. The reader verifies complete native rounds through the pinned tip. Each unmatched envelope must also pass the original wallet’s signature and intent checks at that head. Invalid, expired, competing or incomplete evidence can leave the whole review on hold.

| Decision | Meaning |
| --- | --- |
| `matched` · exit 0 | The exact expected set equals the retained set. Every envelope matches a certified native transaction byte for byte. |
| `unresolved` · exit 2 | The expected set matches but at least one receipt remains unknown. |
| `inventory-only` · exit 2 | No independent set was supplied. |
| `hold` · exit 2 | Missing or inconsistent input. No partial receipt list is released. |

All outcomes keep automatic retries disabled. An absent receipt cannot tell us whether a request reached another service. The original Community 25 TEST registration is outside this desktop transfer check.

## Français

Une panne peut laisser le seul exemplaire d’un paiement signé dans un fichier temporaire invisible dans la liste habituelle. Après la publication locale, deux noms peuvent aussi désigner le même fichier. L’outil retrouve les identifiants et vérifie chaque paiement dans l’historique certifié, sans modifier les fichiers ni renvoyer de paiement.

Utilisez uniquement une copie privée et figée du répertoire `pending` sous Linux. Conservez les fichiers cachés et les liens. Vérifiez séparément le réseau, la hauteur et le bloc terminal. Fournissez une option `--expected` par identifiant conservé indépendamment. Seul `matched` établit la correspondance de tout l’ensemble au bloc choisi. Les trois autres résultats exigent de conserver les pièces et de poursuivre le rapprochement. Même une correspondance exacte ne donne aucune autorisation de renvoi.

L’essai emploie seize processus et quatre validateurs sous une seule administration. Il ne concerne aucune demande réelle d’inscription et ne modifie ni le portefeuille installé ni les services publics.
