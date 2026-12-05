# Certified Prague time · Temps Prague certifié

`eels-prague-certified-time-v4` is an opt-in governed execution profile. Genesis enrolls the Unix anchor and local clock policy. A governor quorum and the enrolled EVM reviewer authorize the exact v3-to-v4 transition at its parent, state root and height. Admission requires empty legacy EVM state. An application with persisted block-height deadlines remains on its legacy time domain until an independently qualified migration can preserve all resulting rights.

The activation block keeps its previous header format. Each following block includes its native height, Unix-second `timestamp` and an exact one-second `slot` measured from the immutable genesis anchor. Votes authenticate the complete header. The committed state records the timestamp, slot, observation height and activation height. Multiple blocks may share a slot, and a gap in production may skip slots. History checks require nondecreasing time and the exact anchor relation. They need no current wall clock. The v4 EVM reads certified Unix seconds for `TIMESTAMP`, and continues using native execution height for `NUMBER`. A static query uses the latest certified context without choosing a new time.

Live signing is separate. With absolute local clock error bounded by enrolled `max_clock_error`, a signer accepts a fresh timestamp only if it is at or below its conservative lower UTC estimate, and above the allowed staleness floor. A local monotonic watchdog detects forward and backward UTC deviations during a run. Durable vote locks, committed temporal state and the authenticated checkpoint continue to govern restart. External clock calibration and genuinely independent administration remain prerequisites for a production claim. A clock fault abstains instead of fabricating a timestamp. Replaying an already certified block relies on its signatures and deterministic validation.

Ethereum's payload timestamp uses its beacon chain slot lattice. This native profile uses a one-second anchored lattice with independent native consensus. Portable contracts use seconds in both profiles. Comparison at an exact D+1 boundary uses a configured test fixture when the Ethereum mainnet slot lattice does not admit it.

```sh
python -B -m unittest -v tests.test_certified_time_policy tests.test_certified_time_governance tests.test_prague_certified_time
```

The suite checks repeated seconds, skipped slots, offset clocks, forward and backward local steps, future refusal before vote locking, minority refusal, authenticated restart, exact worker context and replay of the unchanged earlier formats. Offset and partition tests are local research controls. They do not establish independent production synchronization or recovery from every stalled consensus lock. The native one-day operational and live availability acceptance gates are separate from accelerated deterministic deadline cases.

## Français

Le profil `eels-prague-certified-time-v4` utilise un ancrage immuable en secondes Unix et démarre après l’admission gouvernée depuis v3. Chaque bloc temporel certifie sa hauteur, sa date Unix et son créneau relatif à l’ancrage. La même seconde peut couvrir plusieurs blocs, et des créneaux peuvent être sautés. L’EVM utilise la date certifiée pour `TIMESTAMP` et la hauteur du bloc pour `NUMBER`. Le rejeu historique vérifie les engagements et signatures sans utiliser l’horloge locale.

Avant une nouvelle signature, la vérification en direct impose une fenêtre conservatrice selon l’erreur d’horloge déclarée. Une dérive détectée bloque la signature. La migration automatique d’un contrat dont les délais sont inscrits en hauteurs de blocs demeure interdite. Le profil précédent reste disponible pour le rejeu et pour les obligations qui ne disposent pas encore d’une migration qualifiée. Les essais accélérés ne remplacent pas une campagne opérationnelle d’une journée réelle.
