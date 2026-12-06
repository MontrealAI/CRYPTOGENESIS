# Supervised Prague V5 operation

[Français](#français)

Each enrolled Linux peer can preload the authenticated Prague V5 interpreter and fork a fresh isolated child for each message. The installed broker still validates every state read and worker result. The certified execution profile, signed authorization, fees and history format are the same for both launch modes.

Use `--prague-workers 1` with `python -I -m qualification.live_peer run` and the peer's existing pinned inputs. For Ubuntu service staging with a wheel that includes supervision, pass the same option to `deploy/install-ubuntu-testnet.py`. An omitted option selects the stock launcher. Review the rendered unit and retain the existing certified checkpoint before applying an authorized service change.

The worker count bounds simultaneous supervised and fallback children per peer. Each child uses the issued syscall and resource limits. A peer at capacity reports worker unavailability so a later attempt can proceed. If the supervisor cannot start or launch a child, the peer reports the fallback and runs the same message through the stock launcher. An interruption after the broker starts exchanging data fails that attempt. Subsequent requests can use a fresh worker.

Check the service journal for supervisor startup or launch failures. Compare the peer's certified tip to the enrolled observer's independently retained checkpoint. Review process and memory consumption for the workload before increasing the worker count. To return to stock operation, select the stock launcher on a controlled restart with the same certified state and signing journal.

## Français

Chaque pair Linux inscrit peut précharger l’interpréteur Prague V5 authentifié et créer un processus isolé neuf pour chaque message. Le courtier installé vérifie chaque lecture de l’état et chaque résultat du processus. Les deux modes conservent le profil d’exécution certifié, les autorisations signées, les frais et le format d’historique.

Ajoutez `--prague-workers 1` à `python -I -m qualification.live_peer run` avec les paramètres épinglés du pair. Lors de la préparation d’un service Ubuntu avec un paquet wheel qui inclut cette option, transmettez-la aussi à `deploy/install-ubuntu-testnet.py`. L’option est facultative. Par défaut, le lanceur standard est utilisé. Examinez l’unité produite et conservez le point de contrôle certifié avant toute modification autorisée du service.

Le nombre choisi borne le total des processus supervisés ou lancés en repli. Chaque processus respecte les limites de ressources et d’appels système du profil publié. À pleine capacité, le pair signale l’indisponibilité du processus. Si le superviseur ne peut démarrer ou créer un processus, le pair consigne le repli et utilise le lanceur standard. Une interruption au cours des échanges avec le courtier fait échouer cette tentative. Les demandes suivantes peuvent utiliser un nouveau processus.

Vérifiez le journal du service et comparez la tête certifiée du pair au point de contrôle conservé par l’observateur inscrit. Examinez le nombre de processus et la mémoire utilisée avant d’augmenter la capacité. Pour revenir au lanceur standard, effectuez un redémarrage contrôlé en conservant l’état certifié et le journal de signature.
