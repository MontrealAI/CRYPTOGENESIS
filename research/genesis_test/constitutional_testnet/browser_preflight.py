"""Offline TEST of four Chromium contexts. Use browser_gate.py to check the process exit."""
from argparse import ArgumentParser
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright


# One disposable origin. A reopened tab must see its own relay journal.
JOURNAL = """owner => new Promise((resolve, reject) => {
    const request = indexedDB.open("synthetic-test", 1);
    request.onupgradeneeded = () => request.result.createObjectStore("payments");
    request.onerror = () => reject(request.error);
    request.onsuccess = () => {
        const db = request.result;
        const tx = db.transaction("payments", "readwrite");
        const store = tx.objectStore("payments");
        const previous = store.get("slot");
        store.put(owner, "slot");
        tx.oncomplete = () => { db.close(); resolve(previous.result ?? null); };
        tx.onabort = () => { db.close(); reject(tx.error); };
    };
})"""


def event(name, **fields):
    print(json.dumps(dict(event=name, **fields)), flush=True)


def exercise(chromium):
    violations = []
    with TemporaryDirectory() as folder, sync_playwright() as playwright:
        page_file = Path(folder) / "local.html"
        page_file.write_text('<!doctype html><title>TEST</title><input type="file"><button>OK</button>',
                             encoding="utf-8")
        browser = playwright.chromium.launch(executable_path=chromium)
        event("started", browser=browser.version)
        languages = {"english": "en-CA", "french": "fr-CA", "observer": "en-CA", "relay": "en-CA"}
        contexts = {}
        for role, locale in languages.items():
            context = browser.new_context(locale=locale, offline=True)
            context.on("request", lambda request: None if request.url.startswith("file:") else
                       violations.append("non-file request"))
            contexts[role] = context

        def tab(role, *, reopen=False):
            page = contexts[role].new_page()
            page.on("crash", lambda *_: violations.append(role + " crashed"))
            page.goto(page_file.as_uri())
            expected = role if reopen else None
            prior = page.evaluate("localStorage.getItem('owner')")
            journal = page.evaluate(JOURNAL, role)
            if page.evaluate("navigator.language") != languages[role]:
                violations.append(role + " locale")
            if prior != expected or journal != expected:
                violations.append(role + " storage")
            event("tab", role=role, local=prior, indexed=journal, expected=expected)
            page.evaluate("role => localStorage.setItem('owner', role)", role)
            payload = b'{"fixture":true}'
            page.locator("input").set_input_files({"name": "test.json", "mimeType": "application/json",
                                                    "buffer": payload})
            page.locator("button").click()
            if page.locator("input").evaluate("el => el.files[0].size") != len(payload):
                violations.append(role + " file selection")
            return page

        tab("english").close()
        first = tab("french")
        relay = tab("relay")
        first.close()
        event("closing-english")
        contexts["english"].close()
        event("closed-english")
        payer = tab("french", reopen=True)
        rival = tab("relay", reopen=True)
        relay.close()
        rival.close()
        resumed = tab("relay", reopen=True)
        observer = tab("observer")
        for role, page in (("french", payer), ("relay", resumed), ("observer", observer)):
            if page.evaluate("localStorage.getItem('owner')") != role or page.evaluate(JOURNAL, role) != role:
                violations.append(role + " final storage")
        event("closing-browser", violations=violations)
        browser.close()
        if browser.is_connected() or violations:
            raise RuntimeError("synthetic context or shutdown failure")
        event("completed", contexts=len(contexts))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--chromium")
    exercise(parser.parse_args().chromium)
