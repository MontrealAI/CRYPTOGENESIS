# Valueless signing continuity / Continuité des signatures sans valeur

This lab enrols fresh ML-DSA-65 and SLH-DSA-SHA2-128f keys and binds them to the exact valueless genesis. It keeps encrypted wallets in a private directory and takes the unlock material from a separate private file. An exclusive local broker uses inherited pipes. The producer receives public signing handles and never needs the private keys after enrolment.

The broker commits the decision and signature before replying. Both families share the same request digest for each role and signing slot. Restart preserves the exact reply for the current slot and refuses a conflicting intent, older signing position, or missing journal. The fixture uses first-round consensus or governed direct finality. The existing evidence-verifying native device broker remains the authority for production validator operations.

## Reproduce

Use the approved OpenSSL 3.5+ library and libsodium with the repository's installed qualification dependencies. On Linux, run the process-loss regression with the exact library used for the test.

```sh
CRYPTOGENESIS_CONTINUITY_LIBCRYPTO=/absolute/approved/libcrypto.so.3 \
  python -m unittest tests.test_continuity_lab -v
```

The test kills a signer after the first family replies, reopens encrypted custody, checks the identical signature, certifies two transfers and restores a fresh keyless observer. It also moves the disposable journal out of the expected path and verifies that startup refuses and does not recreate it. Share the public checkpoints, certificates and test results. Keep the encrypted wallets, unlock file and signer journal under custody.

## Operational acceptance

For persistent deployment, require a validated cold recovery of both certified history and signing authority. Record the chain, current roster and policy version, and independently retain fresh authenticated signer progress covering both families and any outstanding authorization. Verify the exclusive operating fence and the exact pending operation before reactivating signers. Where continuity cannot be established, stay in observer mode or follow the enrolled governance procedure to revoke and replace authority. This local lab has one administrative domain. Host loss, portable device custody, independent progress attestation and external operator acceptance require separate qualification.

## Français

Le banc d'essai inscrit de nouvelles clés ML-DSA-65 et SLH-DSA-SHA2-128f dans une genèse sans valeur. Il conserve les portefeuilles chiffrés et le moyen de déverrouillage séparément. Après l'arrêt brutal du signataire, la reprise rend exactement la même signature, refuse un ordre contradictoire et reconstruit le registre dans un observateur sans clé.

La mise en service durable exige une restauration vérifiée de l'historique certifié et de l'autorité de signature. Vérifiez également le verrou exclusif et conservez séparément une preuve authentifiée de la progression des deux familles. Si la continuité reste incertaine, reprenez en mode observateur ou utilisez la procédure de remplacement gouverné inscrite au registre.
