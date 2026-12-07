"""Terminal-only mnemonic qualification on an isolated valueless native network."""

from argparse import ArgumentParser
from functools import partial
from getpass import GetPassWarning, getpass
from pathlib import Path
import json
import os
import sys
from urllib.parse import urlsplit
import warnings

from cryptogenesis import backup, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import PQ_ONLY_LAUNCH_PROFILE, make_policy
from cryptogenesis.native_accounts import Accounts
from cryptogenesis.wallet_app import CheckpointWalletHistory, desktop_instance
from cryptogenesis.wallet_sdk import Vault, inspect_receive, receive_card
from cryptogenesis.wallet_network import WalletNetwork
from .reference import PROFILE, SUITES, bip39_seed, candidate_account_id, decode_mnemonic, generate_mnemonic, recover_keys


COPY = {
    "en": {
        "warning": "Isolated TEST wallet. Use only words generated for this trial.",
        "words": "Write down these 24 English words",
        "repeat": "Enter the 24 words again",
        "restore_words": "Enter the 24 recovery words",
        "secret": "Optional secret (leave empty if you use none)",
        "repeat_secret": "Confirm the optional secret",
        "password": "Choose a local vault passphrase",
        "repeat_password": "Confirm the local vault passphrase",
        "select": "Choose the account number",
        "confirm": "Type yes to confirm",
        "yes": "yes",
        "spending": "Spending",
        "recovery": "Recovery",
        "new": "New account",
        "replacement": "Replacement keys awaiting signed rotation",
        "checkpoint": "Certified block",
        "unmatched": "No certified spending or recovery policy matches these words and secret in this account range.",
        "mismatch": "Confirmation differs. Check what you entered.",
        "cancelled": "Cancelled.",
    },
    "fr": {
        "warning": "Portefeuille TEST isolé. Utilisez uniquement des mots générés pour cet essai.",
        "words": "Notez ces 24 mots anglais",
        "repeat": "Entrez de nouveau les 24 mots",
        "restore_words": "Entrez les 24 mots de récupération",
        "secret": "Secret facultatif (laissez le champ vide si vous n’en utilisez pas)",
        "repeat_secret": "Confirmez le secret facultatif",
        "password": "Choisissez une phrase secrète pour ce coffre local",
        "repeat_password": "Confirmez la phrase secrète du coffre local",
        "select": "Choisissez le numéro du compte",
        "confirm": "Tapez oui pour confirmer",
        "yes": "oui",
        "spending": "Dépense",
        "recovery": "Récupération",
        "new": "Nouveau compte",
        "replacement": "Clés de remplacement en attente d’un renouvellement signé",
        "checkpoint": "Bloc certifié",
        "unmatched": "Aucune politique de dépense ou de récupération certifiée ne correspond à ces mots et à ce secret dans cette plage de comptes.",
        "mismatch": "La confirmation diffère. Vérifiez votre saisie.",
        "cancelled": "Opération annulée.",
    },
}


def _public(keys):
    return {name: key.public_key for name, key in keys.items()}


def discover(ledger, indexed_keys):
    """Find the current certified policy for each derived key pair."""
    if not SUITES.keys() <= set(ledger.active_algorithms):
        raise ValueError("this profile requires both active native signature families")
    accounts = ledger._state["accounts"]
    if isinstance(accounts, Accounts):
        credential = accounts.credential
    else:
        sought = {key for keys in indexed_keys.values() for key in _public(keys).values()}
        owners = {}
        for name, record in accounts.items():
            for role, policy in ((False, record["policy"]), (True, record.get("recovery"))):
                if policy is None:
                    continue
                for key in sought.intersection(policy["keys"].values()):
                    if key in owners:
                        raise ValueError("ambiguous certified credential ownership")
                    owners[key] = (name, role)
        credential = owners.get

    matches = []
    for index, keys in indexed_keys.items():
        public = _public(keys)
        claimed = {credential(value) for value in public.values()}
        if len(claimed) != 1 or None in claimed:
            continue
        account, recovery = claimed.pop()
        role = "recovery" if recovery else "spending"
        policy = accounts[account]["recovery" if recovery else "policy"]
        if policy["keys"] == public and policy["threshold"] == len(SUITES):
            matches.append({"account": account, "index": index, "role": role,
                            "policy_version": policy["version"], "policy": digest("key-one-certified-policy", policy)})
    return matches


def _say(message):
    print(message, file=sys.stderr, flush=True)


def _hidden(prompt):
    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        return getpass(prompt + " > ")


def _open_test_wallet(directory):
    network = WalletNetwork(directory / "network", allow_valueless_loopback=True)
    selected = network.describe()
    origin = urlsplit(selected["origin"] or "")
    if (selected["scope"] != "research" or origin.scheme != "http" or origin.hostname != "127.0.0.1"
            or network.profile["genesis"].get("launch_profile") != PQ_ONLY_LAUNCH_PROFILE):
        raise ValueError("select an independently pinned loopback native TEST wallet first")
    return CheckpointWalletHistory(network=network)


def _choose(words, ledger, matches):
    for no, result in enumerate(matches, start=1):
        _say(f'{no}. {result["account"]} · {words[result["role"]]} · v{result["policy_version"]}'
             f' · {words["checkpoint"]} {ledger.height}')
    if len(matches) == 1:
        return matches[0]
    answer = _hidden(words["select"])
    if not answer.isascii() or not answer.isdecimal() or not 1 <= int(answer) <= len(matches):
        raise ValueError(words["cancelled"])
    return matches[int(answer) - 1]


def _run(args):
    words = COPY[args.lang]
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise ValueError("a private interactive terminal is required")
    if not 0 <= args.index < 2**31:
        raise ValueError("select a valid account index")
    if args.action == "restore" and (not 1 <= args.count <= 16 or args.index + args.count > 2**31):
        raise ValueError("select a valid account index and a scan of 1 to 16 accounts")
    history = _open_test_wallet(args.data_dir)
    library = args.libcrypto or os.environ.get("CRYPTOGENESIS_LIBCRYPTO")
    if not library:
        raise ValueError("select the installed OpenSSL 3.5+ memory library")
    vault = Vault(args.data_dir / "vault", OpenSSLCrypto(memory_library=library))
    recover = recover_keys
    if args.botan_library is not None:
        from .botan_backend import BotanRecovery
        recover = partial(recover_keys, seed_to_key=BotanRecovery(args.botan_library, args.botan_sha256).key)
    with desktop_instance(vault.root):
        ledger = history.ledger()
        if vault._path(args.vault).exists() or vault._path(args.vault).is_symlink():
            raise ValueError("choose a new local vault name")
        _say(words["warning"])
        if args.action == "restore":
            phrase = _hidden(words["restore_words"])
            decode_mnemonic(phrase)
            secret = _hidden(words["secret"])
            indexed = {index: recover(vault.crypto, phrase, secret, ledger.chain_id, index)
                       for index in range(args.index, args.index + args.count)}
            matches = discover(ledger, indexed)
            if not matches:
                raise ValueError(words["unmatched"])
            selected = _choose(words, ledger, matches)
            keys = indexed[selected["index"]]
            del indexed
            card = None
        else:
            phrase = generate_mnemonic()
            _say(words["words"])
            _say(phrase)
            if decode_mnemonic(_hidden(words["repeat"])) != decode_mnemonic(phrase):
                raise ValueError(words["mismatch"])
            secret = _hidden(words["secret"])
            if secret and bip39_seed(phrase, _hidden(words["repeat_secret"])) != bip39_seed(phrase, secret):
                raise ValueError(words["mismatch"])
            keys = recover(vault.crypto, phrase, secret, ledger.chain_id, args.index)
            candidate = candidate_account_id(ledger.chain_id, keys)
            if candidate in ledger._state["accounts"] or discover(ledger, {args.index: keys}):
                raise ValueError("the generated keys already identify a certified account")
            role = "new" if args.action == "create" else "replacement"
            _say(f'{words[role]} · {candidate}')
            selected = {"account" if role == "new" else "key_identity": candidate,
                        "index": args.index, "role": role}
            card = inspect_receive(receive_card(ledger.chain_id, candidate, make_policy(_public(keys))),
                                   ledger, fresh=True) if role == "new" else None
        del phrase, secret
        if _hidden(words["confirm"]).strip().lower() != words["yes"]:
            raise ValueError(words["cancelled"])
        password = _hidden(words["password"])
        if password != _hidden(words["repeat_password"]):
            raise ValueError(words["mismatch"])
        current = history.ledger()
        if (current.tip, current.chain_id) != (ledger.tip, ledger.chain_id):
            raise ValueError("the verified head changed during confirmation")
        encrypted = backup._seal(canonical(wallet.wallet_document(keys)), password)
        vault.restore(args.vault, encrypted, password)
        print(json.dumps({"profile": PROFILE, "vault": args.vault, "chain_id": ledger.chain_id,
                          "certified_height": ledger.height, "certified_tip": ledger.tip, **selected,
                          **({"receive_card": card} if card is not None else {})}, sort_keys=True), flush=True)


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("create", "prepare-rotation", "restore"))
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--vault", default="key-one")
    parser.add_argument("--libcrypto", type=Path, help="absolute local OpenSSL 3.5+ library")
    parser.add_argument("--botan-library", type=Path, help="absolute Botan 3.14.1 TEST qualification library")
    parser.add_argument("--botan-sha256", help="independently retained SHA-256 of the Botan library")
    parser.add_argument("--index", type=int, default=0, help="account index or first index to restore")
    parser.add_argument("--count", type=int, default=8, help="number of indices to scan when restoring")
    parser.add_argument("--lang", choices=tuple(COPY), default="en")
    args = parser.parse_args(argv)
    if (args.botan_library is None) != (args.botan_sha256 is None):
        parser.error("the Botan qualification library and its independently retained SHA-256 are required together")
    try:
        _run(args)
    except (EOFError, KeyboardInterrupt, GetPassWarning):
        parser.exit(2, COPY[args.lang]["cancelled"] + "\n")
    except (OSError, ValueError) as error:
        parser.exit(2, str(error) + "\n")


if __name__ == "__main__":
    main()
