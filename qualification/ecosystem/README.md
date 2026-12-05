# Sovereign ecosystem completeness register

The [register](register.json) covers the declared ecosystem scope at the exact Montréal December 5, 2026 snapshot. RC.9 is the immutable release baseline. The native validator and wallet packages, scoped native and Ethereum application tests, and live read-only website are individually identified. The register keeps candidate evidence, released artifacts, observed operation, and independently administered acceptance separate.

Each capability records the required user journey, accountable role, relevant external standards or references, evidence, unresolved gaps, security and monetary invariants, acceptance procedure, and operating requirements. `MISSING` means the audited snapshot contains no enrolled implementation and acceptance for that scope. It does not characterize every project outside the audited repositories. A linked reference names a relevant comparator. It does not assert parity or victory.

Run the deterministic standard-library checker from the repository root.

```sh
python3 -B qualification/ecosystem/check_register.py qualification/ecosystem/register.json
python3 -B qualification/ecosystem/check_register.py qualification/ecosystem/register.json --git-repository .
```

The second invocation checks the main tree and both Git blob identity and SHA-256 for the individual source evidence present locally. It does not obtain secrets, download release assets, or verify external organizational independence. For released artifact verification, use the [official RC.9 release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.9), the separately authenticated manifest and attestation listed in the snapshot, and the recorded enrolled consumer journeys.

Update the exact source and evidence for an affected row before changing its stage. Keep previous valid evidence and adverse comparisons. A funded checkpoint, local process restart, or scoped compatibility experiment supports its own stated decision. Production operation, real-value activation and external backing remain separately authorized.

## Français

Le registre fixe le périmètre observé le 5 décembre 2026 à Montréal. Il distingue la source canonique, les artefacts RC.9 publiés, les essais exécutés, le site bilingue opérationnel et l’acceptation par une organisation indépendante. Chaque entrée résume le parcours, les exigences de sécurité, les preuves exactes et les lacunes. Les références externes servent à définir les comparaisons.

Les deux commandes vérifient le registre. La seconde contrôle localement l’identité Git et l’empreinte SHA-256 des sources épinglées. La vérification des paquets publics et les décisions de mise en service, de garde et d’activation financière demeurent distinctes.
