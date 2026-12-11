"""Bilingual TEST enrollment and live observation in the validator app."""

import json
from pathlib import Path
from queue import Empty, Queue
import subprocess
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import guardian_service
from .guardian_recovery import RecoveryBlocked, recover as recover_state
from .guardian_test import LiveObserver, approve_enrollment, create_identity, host_readiness
from .validator_status import EVIDENCE_ERRORS


TEXT = {
    "en": {
        "menu": "TEST operations", "live": "Watch live participation…", "join": "Prepare enrollment…",
        "live_title": "Live TEST participation", "join_title": "Prepare a TEST validator",
        "service": "Manage the local TEST service…", "service_title": "Local TEST validator service",
        "service_profile": "Approved service profile", "pin": "SHA-256 received separately",
        "service_scope": "This service runs in your Linux user session. Certified participation appears in the live TEST view.",
        "service_check": "Check service status", "service_install": "Install and start…",
        "service_restart": "Restart safely…", "service_stop": "Stop and disable…",
        "confirm_install": "Install this approved TEST role in your Linux user session and start it using its existing custody directory?",
        "confirm_restart": "Restart this TEST service against its current durable signing journal?",
        "confirm_stop": "Stop automatic operation for this TEST role? Contact your operator before stopping a role needed for quorum.",
        "service_missing": "This TEST service is ready to install.",
        "service_active": "The native service is running.", "service_inactive": "The native service is not running.",
        "service_metrics": "Role {role} · PID {pid} · Memory {memory}",
        "service_enabled": "Automatic startup is enabled for this user session.",
        "recovery": "Recover witnessed TEST history…", "recovery_title": "Recover witnessed TEST history",
        "recovery_scope": "Restore public state with your enrolled observer credential. Use the network and witness fingerprints received separately.",
        "recovery_profile": "Approved recovery profile", "recovery_profile_pin": "Network profile SHA-256",
        "recovery_witness_pin": "Witness policy fingerprint", "recovery_current": "Current signed checkpoint",
        "recovery_previous": "Earlier retained checkpoint", "recovery_output": "New recovery folder",
        "recovery_start": "Verify and recover", "recovery_working": "Authenticating the witness and replaying TEST certificates…",
        "recovery_incomplete": "Select the checkpoints and destination, then enter both independently received fingerprints.",
        "recovery_profile_blocked": "Recovery blocked. Check the approved TEST network profile and its SHA-256 with your operator.",
        "recovery_witness_blocked": "Recovery blocked. Ask the independent witness to confirm the policy fingerprint and both checkpoints.",
        "recovery_destination_blocked": "Recovery blocked. Choose a fresh folder name inside your private local storage.",
        "recovery_unavailable": "Recovery paused. Ask your operator to restore an enrolled proof provider, then retry in the same folder.",
        "recovery_setup_blocked": "Recovery blocked. Ask your operator to check the enrolled observer credential and selected files.",
        "recovery_platform": "Use the approved Unix observer device for this TEST recovery.",
        "recovery_done": "Verified TEST public state through height {height}. The recovery receipt is saved in {folder}.",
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
        "service": "Gérer le service TEST local…", "service_title": "Service local de validation TEST",
        "service_profile": "Profil de service approuvé", "pin": "Empreinte SHA-256 reçue séparément",
        "service_scope": "Ce service s’exécute dans votre session Linux. La participation certifiée apparaît dans le suivi TEST en direct.",
        "service_check": "Vérifier l’état du service", "service_install": "Installer et démarrer…",
        "service_restart": "Redémarrer en toute sécurité…", "service_stop": "Arrêter et désactiver…",
        "confirm_install": "Installer ce rôle TEST approuvé dans votre session Linux et le démarrer avec son dossier de garde actuel?",
        "confirm_restart": "Redémarrer ce service TEST avec son journal de signature actuel?",
        "confirm_stop": "Arrêter l’exploitation automatique de ce rôle TEST? Communiquez avec l’exploitant si ce rôle est nécessaire au quorum.",
        "service_missing": "Ce service TEST est prêt à être installé.",
        "service_active": "Le service natif est en cours d’exécution.", "service_inactive": "Le service natif est à l’arrêt.",
        "service_metrics": "Rôle {role} · PID {pid} · Mémoire {memory}",
        "service_enabled": "Le démarrage automatique est activé pour cette session.",
        "recovery": "Restaurer l’historique TEST attesté…", "recovery_title": "Restaurer l’historique TEST attesté",
        "recovery_scope": "Restaurez l’état public avec votre identité d’observation inscrite. Utilisez les empreintes du réseau et des témoins reçues séparément.",
        "recovery_profile": "Profil de restauration approuvé", "recovery_profile_pin": "SHA-256 du profil réseau",
        "recovery_witness_pin": "Empreinte de la politique des témoins", "recovery_current": "Point de contrôle signé actuel",
        "recovery_previous": "Point de contrôle antérieur conservé", "recovery_output": "Nouveau dossier de restauration",
        "recovery_start": "Vérifier et restaurer", "recovery_working": "Authentification des témoins et vérification des certificats TEST…",
        "recovery_incomplete": "Sélectionnez les points de contrôle et le dossier, puis saisissez les deux empreintes reçues séparément.",
        "recovery_profile_blocked": "Restauration bloquée. Vérifiez auprès de votre exploitant le profil réseau TEST approuvé et son SHA-256.",
        "recovery_witness_blocked": "Restauration bloquée. Demandez au témoin indépendant de confirmer l’empreinte de la politique et les deux points de contrôle.",
        "recovery_destination_blocked": "Restauration bloquée. Choisissez un nouveau nom de dossier dans votre espace local privé.",
        "recovery_unavailable": "Restauration suspendue. Demandez à l’exploitant de rétablir un fournisseur de preuves inscrit, puis réessayez dans le même dossier.",
        "recovery_setup_blocked": "Restauration bloquée. Demandez à l’exploitant de vérifier l’identité d’observation inscrite et les fichiers sélectionnés.",
        "recovery_platform": "Utilisez l’appareil Unix d’observation approuvé pour cette restauration TEST.",
        "recovery_done": "État public TEST vérifié jusqu’à la hauteur {height}. Le reçu de restauration est enregistré dans {folder}.",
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
        self.window.minsize(*((640, 500) if mode == "recovery" else (580, 350)))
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
        elif mode == "service":
            self.add_label(text["service_scope"])
            self.field("service_profile", "file")
            self.field("pin", None)
            self.button("service_check", lambda: self.manage_service("check"))
            self.button("service_install", lambda: self.manage_service("install"))
            self.button("service_restart", lambda: self.manage_service("restart"))
            self.button("service_stop", lambda: self.manage_service("stop"))
        elif mode == "recovery":
            self.add_label(text["recovery_scope"])
            for name, kind in (("recovery_profile", "file"), ("recovery_profile_pin", None),
                               ("recovery_witness_pin", None), ("recovery_current", "file"),
                               ("recovery_previous", "file"), ("recovery_output", "save")):
                self.field(name, kind)
            self.button("recovery_start", self.recover)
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

    def run(self, work, done, *, failed=None, loading="load"):
        if self.busy:
            return
        self.busy = True
        for widget in self.controls:
            widget.state(["disabled"])
        self.status.set(self.text[loading])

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
            elif failed is not None:
                failed(error)
            else:
                self.status.set(self.text["failed"] + "\n" + str(error))
        Thread(target=perform).start()
        self.window.after(80, finish)

    def inputs(self, *names, incomplete="failed"):
        values = [self.fields[name].get().strip() for name in names]
        if not all(values):
            self.status.set(self.text[incomplete])
            return None
        text_fields = ("role", "pin", "recovery_profile_pin", "recovery_witness_pin")
        return [value if name in text_fields else Path(value) for name, value in zip(names, values, strict=True)]

    def recover(self):
        if self.busy:
            return
        self.latest = None
        args = self.inputs("recovery_profile", "recovery_profile_pin", "recovery_witness_pin",
                           "recovery_current", "recovery_previous", "recovery_output", incomplete="recovery_incomplete")
        if args is None:
            return

        def complete(receipt):
            self.latest = receipt
            self.status.set(self.text["recovery_done"].format(height=receipt["checkpoint"]["height"], folder=args[-1]))

        def blocked(error):
            state = error.state if isinstance(error, RecoveryBlocked) else "recovery_setup_blocked"
            self.status.set(self.text[state])

        self.run(lambda: recover_state(*args), complete, failed=blocked, loading="recovery_working")

    def manage_service(self, action):
        args = self.inputs("service_profile", "pin")
        if args is None:
            return

        def confirmed(service):
            if action == "check":
                self.run(lambda: guardian_service.current(service), lambda data: self.show_service(service, data))
                return
            if not messagebox.askyesno(self.text["service_title"],
                                       self.text["confirm_" + action] + "\n\n" + service.identity,
                                       parent=self.window):
                self.status.set("")
                return
            command = {"install": guardian_service.install_and_start, "restart": guardian_service.restart,
                       "stop": guardian_service.stop}[action]
            self.run(lambda: command(service), lambda data: self.show_service(service, data))

        self.run(lambda: guardian_service.checked(*args)[0], confirmed)

    def show_service(self, service, data):
        if data["status"] == "not_installed":
            self.status.set(self.text["service_missing"])
            return
        running = data.get("active") == "active" and data.get("sub_state") == "running"
        memory = data.get("MemoryCurrent")
        details = self.text["service_metrics"].format(role=service.identity, pid=data.get("MainPID", "—"),
                                                      memory=f"{int(memory) / 1048576:.1f} MiB" if memory else "—")
        state = self.text["service_active" if running else "service_inactive"]
        if data["enabled"]:
            details += "\n" + self.text["service_enabled"]
        self.status.set(state + "\n" + details)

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
    modes.add_command(label=text["service"], command=lambda: GuardianPanel(root, text, "service"))
    modes.add_command(label=text["recovery"], command=lambda: GuardianPanel(root, text, "recovery"))
    menu.add_cascade(label=text["menu"], menu=modes)
    root.configure(menu=menu)
