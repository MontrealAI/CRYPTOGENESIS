# LIGHT · Repeated H5 renewal / Renouvellements successifs du bloc 5

Run from `research/genesis_test/browser_visitor_service/renewal_review` in the
same isolated Linux environment as [the browser restart review](../../../../.github/workflows/light-browser-restart-review.yml).
Use Python 3.12, Node.js 24 and the verified OpenSSL provider. Follow
[the build procedure](LIGHT-CHECKS.md) to produce the inactive 37-file
overlay. SITE points to the public compatibility archive’s `site/community`
directory, as in [the receipt tests](RENEWED-RECEIPTS.md).

```sh
umask 077
ulimit -c 0
python3 -ISB check_h5_extensions.py "$work/build" "$SITE"
```

The test imports the sibling lab and saved-floor checks. It verifies the
inactive manifest, the overlay, the public runtime inventory and the
compatibility reader. It creates a fresh disposable chain. No operating
files or identities are inputs. After its producer exits, a new interpreter
replays four versions of the same five blocks. Each of three witness
renewals must preserve the certified transaction, 7 TEST payment, 9 TEST
fee, balances, nonces, state and validator certificate. Each also produces
a distinct settlement digest. A new checkpoint paired with an old receipt
or stale checkpoint pin must fail.

The ordinary publisher handles the initial H5 handoff. Its subsequent
interface and the ordinary receiver both require a new block. They must
refuse the next two same-height deliveries without changing their views.
The test separately checks prospective views in memory and runs five
Node.js reads against temporary saved state. Two attempts to reintroduce
older proofs must fail. These reads do not exercise Chromium or a public
gateway. Live use requires a separately authenticated extension path,
a durable single current head, a fresh checkpoint and verified recovery.
The held 25 TEST request stays outside this test.

## Français

Exécuter la commande dans le répertoire de cette note, après avoir suivi
la procédure de compilation. Utiliser les entrées publiques vérifiées
de l’essai de redémarrage, sans aucun fichier ni compte d’exploitation.

Sur une chaîne jetable, un deuxième processus relit les cinq blocs après
la fermeture du premier. Les trois renouvellements changent l’empreinte
du reçu. Le paiement de 7 TEST, les frais de 9 TEST, la transaction,
les soldes et le certificat restent identiques. Un ancien reçu associé
à une nouvelle attestation est refusé. Les deux tentatives de retour à
une preuve antérieure échouent.

Après le premier transfert, le diffuseur et le récepteur ordinaires
exigent une hauteur supérieure. Les essais de vues renouvelées se font
en mémoire et dans Node.js. Ils ne prouvent ni l’accès public ni la
reprise du service. La demande réelle de 25 TEST reste en attente.
