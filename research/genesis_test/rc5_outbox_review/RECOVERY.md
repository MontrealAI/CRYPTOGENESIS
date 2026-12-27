# RC5 TEST · Interrupted payment review

This isolated Linux review combines the native payment guard from #385 with the checkpoint fix from #386. It leaves #384, the shipped wallet and the wheel unchanged. The desktop fixture runs on loopback with disposable credentials. It has no live operator, gateway or grant authority.

## Wallet behavior

- Reopen a wallet after loss of the response or interruption of a write. Activity lists each exact transaction ID once, including a temporary file with no published name and two names for the same inode.
- Use **Verify** to look up that ID in locally verified history. A missing receipt leaves the payment unresolved. Keep the original files and do not resend it. A stale retry request cannot publish. No receipt query is forwarded to a gateway.
- A valid sender or fee sponsor reservation blocks the same nonce, including a change of role. Other reservations remain available. A damaged or ambiguous inventory stops all sends and hides the incomplete list.
- An ordinary named copy can be removed only after receipt verification and explicit confirmation. The server rechecks both the files and receipt. Linked and staged files stay in place.
- A stock wallet can create a 0755 or 0750 intermediate directory on the first payment. Only those additional access modes are accepted, below a checked private root. The pending directory and files stay private. A setgid parent preserves its original mode. New network directories are created private. Existing permissions are never rewritten.

Use the native exclusive instance lock. This assumes a cooperating single desktop and a trusted user account. The checks do not establish cross-device exclusion, independent custody, public uptime or a recovery procedure for loss of the original disk.

## Reproduce

On Linux, follow the wheel identity and installation instructions in [README.md](README.md). Use a temporary empty working directory and an authenticated RC5 TEST wheel. The browser preview applies the two static asset changes only to the separate scratch copy. Keep the original wheel and installation intact.

```sh
set -eu
ulimit -c 0
umask 077
review="$PWD"
work=$(mktemp -d)
echo "dc740950a2ef6c606044b13aeca1a5591d414716cc8de8f9b132ce61b30eb825  $WHEEL" | sha256sum -c -
python3 -m venv "$work/venv"
py="$work/venv/bin/python"
unset PYTHONPATH
"$py" -I -m pip install --no-index --no-deps "$WHEEL"
"$py" -B -m unittest -v test_guard test_permissions test_inherited_group
"$py" -Bu cross_fee.py
"$py" -Bu check_desktop.py --http-only
"$py" -I -m pip install playwright==1.62.0
"$py" -I -m playwright install chromium
mkdir "$work/preview"
cp -R "$("$py" -I -c 'import pathlib,cryptogenesis; print(pathlib.Path(cryptogenesis.__file__).parent)')" "$work/preview/"
cd "$work/preview"
git apply --check "$review/desktop.patch"
git apply "$review/desktop.patch"
PYTHONPATH="$PWD" "$py" -Bu "$review/check_desktop.py"
```

The Chromium test also requires the Linux browser runtime dependencies. Run this only with disposable data. The full test includes all HTTP assertions. It checks both locales at a 390-pixel viewport, a stale browser tab, incorrect receipts and explicit removal of a certified disposable copy.

From the repository root, use the normal qualification environment with the ordinary source registry for the two owner regressions. The first group covers the six clock and claim tests. The second connects the owner pipe, coordinator, persistence and publication to a synthetic seat transport. It reopens seven heights, checks eight acceptance records, and rejects a separately valid, backdated child. The optional Node test exercises the saved-history rules.

```sh
python3 -B -m unittest discover -s tests -p 'test_community_checkpoint_clock.py' -v
python3 -B research/genesis_test/browser_visitor_service/renewal_review/check_saved_same_second.py
```

## Français · Paiement interrompu

Dans **Activité**, choisissez **Vérifier** pour consulter l’historique validé sur cet appareil. L’absence de reçu ne prouve pas un échec. Conservez les fichiers et ne renvoyez pas le paiement. Une ancienne fenêtre ne peut pas le renvoyer. Le portefeuille bloque les opérations qui réutilisent le même numéro de séquence du payeur ou du parrain. Un dossier incomplet suspend tous les envois.

Seule une copie ordinaire accompagnée d’un reçu vérifié peut être retirée après confirmation. Les fichiers temporaires et leurs liens sont préservés. La consultation du reçu reste locale.

Cet essai Linux utilise des identités jetables sur une seule machine. Les essais de reprise relisent sept blocs et refusent un point de contrôle antidaté. Aucun versement Community, aucune mise en service et aucune modification du portefeuille distribué.
