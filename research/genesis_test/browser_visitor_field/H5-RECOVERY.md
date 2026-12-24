# Community 00001 · certified height 5 recovery

[Settlement evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8016369994)

Start with the privately retained Community-00001-H5-Proof.tgz. The file contains the final published proof snapshot only. No validator disk, wallet backup, signing key, or live endpoint is needed to authenticate this historical snapshot. Keep the archive private. Reject any other archive hash. Use a clean checkout of this revision and a trusted Python interpreter.

```sh
python3 -ISB recover_h5.py --archive "$HOME/Downloads/Community-00001-H5-Proof.tgz"
```

This portable check authenticates the exact archive bytes against the built-in digest, checks the manifest and object CIDs, and traverses the five linked history segments in memory. It does not execute software from the archive. For full historical verification use the authenticated v3.3.3 Python runtime and its matching native libraries as in the existing installation. Set BASELINE to its verified candidate/baseline directory and PYTHON to the measured interpreter. From this directory run

```sh
"$PYTHON" -ISB -c 'import sys;sys.path.insert(0,sys.argv.pop(1));exec(compile(open(sys.argv.pop(1),"rb").read(),"recovery","exec"))' "$BASELINE" recover_h5.py --native Community-00001-H5-Proof.tgz
```

An isolated process on the controller host recovered all five blocks from the archive with just the stock baseline. It authenticated native certificates, two-of-three witness policy and historical checkpoints at issuance, compared state roots and transaction IDs and checked supply at every height. The original grant stayed at 100 TEST. The second wallet finished at 84 and alice gained 7. Historical verification confers no current signing or activation authority.

For live recovery preserve the original encrypted stores and journals. Compare each retained tip and state against the authenticated H5 result and reconcile any later receipts before permitting writes. Never replay the H3 launcher, nonce 1 registration or the H5 payment. Do not clone validator identities onto concurrently active hosts. Require fresh witness authority, a separately authorized sponsor allocation, independent recovery of operational state, current cost coverage, protected administrative access and tested public ingress before opening. The attended H45 sequence terminates after the single payment.

## Reprise au bloc 5

La première commande vérifie l’intégrité de l’archive privée et les liens entre les cinq blocs. La seconde vérifie les certificats et les attestations historiques avec le moteur natif. Conserver les journaux et les volumes chiffrés. Ne jamais recréer la Genèse, réinscrire le portefeuille ni renvoyer le paiement. Le contrôle historique ne permet pas de signer. L’accès public reste fermé.
