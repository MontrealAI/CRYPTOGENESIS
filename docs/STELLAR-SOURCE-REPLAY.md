# Reconstruct the public qualification sources

The STELLAR SCALE measurements were taken in separate public-source checkouts before integration. The source bundle restores their original Git commits so reviewers can run the exact code named in each receipt. It contains 21 source commits and requires the public PR #10 merge and its reviewed parent. The integrated source contains the resulting implementations. The testing network uses valueless units.

```sh
git clone https://github.com/MontrealAI/CRYPTOGENESIS.git
cd CRYPTOGENESIS
git bundle verify evidence/stellar-scale/qualified-sources.bundle
git bundle list-heads evidence/stellar-scale/qualified-sources.bundle
git fetch ./evidence/stellar-scale/qualified-sources.bundle 'refs/heads/*:refs/qualification/stellar/*'
git worktree add --detach ../stellar-procurement refs/qualification/stellar/research/stellar-prague-commissions
git -C ../stellar-procurement rev-parse HEAD
```

The Prague trial worktree should report `ffc2e18d9a81b7cb40991a4ddcb3f1354170a7c8`. That revision includes the synchronous call-frame and atomic rollback qualification. The bundle’s SHA-256 is recorded in [the source manifest](../evidence/stellar-scale/qualified-sources.json). The [qualification guide](STELLAR-QUALIFICATION.md) gives the commands, dependencies and expected evidence for all seven campaigns. Use the operating guide to supply separately retained finality and release pins. A source bundle identifies the program that ran. An organization accepting its results must also authenticate the observations and the people or institutions authorized to decide.

## Reconstituer les sources publiques de qualification

Les essais de montée en charge ont utilisé plusieurs révisions publiques avant l’intégration. L’archive Git contient les 21 commits des essais. La révision Prague `ffc2e18d9a81b7cb40991a4ddcb3f1354170a7c8` comprend la qualification des appels synchrones imbriqués et de la restauration atomique en cas d’échec. Les commandes ci-dessus vérifient les prérequis, importent les références dans un espace réservé à la qualification et ouvrent le code de l’essai de financement. Le [manifeste](../evidence/stellar-scale/qualified-sources.json) fournit les identités des commits et l’empreinte SHA-256 de l’archive. Le [guide d’exécution](STELLAR-QUALIFICATION.md) présente les sept campagnes. Conservez les points de contrôle indépendément du fournisseur des données pour une décision de confiance.
