# Verify the same-Manager authenticated-storage continuation

The package contains public genesis, compressed quorum certificates and checkpoint pins. No signing key, signer directory or R12 fixture driver is required for verification.

Use Python 3.12 or later and OpenSSL with ML-DSA-65 and SLH-DSA-SHA2-128f. The original R13 core candidate is **ad1c1aa2cb9262182dee5054029baaf8cae14c08**, tree **7d8392f1de777f07046e86c9c1a8f51afc7ec5c1**. The included wheel binds to source **fa40a7aa96b1da91575a3abf2d25d260de0cb770** with the same authenticated V5 runtime specification. Verify its digest and reviewed file provenance in `SOURCE-AND-WHEEL.json`. Replay uses the bundled certificate store and public checkpoint pins.

Extract the archive in a clean directory. Verify its manifest. Obtain the SHA-256 of the terminal pin independently of the package and supply it explicitly.

```sh
sha256sum -c SHA256SUMS
python3 -m venv .verifier
.verifier/bin/python -m pip install -r wheel/prague-requirements.txt wheel/cryptogenesis_omega-0.1.0-py3-none-any.whl
.verifier/bin/python -I -B verify_manager_public.py \
  --archive certified \
  --h57-pin independent/h57.json \
  --h92-pin independent/h92.json \
  --terminal-pin certified/pins.json \
  --terminal-sha256 "$INDEPENDENT_TERMINAL_SHA256" \
  --output public-verification.json
```

The verifier authenticates h57 and reads its receipt at that exact height. It then confirms h57 as the fixed ancestor of authenticated h92 and verifies the new certificates sequentially. It checks the original Manager's runtime and coordinate, the refused and retried signed calldata, every migrated word, escrow continuity, named recipient and agent rewards, V5 reserved and charged gas, actual actor and collector changes, ordinary time controls if present, and terminal token liabilities. A wrong checkpoint or disagreement stops verification. The installed-product verification returns `PASS_INDEPENDENT_PUBLIC_SAME_MANAGER` and emits the result in `PUBLIC-INSTALLED-VERIFICATION.json`. The `adverse/` directory retains earlier failures involving the live receipt window and result serialization, along with the prior package digests.

`KEY-TRANSITIONS.json` identifies h95 V4 refusal, h96 activation, h97 exact same-Job V5 assignment and h99 buyer payment. Public files account for native TEST and six-decimal valueless fixture tokens separately. The UTC headers are accelerated, local research evidence. Organizationally independent operation, physical wall-clock elapsed tests, external receipts and financial production keep their separate gates.

## Vérification française

Vérifiez les sommes du paquet et obtenez l’empreinte du point de contrôle final par un canal indépendant. Le rejeu authentifie l’historique public, le même gestionnaire, le mandat demeuré sous séquestre pendant l’activation et la reprise avec les mêmes paramètres. Il vérifie aussi les frais et les soldes finaux. Aucune clé privée ni environnement de signature n’est nécessaire.
