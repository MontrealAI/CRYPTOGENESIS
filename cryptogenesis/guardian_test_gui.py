"""Bilingual TEST enrollment and live observation in the validator app."""

import json
from pathlib import Path
from queue import Empty, Queue
import subprocess
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .guardian_test import LiveObserver, approve_enrollment, create_identity, host_readiness
from .validator_status import EVIDENCE_ERRORS


TEXT = {
    "en": {
        "menu": "TEST operations", "live": "Watch live participation…", "join": "Prepare enrollment…",
        "live_title": "Live TEST participation", "join_title": "Prepare a TEST validator",
        "watch": "Connect to TEST", "browse": "Browse…", "profile": "Operator-provided live profile",
        "load": "Verifying network identity and reading native certificates…", "failed": "Check the selected files or contact your TEST operator.",
        "assigned": "Assigned and reachable. Awaiting a current certified co-signature.",
        "awaiting_admission": "Awaiting certified admission. Contact the enrolled operator.",
        "validating": "You are protecting the sovereign economy.",
        "synchronizing": "Verifying the next certified blocks…",
        "degraded": "An enrolled endpoint could not be reached. Check connectivity with your operator.",
        "retired": "This role has been retired in the certified roster.",
        "metrics": "{role} · TEST · Certified height {height} · Authenticated peers {online}/{total}",
        "clock": "Current participation requires a co-signature observed in this live session and matching fresh reports from both enrolled endpoints.",
        "details": "Copy last verified observation", "pause": "Pause live checks",
        "explain": "Create dedicated keys on this computer. Send only the public enrollment file to your authorized TEST operator.",
        "evidence": "Public evidence folder", "checkpoint": "Separately retained checkpoint",
        "storage": "Private local state folder", "role": "New role", "create": "Create TEST identity",
        "diagnostics": "Check this computer",
        "readiness": "Native TEST signing and verification passed.",
        "resources": "{machine} · Logical CPUs {cpu} · RAM {memory:.1f} GiB · Storage available {disk:.1f} GiB",
        "approve": "Approve reviewed admission…", "request": "Reviewed TEST admission file",
        "proof": "Name the public proof file", "local": "Private folder for this role",
        "consent": "Create native proof fragments for the selected TEST admission using your local signing keys?",
        "created": "Send this public file to your enrolled operator. Keep the wallet and transport key on this computer.",
        "approved": "Proof exported. Your operator must still obtain governor approvals and submit the admission for certification.",
    },
    "fr": {
        "menu": "Opérations TEST", "live": "Suivre la participation en direct…", "join": "Préparer l’inscription…",
        "live_title": "Participation TEST en direct", "join_title": "Préparer un validateur TEST",
        "watch": "Se connecter au réseau TEST", "browse": "Parcourir…", "profile": "Profil fourni par l’exploitant",
        "load": "Vérification de l’identité du réseau et des certificats natifs…",
        "failed": "Vérifiez les fichiers choisis ou contactez votre exploitant TEST.",
        "assigned": "Rôle affecté et joignable. En attente d’une cosignature certifiée récente.",
        "awaiting_admission": "En attente d’admission certifiée. Communiquez avec l’exploitant inscrit.",
        "validating": "Vous protégez l’économie souveraine.",
        "synchronizing": "Vérification des prochains blocs certifiés…",
        "degraded": "Un point de connexion inscrit est inaccessible. Vérifiez la connexion avec votre exploitant.",
        "retired": "Ce rôle a été retiré de la liste certifiée.",
        "metrics": "{role} · TEST · Hauteur certifiée {height} · Pairs authentifiés {online}/{total}",
        "clock": "La participation active exige une cosignature observée pendant cette session et deux relevés récents concordants de points de connexion inscrits.",
        "details": "Copier la dernière observation vérifiée", "pause": "Suspendre le suivi",
        "explain": "Créez des clés dédiées sur cet ordinateur. Transmettez uniquement le fichier public à votre exploitant TEST autorisé.",
        "evidence": "Dossier de preuves publiques", "checkpoint": "Point de contrôle conservé séparément",
        "storage": "Dossier local privé", "role": "Nouveau rôle", "create": "Créer une identité TEST",
        "diagnostics": "Vérifier cet ordinateur",
        "readiness": "La signature et la vérification natives TEST ont réussi.",
        "resources": "{machine} · Processeurs logiques {cpu} · Mémoire {memory:.1f} Gio · Stockage disponible {disk:.1f} Gio",
        "approve": "Autoriser l’admission examinée…", "request": "Demande d’admission TEST examinée",
        "proof": "Nommez le fichier de preuve publique", "local": "Dossier privé de ce rôle",
        "consent": "Créer les preuves natives de l’admission TEST sélectionnée avec vos clés de signature locales?",
        "created": "Transmettez ce fichier public à votre exploitant inscrit. Gardez le portefeuille et la clé de transport sur cet ordinateur.",
        "approved": "Preuve exportée. L’exploitant doit obtenir les approbations des gouverneurs et soumettre l’admission à la certification.",
    },
}


class GuardianPanel:
    def __init__(self, root, text, mode):
        self.text = text
        self.window = tk.Toplevel(root)
        self.window.title(text[f"{mode}_title"])
        self.window.minsize(580, 350)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.frame = ttk.Frame(self.window, padding=20)
        self.frame.pack(fill="both", expand=True)
        self.frame.columnconfigure(1, weight=1)
        self.row = 0
        self.fields = {}
        self.controls = []
        self.outcomes = Queue()
        self.busy = False
        self.observer = None
        self.timer = None
        self.latest = None
        self.mode = mode
        self.add_label(text[f"{mode}_title"], style="Section.TLabel")
        if mode == "live":
            self.field("profile", "file")
            self.button("watch", self.connect)
            self.button("pause", self.stop)
            self.button("details", self.copy)
        else:
            self.add_label(text["explain"])
            for name, kind in (("evidence", "dir"), ("checkpoint", "file"), ("storage", "dir"), ("role", None)):
                self.field(name, kind)
            self.button("diagnostics", self.diagnostics)
            self.button("create", self.create)
            self.button("approve", self.approve)
        self.status = tk.StringVar(self.window)
        self.add_label(textvariable=self.status)
        if mode == "live":
            self.add_label(text["clock"])

    def add_label(self, text="", **options):
        ttk.Label(self.frame, text=text, wraplength=530, justify="left", **options).grid(
            row=self.row, columnspan=3, sticky="ew", pady=(3, 7))
        self.row += 1

    def field(self, name, kind):
        value = self.fields[name] = tk.StringVar(self.window)
        ttk.Label(self.frame, text=self.text[name]).grid(row=self.row, column=0, sticky="w", padx=(0, 10), pady=4)
        entry = ttk.Entry(self.frame, textvariable=value)
        entry.grid(row=self.row, column=1, sticky="ew")
        self.controls.append(entry)
        if kind is not None:
            def pick():
                selected = self.pick(name, kind)
                if selected:
                    value.set(selected)
            button = ttk.Button(self.frame, text=self.text["browse"], command=pick)
            button.grid(row=self.row, column=2, padx=(8, 0))
            self.controls.append(button)
        self.row += 1

    def pick(self, name, kind):
        dialog = {"dir": filedialog.askdirectory, "file": filedialog.askopenfilename,
                  "save": filedialog.asksaveasfilename}[kind]
        return dialog(parent=self.window, title=self.text[name])

    def button(self, name, action):
        button = ttk.Button(self.frame, text=self.text[name], command=action)
        button.grid(row=self.row, columnspan=3, sticky="w", pady=3)
        self.controls.append(button)
        self.row += 1

    def run(self, work, done):
        if self.busy:
            return
        self.busy = True
        for widget in self.controls:
            widget.state(["disabled"])
        self.status.set(self.text["load"])

        def perform():
            try:
                self.outcomes.put((None, work()))
            except (*EVIDENCE_ERRORS, subprocess.SubprocessError) as error:
                self.outcomes.put((error, None))

        def finish():
            try:
                error, value = self.outcomes.get_nowait()
            except Empty:
                self.window.after(80, finish)
                return
            self.busy = False
            for widget in self.controls:
                widget.state(["!disabled"])
            if error is None:
                done(value)
            else:
                self.status.set(self.text["failed"] + "\n" + str(error))
        Thread(target=perform).start()
        self.window.after(80, finish)

    def inputs(self, *names):
        values = [self.fields[name].get().strip() for name in names]
        if not all(values):
            self.status.set(self.text["failed"])
            return None
        return [Path(value) if name != "role" else value for name, value in zip(names, values, strict=True)]

    def diagnostics(self):
        args = self.inputs("storage")
        if args is not None:
            self.run(lambda: host_readiness(*args), self.show_readiness)

    def show_readiness(self, report):
        gib = 1024 ** 3
        resources = self.text["resources"].format(machine=report["machine"], cpu=report["cpu_count"],
                                                 memory=report["memory_bytes"] / gib, disk=report["disk_free_bytes"] / gib)
        self.status.set(self.text["readiness"] + "\n" + resources)

    def create(self):
        inputs = self.inputs("evidence", "checkpoint", "role", "storage")
        if inputs is not None:
            self.run(lambda: create_identity(*inputs), lambda path: self.status.set(self.text["created"] + "\n" + str(path)))

    def approve(self):
        inputs = self.inputs("evidence", "checkpoint")
        if inputs is None:
            return
        local = self.pick("local", "dir")
        request = self.pick("request", "file") if local else ""
        proof = self.pick("proof", "save") if request else ""
        if proof and messagebox.askyesno(self.text["approve"], self.text["consent"], parent=self.window):
            self.run(lambda: approve_enrollment(*inputs, Path(local), Path(request), Path(proof)),
                     lambda path: self.status.set(self.text["approved"] + "\n" + str(path)))

    def connect(self):
        args = self.inputs("profile")
        if args is not None:
            self.stop()
            self.run(lambda: LiveObserver(*args), self.connected)

    def connected(self, observer):
        self.observer = observer
        self.refresh()

    def refresh(self):
        self.timer = None
        self.run(self.observer.refresh, self.show)

    def show(self, data):
        self.latest = data
        peers = data["peers_authenticated"]
        summary = self.text["metrics"].format(role=data["role"], height=data["height"],
                                              online=sum(peers.values()), total=len(peers))
        self.status.set(self.text[data["status"]] + "\n" + summary)
        self.timer = self.window.after(5000, self.refresh)

    def copy(self):
        if self.latest is not None:
            self.window.clipboard_clear()
            self.window.clipboard_append(json.dumps(self.latest, ensure_ascii=False, indent=2))

    def stop(self):
        if self.timer is not None:
            self.window.after_cancel(self.timer)
            self.timer = None
        if self.observer is not None:
            self.observer.close()
            self.observer = None
        self.latest = None
        self.status.set("")

    def close(self):
        if not self.busy:
            self.stop()
            self.window.destroy()


def add_menu(root, language):
    text = TEXT[language]
    menu = tk.Menu(root)
    modes = tk.Menu(menu, tearoff=False)
    modes.add_command(label=text["join"], command=lambda: GuardianPanel(root, text, "join"))
    modes.add_command(label=text["live"], command=lambda: GuardianPanel(root, text, "live"))
    menu.add_cascade(label=text["menu"], menu=modes)
    root.configure(menu=menu)
