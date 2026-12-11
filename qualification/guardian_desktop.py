"""Drive the installed graphical TEST controls on a test display."""

from pathlib import Path
from unittest.mock import patch
import tkinter as tk
from tkinter import ttk

from cryptogenesis.guardian_test_gui import GuardianPanel, TEXT, add_menu


class DesktopCampaign:
    def __init__(self, language):
        from .guardian_genesis import wait_for

        self.wait_for = wait_for
        self.language = language
        self.root = tk.Tk()
        self.root.withdraw()
        self.join = GuardianPanel(self.root, TEXT[language], "join")
        self.live = None
        self.recovery = None
        self.observations = []
        self.recoveries = []

    def close(self):
        for panel in (self.recovery, self.live, self.join):
            if panel is not None:
                panel.close()
        self.root.destroy()

    @staticmethod
    def invoke(panel, name):
        label = panel.text[name]
        button = next(child for child in panel.frame.winfo_children()
                      if isinstance(child, ttk.Button) and child.cget("text") == label)
        button.invoke()

    def finished(self, panel, message):
        prefix = panel.text[message].split("{", 1)[0]

        def done():
            self.root.update()
            text = panel.status.get()
            return text if not panel.busy and text.startswith(prefix) else None
        return self.wait_for(done, f"{self.language} GUI {message}", seconds=65)

    def create(self, evidence, pin, role, parent):
        for key, value in {"evidence": evidence, "checkpoint": pin, "role": role, "storage": parent}.items():
            self.join.fields[key].set(str(value))
        self.invoke(self.join, "diagnostics")
        self.finished(self.join, "readiness")
        self.invoke(self.join, "create")
        self.finished(self.join, "created")
        return parent / role / "enrollment-public.json"

    def approve(self, _evidence, _pin, local, admission, proof):
        with (patch("tkinter.filedialog.askdirectory", return_value=str(local)),
              patch("tkinter.filedialog.askopenfilename", return_value=str(admission)),
              patch("tkinter.filedialog.asksaveasfilename", return_value=str(proof)),
              patch("tkinter.messagebox.askyesno", return_value=True)):
            self.invoke(self.join, "approve")
        self.finished(self.join, "approved")

    def connect(self, profile):
        self.live = GuardianPanel(self.root, TEXT[self.language], "live")
        self.live.fields["profile"].set(str(profile))
        self.invoke(self.live, "watch")
        self.observe("awaiting_admission")

    def observe(self, state):
        def observed():
            self.root.update()
            panel = self.live
            if not panel.busy and panel.latest is not None and panel.latest["status"] == state:
                if panel.status.get().startswith(panel.text[state]):
                    return panel.latest
            return None
        value = self.wait_for(observed, f"{self.language} live GUI {state}", seconds=85)
        self.observations.append({"status": state, "height": value["height"], "localized_label_matched": True})
        return value

    def verify_copy(self):
        import json
        self.invoke(self.live, "details")
        assert json.loads(self.root.clipboard_get()) == self.live.latest

    def recover(self, profile, profile_pin, witness_pin, current, previous, output, expected):
        if self.recovery is None:
            add_menu(self.root, self.language)
            menu = self.root.nametowidget(self.root.cget("menu"))
            operations = self.root.nametowidget(menu.entrycget(0, "menu"))

            def open_recovery(root, text, mode):
                self.recovery = GuardianPanel(root, text, mode)

            with patch("cryptogenesis.guardian_test_gui.GuardianPanel", side_effect=open_recovery):
                for index in range(operations.index("end") + 1):
                    if operations.entrycget(index, "label") == TEXT[self.language]["recovery"]:
                        operations.invoke(index)
                        break
        panel = self.recovery
        for key, value in {
            "recovery_profile": profile, "recovery_profile_pin": profile_pin, "recovery_witness_pin": witness_pin,
            "recovery_current": current, "recovery_previous": previous, "recovery_output": output,
        }.items():
            panel.fields[key].set(str(value))
        self.invoke(panel, "recovery_start")
        self.finished(panel, expected)
        if expected == "recovery_done":
            import json
            self.invoke(panel, "details")
            assert json.loads(self.root.clipboard_get()) == panel.latest
            assert panel.latest["native_signer"] is False
        else:
            assert panel.latest is None
        self.recoveries.append({"status": expected, "localized_label_matched": True,
                                "height": panel.latest["checkpoint"]["height"] if panel.latest else None})
