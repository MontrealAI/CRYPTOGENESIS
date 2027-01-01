"""Hosted Chrome checks for the integrated Foundation and portable Internet reader."""
from pathlib import Path
from runpy import run_path

harness = run_path(str(Path.cwd()/"tests/check_test_y_browser.py"))
require, wait = harness["require"], harness["wait"]
root = "http://127.0.0.1:8765/"


def check(width, lang, suffix):
    with harness["chrome"](width) as request:
        def read(expr):
            return request("POST", "/execute/sync", {"script":"return "+expr, "args":[]})

        def click(element):
            result = request("POST", "/element", {"using":"css selector", "value":"#"+element})
            request("POST", "/element/"+result["element-6066-11e4-a52e-4f735466cecf"]+"/click", {})

        def layout():
            require(read("document.documentElement.scrollWidth <= document.documentElement.clientWidth"),
                    "horizontal overflow")

        request("POST", "/url", {"url": root+"foundation/"+suffix})
        click("example")
        wait(lambda: read("document.querySelector('#answer').dataset.state === 'verified'"), "foundation")
        require(read("document.querySelector('#answer').textContent.includes('250')"), "H13")
        request("POST", "/url", {"url": root+"node-internet/"+suffix})
        wait(lambda: read("document.querySelectorAll('a[download]').length === 11"), "downloads")
        require(read("document.documentElement.lang") == lang, "language")
        layout()
        request("POST", "/url", {"url": root+"node-internet/Internet-Offline.html"})
        if lang != "en":
            click("lang")
        click("offline")
        wait(lambda: read("document.querySelector('#bar').value === 32"), "archive")
        click("sample")
        require(read("document.querySelector('#receipt').textContent.includes('visitor → builder · 250')"),
                "portable receipt")
        layout()
        print("Foundation and Internet NODE", width, lang, "H13 verified", flush=True)


check(1200, "en", "index.html")
check(375, "fr-CA", "fr.html")
