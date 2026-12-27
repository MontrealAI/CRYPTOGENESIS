# SOVEREIGN Ω · TEST RC7
## English · Offline installation

**No real funds. No public network.** This installs the archived NODE observer on Linux x86-64 and the TEST wallet on all listed desktops. Only the historical sample reaches block 6. It has no connection to the unresolved LIGHT request.

1. Compare the outer ZIP against the independently reviewed [release checksum](https://github.com/MontrealAI/CRYPTOGENESIS/blob/main/research/genesis_test/rc7_desktop/RC7.sha256) at the approved revision. Check the provenance for that same revision using the [verification guide](https://github.com/MontrealAI/CRYPTOGENESIS/tree/main/research/genesis_test/rc7_desktop). Stop on a mismatch. Extract into a new private folder and open a terminal in the folder containing `start.py`.
2. Choose the command for your platform. Use a normal user account and a fresh local destination outside the kit. Omit the destination to check the inner archive without installing. No online package download is needed during installation.
3. Expect a successful exit, `installation.json` and no `INCOMPLETE` file. The recovery test uses a temporary example. No background service starts. Keep failed installations for diagnosis.

| Platform | Prerequisites | Command |
|---|---|---|
| Linux x86-64 | CPython 3.12.16 with venv, Bash, libsodium and OpenSSL 3.5+ in Python and the shell | `python3.12 -IB start.py "$HOME/omega-rc7"` |
| Mac, Apple silicon or Intel | CPython 3.14.10 with venv | `python3.14 -IB start.py "$HOME/omega-rc7"` |
| Windows x64, PowerShell | CPython 3.14.10 with venv and Python launcher | `py -3.14 -IB start.py "$HOME\omega-rc7"` |

**Returning to a TEST wallet** · Reopen the same private TEST data folder with the same network. A new folder cannot recover previous holds. Keep profiles, keys and backups separate between networks. An interrupted transfer stays pending. Check the original ID in verified history before taking any further action. Never retry or clear the original 25 TEST request. This installer never imports a wallet or contacts a gateway. Do not enter operational recovery secrets.

The Linux pair also contains unconfigured browser files. Extract the inner archive separately to use its [local checks](https://github.com/MontrealAI/CRYPTOGENESIS/blob/main/research/genesis_test/rc7_pair/START.md). The NODE sample and browser files do not provide a live endpoint.

## Français · Installation hors ligne

**Aucun fonds réel. Aucun réseau public.** Le nœud observateur d’archives est réservé à Linux x86-64. Le portefeuille TEST fonctionne pour les contrôles décrits sur les trois plateformes. Seul l’exemple historique atteint le bloc 6. Il ne règle aucune demande LIGHT.

1. Comparez le ZIP extérieur à [l’empreinte vérifiée séparément](https://github.com/MontrealAI/CRYPTOGENESIS/blob/main/research/genesis_test/rc7_desktop/RC7.sha256) pour la révision approuvée. Vérifiez la provenance à cette même révision avec le [guide](https://github.com/MontrealAI/CRYPTOGENESIS/tree/main/research/genesis_test/rc7_desktop). En cas d’écart, arrêtez. Extrayez le ZIP dans un nouveau dossier privé. Ouvrez le terminal dans le dossier où se trouve `start.py`.
2. Sous un compte ordinaire, choisissez la commande adaptée. La destination doit être un nouveau dossier local hors de la trousse. Pour vérifier l’archive intérieure sans installer, omettez le chemin de destination. Aucun téléchargement de paquet n’est nécessaire pendant l’installation.
3. Vérifiez que la commande a réussi, que le fichier `installation.json` existe et que le marqueur `INCOMPLETE` est absent. L’essai de reprise utilise des données temporaires. Aucun service ne démarre en arrière-plan. Conservez tout dossier incomplet pour le diagnostic.

| Plateforme | Prérequis | Commande |
|---|---|---|
| Linux x86-64 | CPython 3.12.16 avec venv, Bash, libsodium et OpenSSL 3.5+ dans Python et le terminal | `python3.12 -IB start.py --fr "$HOME/omega-rc7"` |
| Mac, puce Apple ou Intel | CPython 3.14.10 avec venv | `python3.14 -IB start.py --fr "$HOME/omega-rc7"` |
| Windows x64, PowerShell | CPython 3.14.10 avec venv et lanceur Python | `py -3.14 -IB start.py --fr "$HOME\omega-rc7"` |

**Reprendre un portefeuille TEST** · Rouvrez le dossier privé d’origine sur le même réseau. Un dossier vide ne rétablit pas les opérations en attente. Séparez les profils, clés et sauvegardes de chaque réseau. Après une interruption, gardez l’opération en attente et vérifiez son identifiant dans l’historique certifié avant toute autre action. Ne renvoyez et n’effacez jamais la demande initiale de 25 TEST. L’installation n’importe aucun portefeuille et ne contacte aucune passerelle. Ne saisissez aucun secret d’exploitation.

L’archive intérieure contient aussi deux pages Web sans réseau préconfiguré. Pour les [contrôles locaux](https://github.com/MontrealAI/CRYPTOGENESIS/blob/main/research/genesis_test/rc7_pair/START.md), extrayez-la séparément. L’exemple du nœud et les pages Web ne donnent accès à aucun service public.
