"""Native recovery trial for disposable words on an isolated TEST network."""

from argparse import ArgumentParser
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from cryptogenesis import backup, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.wallet_app import desktop_instance
from cryptogenesis.wallet_sdk import Vault
from ..__main__ import COPY, _open_test_wallet, discover
from ..reference import decode_mnemonic, derive_inputs
from .botan_interop import VectorProvider


LABELS = {
    "en": {
        "title": "Recover a TEST wallet",
        "words": "24 recovery words",
        "secret": "Optional secret",
        "search": "Find wallet",
        "cancel": "Cancel",
        "check": "Check the 24 words and try again.",
        "ambiguous": "Several certified accounts match. Select a smaller range for this trial.",
        "found": "Wallet found",
        "unlock": "New local unlock passphrase",
        "repeat": "Confirm the local unlock passphrase",
        "device": "Set a passphrase for this device to keep the recovered wallet encrypted.",
        "short": "Use at least 16 characters for the device passphrase.",
        "restore": "Save recovered wallet",
        "failed": "The wallet could not finish. Check the certified history and try again.",
        "saved": "Recovered wallet saved",
        "done": "Close",
    },
    "fr": {
        "title": "Récupérer un portefeuille TEST",
        "words": "24 mots de récupération",
        "secret": "Secret facultatif",
        "search": "Trouver le portefeuille",
        "cancel": "Annuler",
        "check": "Vérifiez les 24 mots et réessayez.",
        "ambiguous": "Plusieurs comptes certifiés correspondent. Réduisez la plage pour cet essai.",
        "found": "Portefeuille trouvé",
        "unlock": "Nouvelle phrase de déverrouillage locale",
        "repeat": "Confirmez la phrase de déverrouillage locale",
        "device": "Choisissez une phrase de déverrouillage pour chiffrer le portefeuille sur cet appareil.",
        "short": "Utilisez au moins 16 caractères pour la phrase de déverrouillage.",
        "restore": "Enregistrer le portefeuille récupéré",
        "failed": "La récupération a été interrompue. Vérifiez l’historique certifié et réessayez.",
        "saved": "Portefeuille récupéré et enregistré",
        "done": "Fermer",
    },
}


class RecoveryTrial:
    def __init__(self, directory, botan, libcrypto, index=0, count=8, *, botan_sha256):
        if not 0 <= index < 2**31 or not 1 <= count <= 16 or index + count > 2**31:
            raise ValueError("select a valid TEST account index and a range of 1 to 16")
        self.history = _open_test_wallet(directory)
        self.vault = Vault(directory / "vault", OpenSSLCrypto(memory_library=libcrypto))
        self.provider = VectorProvider(botan, botan_sha256)
        self.indices = range(index, index + count)

    def find(self, phrase, secret):
        ledger = self.history.ledger()
        indexed = {
            index: {name: self.provider.key(name, seed) for name, seed in
                    derive_inputs(phrase, secret, ledger.chain_id, index).items()}
            for index in self.indices
        }
        matches = discover(ledger, indexed)
        return [(match, indexed[match["index"]], ledger.chain_id, ledger.height, ledger.tip) for match in matches]

    def save(self, name, selection, password):
        match, keys, chain, height, tip = selection
        current = self.history.ledger()
        if (current.chain_id, current.height, current.tip) != (chain, height, tip):
            raise ValueError("certified state changed during recovery")
        path = self.vault._path(name)
        if path.exists() or path.is_symlink():
            raise ValueError("select a new local TEST vault name")
        encrypted = backup._seal(canonical(wallet.wallet_document(keys)), password)
        self.vault.restore(name, encrypted, password)
        return {**match, "chain_id": chain, "certified_height": height, "certified_tip": tip}


class RecoveryWindow:
    def __init__(self, root, trial, name, lang):
        self.trial, self.name = trial, name
        self.copy, self.text = LABELS[lang], COPY[lang]
        self.result = self.selection = None
        self.root = root
        root.title(self.copy["title"])
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)
        self.frame = ttk.Frame(root, padding=24)
        self.frame.grid(sticky="nsew")
        self.frame.columnconfigure(0, weight=1)
        self.status = tk.StringVar(master=root)
        self.show_words()

    def _reset(self, title, message):
        for widget in self.frame.winfo_children():
            widget.destroy()
        self.status.set("")
        ttk.Label(self.frame, text=title, font=("TkDefaultFont", 16, "bold")).grid(sticky="w", pady=(0, 8))
        ttk.Label(self.frame, text=message, wraplength=450, justify="left").grid(sticky="w", pady=(0, 15))

    def _field(self, label):
        ttk.Label(self.frame, text=self.copy[label]).grid(sticky="w")
        entry = ttk.Entry(self.frame, width=52, show="•", exportselection=False)
        entry.grid(sticky="ew", pady=(3, 12))
        for event in ("<<Copy>>", "<<Cut>>"):
            entry.bind(event, lambda _: "break")
        return entry

    def _actions(self, label, action, *, cancel=True):
        ttk.Label(self.frame, textvariable=self.status, wraplength=450, foreground="#9d301a").grid(sticky="w")
        buttons = ttk.Frame(self.frame)
        buttons.grid(sticky="e", pady=(12, 0))
        if cancel:
            ttk.Button(buttons, text=self.copy["cancel"], command=self.root.destroy).pack(side="left", padx=(0, 8))
        self.primary = ttk.Button(buttons, text=self.copy[label], command=action)
        self.primary.pack(side="left")
        self.root.bind("<Return>", lambda _: self.primary.invoke())
        self.root.bind("<Escape>", lambda _: self.root.destroy())

    def show_words(self):
        self._reset(self.copy["title"], self.text["warning"])
        self.words = self._field("words")
        self.secret = self._field("secret")
        self._actions("search", self._find)
        self.words.focus_set()

    def _find(self):
        phrase = self.words.get()
        secret = self.secret.get()
        try:
            decode_mnemonic(phrase)
        except ValueError:
            self.status.set(self.copy["check"])
            return
        try:
            matches = self.trial.find(phrase, secret)
        except (ValueError, OSError):
            self.status.set(self.copy["failed"])
            return
        if len(matches) != 1:
            self.status.set(self.text["unmatched"] if not matches else self.copy["ambiguous"])
            return
        self.selection = matches[0]
        match, _, _, height, _ = self.selection
        self.words.delete(0, tk.END)
        self.secret.delete(0, tk.END)
        self._reset(self.copy["found"], self.copy["device"])
        detail = f'{match["account"]}\n{self.text[match["role"]]} · {self.text["checkpoint"]} {height}'
        ttk.Label(self.frame, text=detail, wraplength=450).grid(sticky="w", pady=(0, 12))
        self.password = self._field("unlock")
        self.repeat = self._field("repeat")
        self._actions("restore", self._save)
        self.password.focus_set()

    def _save(self):
        password = self.password.get()
        if password != self.repeat.get():
            self.status.set(self.text["mismatch"])
            return
        if not 16 <= len(password) <= 1024:
            self.status.set(self.copy["short"])
            return
        try:
            self.result = self.trial.save(self.name, self.selection, password)
        except (OSError, ValueError):
            self.status.set(self.copy["failed"])
            return
        self.password.delete(0, tk.END)
        self.repeat.delete(0, tk.END)
        self.selection = None
        self._reset(self.copy["saved"], self.result["account"])
        self._actions("done", self.root.destroy, cancel=False)
        self.primary.focus_set()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--botan", type=Path, required=True)
    parser.add_argument("--botan-sha256", required=True)
    parser.add_argument("--libcrypto", type=Path, required=True)
    parser.add_argument("--vault", default="key-one")
    parser.add_argument("--lang", choices=LABELS, default="en")
    parser.add_argument("--index", type=int, default=0)
    parser.add_argument("--count", type=int, default=8)
    args = parser.parse_args()
    trial = RecoveryTrial(args.data_dir, args.botan, args.libcrypto, args.index, args.count,
                          botan_sha256=args.botan_sha256)
    with desktop_instance(trial.vault.root):
        root = tk.Tk()
        RecoveryWindow(root, trial, args.vault, args.lang)
        root.mainloop()


if __name__ == "__main__":
    main()
