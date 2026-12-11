"""Offline English and French graphical interface for native TEST evidence."""

import json
from locale import getlocale
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .validator_status import EVIDENCE_ERRORS, verify

COPY = {
    "en": {
        "title": "SOVEREIGN Ω Validator", "subtitle": "Verify your TEST validator at a checkpoint",
        "intro": "Choose the public history folder and the checkpoint you received separately from a trusted operator or observer.",
        "role": "Validator role", "evidence": "Public history folder", "checkpoint": "Trusted checkpoint file",
        "browse": "Browse…", "verify": "Verify participation", "restore": "Recover public state…",
        "choose": "Choose a name for the new recovery folder", "copy": "Copy verification details",
        "empty": "Choose the public history, checkpoint and role to begin.",
        "busy": "Verifying native signatures and replaying the history…",
        "assigned": "Eligible and assigned. Check synchronization and exclusive key custody before signing.",
        "standby": "Eligible, outside this committee. Stay synchronized and wait for a certified rotation.",
        "retired": "Retirement certified. Keep this signer stopped.",
        "absent": "No certified enrollment. Check your role and enrollment with your operator.",
        "voted": "Co-signed {count} certified block(s). Most recent signature at height {last}.",
        "none": "No verified block certificate contains this role’s signature.",
        "verified": "Height {height} verified · Quorum {quorum} of {seats}",
        "recovered": "Public state recovered without signing keys.",
        "scope": "Historical evidence only. Live connection and health are unverified. Real-value rewards are inactive.",
        "failed": "Verification or recovery could not finish. Check the selected files. For recovery, use a new folder.",
        "details": "Show error details", "copied": "Verification details copied.",
    },
    "fr": {
        "title": "Validateur SOVEREIGN Ω", "subtitle": "Vérifiez votre validateur TEST à un point de contrôle",
        "intro": "Choisissez l’historique public et le point de contrôle reçu séparément d’un exploitant ou d’un observateur de confiance.",
        "role": "Rôle du validateur", "evidence": "Dossier de l’historique public",
        "checkpoint": "Point de contrôle de confiance", "browse": "Parcourir…",
        "verify": "Vérifier la participation", "restore": "Restaurer l’état public…",
        "choose": "Nommez le nouveau dossier de restauration", "copy": "Copier les détails de vérification",
        "empty": "Choisissez l’historique public, le point de contrôle et le rôle.",
        "busy": "Vérification des signatures natives et rejeu de l’historique…",
        "assigned": "Admissible et affecté. Vérifiez la synchronisation et la garde exclusive des clés avant de signer.",
        "standby": "Admissible, hors du comité actuel. Restez synchronisé en attendant une rotation certifiée.",
        "retired": "Retrait certifié. Laissez le service de signature à l’arrêt.",
        "absent": "Aucune inscription certifiée. Vérifiez le rôle et l’inscription auprès de votre exploitant.",
        "voted": "A cosigné {count} bloc(s) certifié(s). Dernière signature à la hauteur {last}.",
        "none": "Aucun certificat de bloc vérifié ne contient la signature de ce rôle.",
        "verified": "Hauteur {height} vérifiée · Quorum de {quorum} sur {seats}",
        "recovered": "État public restauré sans clés de signature.",
        "scope": "Preuves historiques uniquement. La connexion et l’état de fonctionnement en direct restent à vérifier. La rémunération en valeur réelle est inactive.",
        "failed": "La vérification ou la restauration a échoué. Vérifiez les fichiers choisis. Pour la restauration, choisissez un nouveau dossier.",
        "details": "Afficher les détails de l’erreur", "copied": "Détails de vérification copiés.",
    },
}


class ValidatorWindow:
    def __init__(self, root, lang):
        self.root = root
        self.text = text = COPY[lang]
        self.result = None
        self.error = None
        self.busy = False
        self.outcome = Queue()
        self.values = {name: tk.StringVar(root) for name in ("role", "evidence", "checkpoint")}
        self.status = tk.StringVar(root, text["empty"])
        self.detail = tk.StringVar(root)
        self.feedback = tk.StringVar(root)
        root.title(text["title"])
        root.minsize(550, 540)
        root.geometry("720x570")
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.columnconfigure(0, weight=1)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("Title.TLabel", font=("TkDefaultFont", 22, "bold"))
        style.configure("Section.TLabel", font=("TkDefaultFont", 13, "bold"))
        style.configure("TButton", padding=(12, 5))
        frame = ttk.Frame(root, padding=20)
        frame.grid(sticky="nsew")
        frame.columnconfigure(1, weight=1)
        ttk.Label(frame, text=text["title"], style="Title.TLabel").grid(columnspan=3, sticky="w")
        ttk.Label(frame, text=text["subtitle"], style="Section.TLabel").grid(row=1, columnspan=3, sticky="w", pady=(10, 2))
        self.wrapped(frame, 2, text=text["intro"])
        self.inputs = []
        for row, (name, value) in enumerate(self.values.items(), start=3):
            ttk.Label(frame, text=text[name]).grid(row=row, column=0, sticky="w", padx=(0, 12), pady=4)
            entry = ttk.Entry(frame, textvariable=value)
            entry.grid(row=row, column=1, sticky="ew", pady=4)
            self.inputs.append(entry)
            value.trace_add("write", self.reset)
            if name == "role":
                entry.focus_set()
                continue
            button = ttk.Button(frame, text=text["browse"], command=lambda key=name: self.browse(key))
            button.grid(row=row, column=2, padx=(10, 0), pady=4)
            self.inputs.append(button)
        bar = ttk.Frame(frame)
        bar.grid(row=6, columnspan=3, sticky="w", pady=(12, 14))
        self.verify_button = ttk.Button(bar, text=text["verify"], command=self.start)
        self.verify_button.pack(side="left", padx=(0, 10))
        self.restore_button = ttk.Button(bar, text=text["restore"], command=self.choose_restore)
        self.restore_button.pack(side="left")
        ttk.Separator(frame).grid(row=7, columnspan=3, sticky="ew")
        self.wrapped(frame, 8, textvariable=self.status, style="Section.TLabel")
        self.wrapped(frame, 9, textvariable=self.detail)
        self.wrapped(frame, 10, text=text["scope"])
        self.copy_button = ttk.Button(frame, text=text["copy"], command=self.copy)
        self.copy_button.grid(row=11, columnspan=3, sticky="w", pady=(8, 0))
        self.error_button = ttk.Button(frame, text=text["details"], command=self.show_error)
        self.error_button.grid(row=12, columnspan=3, sticky="w", pady=(8, 0))
        self.wrapped(frame, 13, textvariable=self.feedback)
        self.update_controls()

    def wrapped(self, frame, row, **options):
        label = ttk.Label(frame, justify="left", **options)
        label.grid(row=row, columnspan=3, sticky="ew", pady=(4, 3))
        frame.bind("<Configure>", lambda event: label.configure(wraplength=max(200, event.width - 40)), add=True)

    def browse(self, key):
        if key == "evidence":
            chosen = filedialog.askdirectory(parent=self.root, title=self.text[key], mustexist=True)
        else:
            chosen = filedialog.askopenfilename(parent=self.root, title=self.text[key],
                                                filetypes=[("JSON", "*.json"), ("*", "*")])
        if chosen:
            self.values[key].set(chosen)

    def update_controls(self):
        complete = all(value.get().strip() for value in self.values.values())
        self.verify_button.configure(state="normal" if complete and not self.busy else "disabled")
        self.restore_button.configure(state="normal" if self.result and not self.busy else "disabled")
        for widget in self.inputs:
            widget.configure(state="disabled" if self.busy else "normal")
        if self.result and not self.busy:
            self.copy_button.grid()
        else:
            self.copy_button.grid_remove()
        if self.error:
            self.error_button.grid()
        else:
            self.error_button.grid_remove()

    def reset(self, *_):
        self.result = self.error = None
        self.status.set(self.text["empty"])
        self.detail.set("")
        self.feedback.set("")
        self.update_controls()

    def start(self, destination=None):
        if self.busy:
            return
        self.reset()
        self.busy = True
        self.status.set(self.text["busy"])
        self.update_controls()
        folder = Path(self.values["evidence"].get())
        pin = Path(self.values["checkpoint"].get())
        role = self.values["role"].get().strip()

        def replay():
            try:
                report = verify(folder, pin, role, destination=destination)
            except EVIDENCE_ERRORS as error:
                self.outcome.put((None, str(error)))
            else:
                self.outcome.put((report, None))

        Thread(target=replay).start()
        self.root.after(60, self.finish)

    def finish(self):
        try:
            self.result, self.error = self.outcome.get_nowait()
        except Empty:
            self.root.after(60, self.finish)
            return
        self.busy = False
        report = self.result
        if report is None:
            self.status.set(self.text["failed"])
        else:
            self.status.set(self.text["verified"].format(height=report["checkpoint"]["height"],
                                                         seats=report["roster_size"], quorum=report["quorum"]))
            vote_summary = (self.text["voted"].format(count=report["blocks_cosigned"],
                                                     last=report["last_cosigned_height"])
                            if report["blocks_cosigned"] else self.text["none"])
            self.detail.set(self.text[report["roster_status"]] + "\n" + vote_summary)
            if report["public_state_restored"]:
                self.feedback.set(self.text["recovered"])
        self.update_controls()

    def choose_restore(self):
        selected = filedialog.asksaveasfilename(parent=self.root, title=self.text["choose"])
        if selected:
            self.start(Path(selected))

    def copy(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(json.dumps(self.result, ensure_ascii=False, indent=2))
        self.feedback.set(self.text["copied"])

    def show_error(self):
        messagebox.showerror(self.text["title"], self.error, parent=self.root)

    def close(self):
        if not self.busy:
            self.root.destroy()


def launch(lang=None):
    lang = lang or ("fr" if (getlocale()[0] or "").startswith("fr") else "en")
    try:
        root = tk.Tk()
    except tk.TclError as error:
        raise RuntimeError("Open the validator console from a graphical desktop, or use its evidence flags.") from error
    from .guardian_test_gui import add_menu

    ValidatorWindow(root, lang)
    add_menu(root, lang)
    root.mainloop()
