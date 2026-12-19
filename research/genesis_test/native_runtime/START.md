# Community TEST 00001 • Linux x86-64 • Private operator review

**No activation / Aucune mise en service.** No AWS, live keys, enrollment, Genesis or public access. The validator process requires an independent external decision and an already enrolled, privately held vote wallet. It never generates a wallet. Opening consumes the local authorization once. Recovery requires pre-existing databases, a matching authenticated checkpoint from height 1 or later and a separate restore decision. Missing or partial initial state stops recovery and requires custody review. Never erase a consumed marker or reuse the same voter on another host. There is no web listener. The new Community adapter rejects automatic enrollment and removes the fixture account and signing entry points. The packaged worker verifies historical receipts only against caller-authenticated pins. Never use a gateway as the authority for those pins.

**English.** Verify the exact archive SHA-256 and GitHub Actions attestation with the independently supplied publisher reference before extraction. Use a fresh, private, non-root Ubuntu 24.04 x86-64 directory. Use the independently supplied MANIFEST.json digest in the command below. An unexpected digest, unknown source, failed verification or extra files mean STOP.

**Français.** Vérifiez le SHA-256 de l’archive et l’attestation GitHub Actions avec la référence indépendante avant l’extraction. Utilisez un dossier privé, neuf, sans privilèges sur Ubuntu 24.04 x86-64. Indiquez l’empreinte de MANIFEST.json reçue séparément. En cas d’écart, arrêtez. La vérification ne crée aucune clé et ne lance aucun réseau.

~~~sh
cd SOVEREIGN-Validator-TEST
./python/bin/python3.12 -ISB verify.py "$MANIFEST_SHA256"
~~~

Expected / Attendu — 770 modules, authority false, activation false. Keep all operational files outside this read-only directory.

## Qualification boundary / Portée

The original 770 modules are identical in native and browser payloads. The frozen reference adapter is an input to this separately measured TEST adapter. Its prior runtime digest cannot authorize this version. No state migration, initial enrollment, authorized launcher, independent custody, network route or deployed reboot is claimed. Never import a disposable fixture state. Admission requires separate operator custody and an authorized profile. The process uses local private storage. Never send it to a workflow.

Le contrôle hors ligne confirme les fichiers et le chargement initial. L'inscription, la garde indépendante, le lancement, la reprise après redémarrage et la vérification sur un réseau réel restent à qualifier séparément. Aucun état privé dans GitHub.
