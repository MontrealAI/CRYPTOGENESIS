# Offline record checks • Contrôles de cohérence hors ligne

These tests cover 38 small record invariants using [draft #193](https://github.com/MontrealAI/CRYPTOGENESIS/pull/193) as a reference. They operate independently of [the 29 case inventory](https://github.com/MontrealAI/CRYPTOGENESIS/pull/351). Run from the repository root using Python 3.12 and the standard library.

Ces tests vérifient 38 propriétés précises de dossiers fictifs inspirés du projet nº 193. Ils restent distincts de l’inventaire des 29 cas. Depuis la racine du dépôt, avec Python 3.12 et sa bibliothèque standard, exécutez les commandes suivantes.

```sh
cd qualification/v888_evidence
python3 -SB -m unittest -v test_constitutional_records
```

Each named test checks a consistent synthetic packet and a conflicting modification. Four shared tests cover identity, expiry, field shape, numeric types and the absence of authority. See `packet()` for the entire example. Use distinct public aliases, SHA-256 digests in lowercase hex, integer units and UTC seconds. Never include sensitive designations, secrets or identifying evidence.

Chaque test de disposition vérifie un dossier synthétique cohérent, puis une modification incompatible. Quatre tests communs vérifient l’identité, l’expiration, le format, les types numériques et l’absence d’autorisation. La fonction `packet()` donne l’exemple complet. Utilisez des pseudonymes publics distincts, des empreintes SHA-256 en hexadécimal minuscule, des unités entières et des secondes UTC. Excluez les secrets, les désignations sensibles et les renseignements personnels.

```sh
python3 -ISB constitutional_records.py RECORDS.json SHA256 GENESIS BUILD UTC_SECONDS
```

Supply the expected packet digest, Genesis digest, build digest and observation time independently. The tool refuses unexpected fields, incompatible identifiers and observations outside the declared interval. An exit code of zero means only that these declarations are internally consistent. Each rule checks a specific example and can be stricter than other permitted arrangements. An alias cannot prove who controls an account. A digest cannot prove a decision took place. All acceptance remains on HOLD.

Fournissez séparément les empreintes attendues du dossier, de la genèse et de la version, ainsi que l’heure d’observation. Le programme refuse les champs inattendus, les identifiants incompatibles et les observations hors de la période déclarée. Un code de sortie nul indique seulement que les déclarations satisfont à ces contrôles. Chaque règle vise un exemple précis et peut être plus stricte que d’autres arrangements permis. Un pseudonyme ne prouve pas le contrôle d’un compte. Une empreinte ne prouve pas qu’une décision a été prise. Toute acceptation reste en attente.
