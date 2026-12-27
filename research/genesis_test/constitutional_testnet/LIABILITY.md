# A funded payment across a cold recovery / Ordre provisionné après reprise à froid

This disposable Linux TEST case checks one precise liability. A treasury account funds a dedicated account with 100 atoms and pays nine atoms in fees. Before succession the account authorizes an exact payment of 91 atoms and a nine-atom fee. The exercise removes the signing key reference and keeps the signed order. The ordinary authority rules, fee rules, account policies and release checks remain in force.

| Height | Evidence |
|---|---|
| 1–2 | The original payment and separately authorized funding settle. The reserve mandate records 109 atoms spent. |
| 3–7 | A veto blocks further institutional funding. Both holders approve the exact manifest containing the signed payment. Its SHA-256 first enters the chain at H4. H5 succession cancels the old authorization. The incoming holder grants a new one. H7 certifies a simulated release decision. All four H3–6 decisions name the enrolled v888.2 instrument. |
| 9, 14, 16 | A new finality transcript, direct quorum and SQLite storage start under separately certified admissions. The verifiers recompute every account balance and fee carry at each height. |
| 20 | A new process reopens a restored store after removal of the transport copy. The private IPFS option additionally requires loss of the original provider and a durable pin at the restarted replica. The recovered observer prepares the original order without signing it. |
| 21–22 | Validators independently check the proposed block and sign the exact payment. Repetition fails on the account nonce while the order is still valid. The claimant spends one atom plus a nine-atom fee and retains 81 atoms. A fresh replay checks the prefix, funding receipt, settlement and later spend. |

This is a signed payment order backed by an ordinary dedicated account. The ledger does not time-lock its release, make a separate creditor claim enforceable, or prove that key material was erased. The TEST profile refuses native Compute enrollment. This case makes no claim of a Compute Job, conditional escrow, actual executable replacement, independent custody or financial authority.

## Run locally

Use a reviewed checkout containing the helper files, the installed TEST wheel in a clean Python 3.12 environment, OpenSSL 3.5 and libsodium. Set Q to this folder and ENV to that environment. Run from a temporary directory outside the checkout. The commands write only disposable public TEST evidence. Keep production material out of this directory.

```sh
set -eu
PY="$ENV/bin/python"
RUNTIME="$ENV/lib/python3.12/site-packages"
"$PY" -I -B "$Q/liability_drill.py" --runtime "$RUNTIME" --output "$PWD/proof" > issued.json
```

For a new private three-peer run, use the authenticated Kubo 0.43.2 executable in KUBO. Preserve the distinction between the installed wheel that creates and reopens the history and the separately verified transport kit. The build requires the stock Git object f7cd5edd2b927041df41a9d539f809f12424e3ea. Use a fresh destination.

```sh
"$PY" -B "$Q/build_replay.py" "$PWD/kit"
"$PY" -I -B "$Q/liability_drill.py" --runtime "$RUNTIME" --output "$PWD/peer-proof" \
  --ipfs "$KUBO" --ipfs-runtime "$PWD/kit" > peer-issued.json
```

To read a retained sample, set PROOF to the public directory and PIN to the separately authenticated SHA-256 of its outer pins.json. New samples use fresh identities. Use the digest in the issuance report for a local comparison. A copied digest does not establish independent trust.

```sh
"$PY" -I -B "$Q/liability_drill.py" --runtime "$RUNTIME" --verify "$PROOF" --pins-sha256 "$PIN" > readback.json
"$PY" -I -B "$Q/liability_regression.py" --runtime "$RUNTIME" --verify "$PROOF" --pins-sha256 "$PIN"
```

If a check fails, preserve the original bytes and error. Retry in a fresh directory only after checking source, manifest and pins. Never repeat a payment to fix a readback.

## En français

Sur un réseau TEST isolé, un compte de trésorerie verse 100 atomes sur un compte dédié et paie neuf atomes de frais. La signature de l’ordre précède la succession. L’empreinte du manifeste qui contient cet ordre est certifiée dès le bloc 4. La succession retire le premier permis au bloc 5. Les blocs 9, 14 et 16 changent le mécanisme de finalisation, le consensus et le stockage. Au bloc 20, le lecteur redémarre sans clé et propose l’ordre d’origine. Les validateurs le certifient une fois au bloc 21. Le bénéficiaire reçoit 91 atomes, dépense un atome et paie neuf atomes de frais. Il lui reste 81 atomes.

Le compte est provisionné. Il ne s’agit pas d’un séquestre conditionnel. Le protocole ne verrouille pas la date du paiement et ne prouve pas la destruction des clés. Cette répétition ne confère aucune autorité réelle.

Définissez Q comme le chemin de ce dossier et ENV comme le chemin de l’environnement Python 3.12 contenant le paquet TEST vérifié. Travaillez dans un dossier temporaire vierge. Le premier bloc crée une preuve locale. Le deuxième ajoute trois pairs Kubo privés avec un moteur de transport vérifié séparément. Pour relire une preuve existante sans clé, utilisez le dernier bloc avec PROOF et l’empreinte PIN obtenue séparément. En cas d’écart, conservez les originaux et l’erreur. Ne répétez jamais un paiement pour corriger une erreur de lecture.
