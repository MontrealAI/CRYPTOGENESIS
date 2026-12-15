# A move measured in votes · Une relève vérifiée par les votes

One Linux host, disposable TEST, no admission. [NODE r7](https://github.com/MontrealAI/CRYPTOGENESIS/commit/858c6a71980a3b09f3f5a5a2556cf3f193f7ff07)
and [Wallet r7](https://github.com/MontrealAI/CRYPTOGENESIS/commit/f562789a59d904c13123ee75edcd62962f3de966).
This history has a different first checkpoint from the other exercises.

The primary API and one seat stopped at 3. Two fresh installations used the relay.
At 4 the replacement dashboard generated new keys on the incoming host role and
confirmed the exact motion. The outgoing roster certified it at 5. Below quorum
the second payment stayed pending. The new seat helped certify it at 6.
Two observers replayed all three inclusions at 7. No production route, real
reboot, external witness, human test or cellular network was exercised.

Sur un seul ordinateur Linux, deux installations neuves ont rejoint le relais
après l’arrêt de la passerelle principale et d’un validateur au bloc 3. Le tableau
de bord a créé de nouvelles clés au bloc 4. La relève a été certifiée au bloc 5.
Le second paiement est resté en attente sans quorum. Le nouveau siège a participé
au bloc 6. Les deux observateurs ont revérifié les reçus au bloc 7.
Aucune preuve d’indépendance, de redémarrage physique ou de connexion cellulaire.

## Replay · Relecture

Check the [separate NODE pins](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7739125528)
and independently retained ZIP and first checkpoint pins in #188. Do not trust a
checkpoint chosen by the ZIP. Set NODE to the installed r7 directory. From here run
the following. The archive includes public TEST transactions, keys and signatures.

Vérifiez les empreintes de NODE, du ZIP et du premier point de contrôle auprès
d’une source distincte. Définissez NODE comme chemin absolu du dossier r7 installé.
L’archive contient les transactions, clés publiques et signatures TEST.

```bash
sha=b12dcfec4d36d9400a93f5d39827a6b2cba44526eea0e9843ab5fb7ef0d16669
first=1f5056b672f8826cd24ae8e8faa0f6bb85ab692f5505c6ecd1519add931d8c88
"$NODE/env/bin/python" -IB ../../../../scripts/verify_host_loss.py --guided "$NODE" \
  SOVEREIGN-GUIDED-TEST-h7.zip "$sha" "$first" > replay.json && cmp receipt.json replay.json
```

Evidence in the certificates covers the policy, old and new seats, first counted
vote, transfers, fees and balances. Process stops, dashboard actions, retry,
restarts and common administration are fixture observations.
