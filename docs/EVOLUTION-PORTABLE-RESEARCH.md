# Portable research pass · Veille sur un hôte temporaire

## English

On a Linux research host with Python 3.12 or later, Bubblewrap, util-linux, unprivileged user namespaces, OpenSSL and the repository's historical-verification dependencies, run these commands from the reviewed checkout. Keep the persistent journal in a private directory owned by the research account. The command creates a new journal when the directory is absent.

```sh
python -m qualification.frontier_pass --state /path/to/research-journal > pass.json
python -m qualification.frontier_pass --state /path/to/research-journal --worker-only > recovery.json
```

The first call checks all authorized publisher URLs. Each successful response is retained under its exact digest. The observer shares the host's designated outbound network. To select an operator-authorized HTTPS CONNECT endpoint on 127.0.0.1, add `--loopback-proxy-port PORT`. Direct HTTPS is the default. Both modes verify the origin TLS certificate and retain the established redirect restrictions. The launcher clears inherited credentials, ambient proxy configuration and the user's home from its isolated application environments.

The second call resumes a previously observed journal with a fresh network namespace containing only loopback. The source package and observer journal are mounted read-only. The worker writes only its research state and private temporary space. Each pass advances up to 32 bounded backlog steps. If `backlog` is true, call the second command again. The two commands use a common state lock. Failed polling of every source emits an outage observation and returns a nonzero exit code after offline processing. An operator can preserve this result and resume when publication access returns.

The JSON output binds the staged observer, worker and wrapper to SHA-256. It records isolation checks, elapsed time, measured child CPU and peak child RSS. Launcher-visible and payload CPU may overlap. The source and worker cursors live in `observer/` and `worker/`. Before releasing an ephemeral host, package both and keep the journal digest through a trusted channel separate from that archive. Restore into a new private path and run the worker before assuming all observations have been processed.

```sh
python -m qualification.frontier_journal pack /path/to/research-journal public-journal.zip
python -m qualification.frontier_journal restore public-journal.zip /path/to/restored-journal --sha256 TRUSTED_SHA256
python -m qualification.frontier_pass --state /path/to/restored-journal --worker-only
```

The retained bytes and lexical comparisons support research review. Production signing, governance, release admission and financial activation require separate controls. For durable user services and the published experiments, see the [research laboratory](EVOLUTION-RESEARCH.md).

## Français

Sur un hôte Linux de recherche, utilisez les mêmes commandes depuis la révision vérifiée. L’environnement doit disposer de Python 3.12 ou ultérieur, Bubblewrap, util-linux, d’espaces de noms utilisateur, d’OpenSSL et des dépendances du vérificateur historique. Le journal est un répertoire privé appartenant au compte de recherche. La première commande consulte les sources HTTPS autorisées et conserve les octets reçus. Le paramètre facultatif `--loopback-proxy-port PORT` sélectionne un relais HTTPS CONNECT autorisé sur 127.0.0.1. Par défaut, l’observateur établit ses connexions directement.

Le travailleur hors ligne dispose de son propre espace réseau. Seule l’interface de bouclage y est présente. Le code installé et les observations sont montés en lecture seule. La commande `--worker-only` reprend le journal sans interroger les éditeurs. Si `backlog` vaut `true`, répétez cette commande. Les interruptions, les indisponibilités et les hypothèses non confirmées restent dans les reçus.

Le fichier de sortie contient les empreintes des logiciels exécutés, les contrôles d’isolation et les mesures de ressources. Avant de libérer l’hôte, archivez les répertoires de l’observateur et du travailleur ensemble. Conservez l’empreinte du journal par un canal indépendant. Pour reprendre, restaurez-le dans un nouveau répertoire avec `--sha256`, puis exécutez `--worker-only`. Le compte de recherche conserve un rôle consultatif.
