# SOVEREIGN KEY Ω · RC.13

## Recover a native TEST account from 24 words

On Linux and macOS, a wallet enrolled with SOVEREIGN KEY Ω can recover its current keys from its 24 English words and the same optional secret. For a conventional vault, see **Back up, rotate and recover** in the included [wallet guide](WALLET-EN.md). This terminal journey is qualified for a locally verified, valueless TEST network.

1. On the new installation, open the desktop wallet with `--valueless-loopback-gateway`, select the independently pinned native TEST profile and its local HTTP gateway at `127.0.0.1`, and sync. Close the wallet and its local service.
2. From the directory containing the authenticated release wheel, run the commands below in a private terminal. They use the default desktop data folder. If you launched the wallet with a custom `--data-dir`, set `wallet_dir` to that same folder.

```sh
python3 -m venv sovereign-key-test
key_python="$PWD/sovereign-key-test/bin/python"
"$key_python" -I -m pip install --no-index --no-deps ./cryptogenesis_omega-0.1.0-py3-none-any.whl
wallet_dir=$("$key_python" -I -c 'from cryptogenesis.wallet_app import default_storage; print(default_storage())')
if [ "$(uname -s)" = Darwin ]; then
  crypto_library="$(brew --prefix openssl@3)/lib/libcrypto.3.dylib"
  export CRYPTOGENESIS_LIBSODIUM="$(brew --prefix libsodium)/lib/libsodium.dylib"
else
  crypto_library=$(ldd "$(command -v openssl)" | awk '$1 == "libcrypto.so.3" && $2 == "=>" {print $3}')
fi
```

3. Run the restore command, then enter the words and optional secret at its private prompts. Check the account, role and certified height before choosing the new local unlock passphrase. Reopen the wallet to use the restored vault.

```sh
"$key_python" -I -m qualification.sovereign_key_recovery restore \
  --data-dir "$wallet_dir" --libcrypto "$crypto_library" --vault restored-key-one
```

To create a **new** TEST identity with words, use `create` in place of `restore` and pick a fresh vault name. A funded TEST sponsor must register the new account. The Windows candidate covers derivation and encrypted-vault checks. The full terminal journey is qualified on Linux and macOS.

## Retrouver un compte TEST natif avec 24 mots

Sous Linux et macOS, un compte inscrit avec SOVEREIGN KEY Ω peut retrouver ses clés en vigueur à partir des 24 mots anglais et du même secret facultatif. Pour un coffre classique, consultez la section **Sauvegarder, renouveler et récupérer** du [guide du portefeuille](WALLET-FR.md) ci-joint. Cette procédure en terminal est qualifiée sur un réseau TEST local vérifié, sans valeur financière.

1. Sur la nouvelle installation, ouvrez le portefeuille avec `--valueless-loopback-gateway`, sélectionnez le profil TEST natif dont vous avez vérifié l’empreinte indépendamment et sa passerelle HTTP locale sur `127.0.0.1`, puis synchronisez. Fermez le portefeuille et son service local.
2. Depuis le dossier contenant le paquet Python authentifié de cette version, exécutez les commandes ci-dessous dans un terminal privé. Elles utilisent le dossier de données par défaut. Si vous avez lancé le portefeuille avec `--data-dir`, affectez ce même dossier à `wallet_dir`.

```sh
python3 -m venv sovereign-key-test
key_python="$PWD/sovereign-key-test/bin/python"
"$key_python" -I -m pip install --no-index --no-deps ./cryptogenesis_omega-0.1.0-py3-none-any.whl
wallet_dir=$("$key_python" -I -c 'from cryptogenesis.wallet_app import default_storage; print(default_storage())')
if [ "$(uname -s)" = Darwin ]; then
  crypto_library="$(brew --prefix openssl@3)/lib/libcrypto.3.dylib"
  export CRYPTOGENESIS_LIBSODIUM="$(brew --prefix libsodium)/lib/libsodium.dylib"
else
  crypto_library=$(ldd "$(command -v openssl)" | awk '$1 == "libcrypto.so.3" && $2 == "=>" {print $3}')
fi
```

3. Exécutez la commande de restauration. Entrez les mots et le secret facultatif aux invites privées. Vérifiez le compte, le rôle et la hauteur certifiée avant de choisir la nouvelle phrase de déverrouillage locale. Rouvrez le portefeuille pour accéder au coffre restauré.

```sh
"$key_python" -I -m qualification.sovereign_key_recovery restore \
  --data-dir "$wallet_dir" --libcrypto "$crypto_library" --vault restored-key-one --lang fr
```

Pour créer une **nouvelle** identité TEST à partir de mots, remplacez `restore` par `create` et choisissez un nouveau nom de coffre. Un parrain disposant d’unités TEST doit inscrire le compte. Sous Windows, la qualification couvre la dérivation et le coffre chiffré. Le parcours complet en terminal est qualifié sous Linux et macOS.
