"""English and French offline operator interface for dynamic SOV evidence."""

from locale import getlocale
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
import json
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .validator_sov_status import DISPLAY_TITLE, verify
from .validator_status import EVIDENCE_ERRORS


COPY = {
    "en": {
        "subtitle": "Validator enrollment and retirement",
        "intro": "Choose the public evidence folder. Enter the chain ID and witness policy commitment verified through a separate trusted channel.",
        "role": "Validator role", "evidence": "Public evidence folder", "chain_id": "Trusted chain ID",
        "witness_pin": "Trusted witness policy commitment", "browse": "Browse…",
        "join": "Verify join", "retire": "Verify retirement", "replace": "Verify replacement",
        "recover": "Recover public state…", "destination": "Choose a new public observer folder",
        "copy": "Copy public verification details", "details": "Verification error details",
        "pending": "Pending", "action_needed": "Action needed", "syncing": "Syncing",
        "ready": "Ready", "active": "Active", "degraded": "Degraded",
        "hold": "{ready} and {active} require verified runtime enrollment, local signer and journal readiness, and transport cutover. Voting remains on hold.",
        "invalid": "The public evidence or its trust anchors could not be verified. Check the details and request the current witnessed record.",
        "verified": "Witnessed height {height} · Quorum {quorum} of {seats}",
        "assigned": "The role is in the certified roster.", "absent": "The role is absent from the certified roster.",
        "retired": "The role is outside the current roster and recorded as retired.",
        "add": "The join was certified at height {height}.",
        "retire_event": "The retirement was certified at height {height}.",
        "replacement_in": "The replacement admitted this role at height {height}.",
        "replacement_out": "The replacement removed this role at height {height}.",
        "no_event": "The selected action has no certified transition for this role in the verified history.",
        "historical_vote": "Most recent co-signature in the verified history was at height {height}.",
        "restored": "Public state recovered to a new observer folder. Signer custody and vote journals stay separate.",
        "copied": "Public verification details copied.",
        "continuity": "Review signature continuity",
        "continuity_checkpoint": "Family-loss scenarios at witnessed height {height}",
        "family_loss": "With {algorithm} unavailable, {validators} validator policies meet their thresholds and the quorum requires {validator_quorum}. {governors} governor policies meet their thresholds and their quorum requires {governor_quorum}.",
        "modeled_halt": "This scenario requires a safe halt.",
        "modeled_thresholds": "Both quorum thresholds remain available in this model.",
        "owner_proof": "Check owner backup access in the verified local wallet. The certified account policy and any recovery execution need their own verification.",
        "operator_pause": "Confirm a signer pause and actual chain progress separately with the enrolled operators and independent witness.",
        "recovery_evidence": "Qualified recovery requires its own exact-profile evidence. This review establishes the modeled policy thresholds.",
    },
    "fr": {
        "subtitle": "Inscription et retrait d’un validateur",
        "intro": "Choisissez le dossier public. Saisissez l’identifiant de chaîne et l’empreinte de la politique des témoins vérifiés par une voie de confiance distincte.",
        "role": "Rôle du validateur", "evidence": "Dossier des preuves publiques",
        "chain_id": "Identifiant de chaîne vérifié", "witness_pin": "Empreinte vérifiée de la politique des témoins",
        "browse": "Parcourir…", "join": "Vérifier l’inscription", "retire": "Vérifier le retrait",
        "replace": "Vérifier le remplacement", "recover": "Restaurer l’état public…",
        "destination": "Choisissez un nouveau dossier pour l’observateur public",
        "copy": "Copier les détails publics", "details": "Détails de l’échec de vérification",
        "pending": "En attente", "action_needed": "Action requise", "syncing": "Synchronisation",
        "ready": "Prêt", "active": "Actif", "degraded": "Dégradé",
        "hold": "Les états {ready} et {active} exigent la validation de l’environnement inscrit, du dispositif local de signature, de son journal et de la transition du transport. Le vote reste suspendu.",
        "invalid": "La vérification des preuves publiques ou de leurs ancrages a échoué. Consultez les détails et demandez le relevé attesté actuel.",
        "verified": "Hauteur attestée {height} · Quorum de {quorum} sur {seats}",
        "assigned": "Le rôle figure dans la liste certifiée.", "absent": "Le rôle est absent de la liste certifiée.",
        "retired": "Le rôle a été retiré et ne figure plus dans la liste actuelle.",
        "add": "L’inscription a été certifiée à la hauteur {height}.",
        "retire_event": "Le retrait a été certifié à la hauteur {height}.",
        "replacement_in": "Le remplacement a inscrit ce rôle à la hauteur {height}.",
        "replacement_out": "Le remplacement a retiré ce rôle à la hauteur {height}.",
        "no_event": "L’historique vérifié ne contient aucune transition certifiée pour l’action et le rôle choisis.",
        "historical_vote": "La dernière cosignature vérifiée remonte à la hauteur {height}.",
        "restored": "L’état public a été restauré dans un nouveau dossier d’observation. Les éléments de garde et les journaux de vote demeurent séparés.",
        "copied": "Détails publics de vérification copiés.",
        "continuity": "Vérifier la continuité des signatures",
        "continuity_checkpoint": "Scénarios de perte d’une famille à la hauteur attestée {height}",
        "family_loss": "Si {algorithm} devient indisponible, {validators} politiques de validateurs satisfont à leur seuil et le quorum en exige {validator_quorum}. {governors} politiques de gouvernance satisfont à leur seuil et le quorum en exige {governor_quorum}.",
        "modeled_halt": "Ce scénario exige un arrêt sûr.",
        "modeled_thresholds": "Les seuils des deux quorums restent accessibles dans ce modèle.",
        "owner_proof": "Vérifiez l’accès à la sauvegarde dans le portefeuille local authentifié. La politique certifiée du compte et toute opération de récupération exigent leurs propres vérifications.",
        "operator_pause": "Confirmez séparément la suspension de la signature et la progression réelle de la chaîne auprès des opérateurs inscrits et du témoin indépendant.",
        "recovery_evidence": "La récupération qualifiée exige ses propres preuves sur le profil exact. Ici, la vérification établit les seuils du modèle.",
    },
}


def describe(text, report):
    checkpoint = text["verified"].format(height=report["checkpoint"]["height"],
                                         quorum=report["quorum"], seats=report["roster_size"])
    lines = [checkpoint, text[report["roster_status"]]]
    event = report["transition"]
    if event:
        label = "retire_event" if event["kind"] == "retire" else event["kind"]
        lines.append(text[label].format(height=event["height"]))
    elif report["action"] != "recover":
        lines.append(text["no_event"])
    if report["last_cosigned_height"] is not None:
        lines.append(text["historical_vote"].format(height=report["last_cosigned_height"]))
    if report["public_state_restored"]:
        lines.append(text["restored"])
    return "\n".join(lines)


def describe_continuity(text, report):
    lines = [text["continuity_checkpoint"].format(height=report["checkpoint"]["height"])]
    for algorithm, scenario in report["signature_continuity"]["scenarios"].items():
        summary = text["family_loss"].format(
            algorithm=algorithm, validators=scenario["eligible_validators"], validator_quorum=scenario["validator_quorum"],
            governors=scenario["eligible_governors"], governor_quorum=scenario["governor_quorum"],
        )
        outcome = text["modeled_halt"] if scenario["safe_halt_required"] else text["modeled_thresholds"]
        lines.append(f"{summary} {outcome}")
    lines.extend(text[key] for key in ("owner_proof", "operator_pause", "recovery_evidence"))
    return "\n\n".join(lines)


class ValidatorReview:
    def __init__(self, root, text):
        self.root, self.text = root, text
        self.report = self.error = None
        self.busy = False
        self.outcome = Queue()
        self.anchors = {}
        self.values = {name: tk.StringVar(root) for name in ("role", "evidence", "chain_id", "witness_pin")}
        self.status = tk.StringVar(root, text["pending"])
        self.detail = tk.StringVar(root)
        root.title(DISPLAY_TITLE)
        root.minsize(620, 460)
        root.geometry("790x575")
        root.protocol("WM_DELETE_WINDOW", lambda: None if self.busy else root.destroy())
        root.columnconfigure(0, weight=1)
        frame = ttk.Frame(root, padding=18)
        frame.grid(sticky="nsew")
        frame.columnconfigure(1, weight=1)

        def full_label(row, **options):
            label = ttk.Label(frame, justify="left", **options)
            label.grid(row=row, columnspan=3, sticky="ew", pady=4)
            frame.bind("<Configure>", lambda event: label.configure(wraplength=max(200, event.width - 36)), add=True)

        full_label(0, text=DISPLAY_TITLE, font=("TkDefaultFont", 17, "bold"))
        full_label(1, text=text["subtitle"], font=("TkDefaultFont", 13, "bold"))
        full_label(2, text=text["intro"])
        self.fields = []
        for row, (name, variable) in enumerate(self.values.items(), start=3):
            ttk.Label(frame, text=text[name]).grid(row=row, column=0, sticky="w", padx=(0, 12), pady=4)
            entry = ttk.Entry(frame, textvariable=variable)
            entry.grid(row=row, column=1, sticky="ew", pady=4)
            self.fields.append(entry)
            variable.trace_add("write", self.reset)
            if name == "evidence":
                button = ttk.Button(frame, text=text["browse"], command=self.browse)
                button.grid(row=row, column=2, padx=(8, 0))
                self.fields.append(button)
        bar = ttk.Frame(frame)
        bar.grid(row=7, columnspan=3, sticky="w", pady=(12, 6))
        self.actions = []
        for action in ("join", "retire", "replace", "recover"):
            callback = self.recover if action == "recover" else lambda selected=action: self.start(selected)
            button = ttk.Button(bar, text=text[action], command=callback)
            button.pack(side="left", padx=(0, 8))
            self.actions.append(button)
        ttk.Separator(frame).grid(row=8, columnspan=3, sticky="ew", pady=4)
        full_label(9, textvariable=self.status, font=("TkDefaultFont", 13, "bold"))
        full_label(10, textvariable=self.detail)
        full_label(11, text=text["hold"].format(ready=text["ready"], active=text["active"]))
        self.copy_button = ttk.Button(frame, text=text["copy"], command=self.copy_details)
        self.copy_button.grid(row=12, columnspan=3, sticky="w", pady=4)
        self.continuity_button = ttk.Button(frame, text=text["continuity"], command=self.show_continuity)
        self.continuity_button.grid(row=13, columnspan=3, sticky="w", pady=4)
        self.error_button = ttk.Button(frame, text=text["details"], command=self.show_error)
        self.error_button.grid(row=14, columnspan=3, sticky="w", pady=4)
        self.update()

    def browse(self):
        selected = filedialog.askdirectory(parent=self.root, title=self.text["evidence"], mustexist=True)
        if selected:
            self.values["evidence"].set(selected)

    def recover(self):
        selected = filedialog.asksaveasfilename(parent=self.root, title=self.text["destination"])
        if selected:
            self.start("recover", Path(selected))

    def update(self):
        complete = all(field.get().strip() for field in self.values.values())
        for widget in self.fields:
            widget.configure(state="disabled" if self.busy else "normal")
        for button in self.actions:
            button.configure(state="normal" if complete and not self.busy else "disabled")
        self.copy_button.configure(state="normal" if self.report else "disabled")
        self.continuity_button.configure(state="normal" if self.report else "disabled")
        self.error_button.configure(state="normal" if self.error else "disabled")

    def reset(self, *_):
        self.report = self.error = None
        self.status.set(self.text["pending"])
        self.detail.set("")
        self.update()

    def start(self, action, destination=None):
        values = {key: value.get().strip() for key, value in self.values.items()}
        if self.busy or not all(values.values()):
            return
        self.reset()
        self.busy = True
        self.status.set(self.text["syncing"])
        self.update()
        previous = self.anchors.get(values["chain_id"])

        def replay():
            try:
                result = verify(**values, action=action, previous=previous, destination=destination)
            except EVIDENCE_ERRORS as error:
                self.outcome.put((None, str(error)))
            else:
                self.outcome.put((result, None))

        Thread(target=replay).start()
        self.root.after(60, self.finish)

    def finish(self):
        try:
            self.report, self.error = self.outcome.get_nowait()
        except Empty:
            self.root.after(60, self.finish)
            return
        self.busy = False
        if self.report is None:
            self.status.set(self.text["degraded"])
            self.detail.set(self.text["invalid"])
        else:
            checkpoint = self.report["checkpoint"]
            self.anchors[checkpoint["chain_id"]] = checkpoint
            self.status.set(self.text[self.report["status"]])
            self.detail.set(describe(self.text, self.report))
        self.update()

    def copy_details(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(json.dumps(self.report, ensure_ascii=False, indent=2))
        messagebox.showinfo(DISPLAY_TITLE, self.text["copied"], parent=self.root)

    def show_error(self):
        messagebox.showerror(DISPLAY_TITLE, self.error, parent=self.root)

    def show_continuity(self):
        messagebox.showinfo(DISPLAY_TITLE, describe_continuity(self.text, self.report), parent=self.root)


def launch(lang=None):
    lang = lang or ("fr" if (getlocale()[0] or "").startswith("fr") else "en")
    try:
        root = tk.Tk()
    except tk.TclError as error:
        raise RuntimeError("the validator review requires a local graphical Python/Tk session") from error
    ValidatorReview(root, COPY[lang])
    root.mainloop()
