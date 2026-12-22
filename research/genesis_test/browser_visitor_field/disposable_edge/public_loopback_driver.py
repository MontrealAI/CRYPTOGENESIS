"""Real Chromium; two independent contexts on one reviewed disposable fixture."""
from pathlib import Path
from playwright.sync_api import expect, sync_playwright
import os
import re
import sys
import time

origin=sys.argv[1]
assert re.fullmatch(r"https://127\.0\.0\.1:[0-9]{1,5}",origin)
text={
 "fr":("fr.html","Trouver les NŒUDS approuvés","Créer un code de portefeuille","Ouvrir ou récupérer",
       "Demander des TEST une fois","Montant en TEST","Examiner le paiement","Signer et envoyer une fois",
       "Identifiant du paiement","Vérifier les reçus localement","Paiement vérifié sur cet appareil au bloc "),
 "en":("index.html","Find approved NODEs","Create a wallet code","Open or recover",
       "Request TEST once","Amount in TEST","Review payment","Sign and send once",
       "Payment ID","Verify receipts locally","Verified on this device at block ")}
class Visitor:
    def __init__(self,browser,lang,recovery=None):
        self.ctx=browser.new_context()
        self.page=self.ctx.new_page()
        self.words=text[lang]
        self.page.goto(origin+"/"+self.words[0])
        self.box=self.page.locator("#walletCandidate")
        self.pw=self.box.locator("input[type=password]")
        self.button(1).click()
        expect(self.button(3)).to_be_enabled(timeout=180000)
        if recovery is None:
            self.button(2).click()
            recovery=self.box.locator("code").inner_text()
        assert re.fullmatch(r"[a-f0-9]{64}",recovery)
        self.recovery=recovery
        self.pw.fill(recovery)
        self.button(3).click()
    def button(self,i):
        return self.box.get_by_role("button",name=self.words[i],exact=True)
    def balance(self,b):
        row=self.box.locator('p').filter(has_text=re.compile(r"^wallet-[a-f0-9]{40} · "+str(b)+r" TEST$"))
        expect(row).to_be_visible(timeout=180000)
        return row.inner_text().split(" · ")[0]
    def grant(self):
        self.pw.fill(self.recovery)
        self.button(4).click()
        return self.balance(25)
    def pay(self,lost=False):
        self.box.get_by_label(self.words[5]).fill("7")
        self.button(6).click()
        expect(self.button(7)).to_be_enabled(timeout=180000)
        self.pw.fill(self.recovery)
        if lost:
            with self.page.expect_event("requestfailed",lambda r:r.url==origin+"/operations/pay",timeout=180000):
                self.button(7).click()
        else: self.button(7).click()
        field=self.box.get_by_label(self.words[8],exact=True)
        expect(field).to_have_value(re.compile(r"[a-f0-9]{64}"),timeout=180000)
        return field.input_value()
    def verify(self,height,txid=None):
        if txid is not None: self.box.get_by_label(self.words[8],exact=True).fill(txid)
        t=time.monotonic()
        self.button(9).click()
        expect(self.box.get_by_role("status")).to_contain_text(self.words[10]+str(height),timeout=180000)
        return time.monotonic()-t

with sync_playwright() as p:
    spki=Path("tls.spki").read_text().strip()
    browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE","/usr/bin/google-chrome"),headless=True,
                             args=["--ignore-certificate-errors-spki-list="+spki])
    a=Visitor(browser,"fr")
    b=Visitor(browser,"en")
    # Two open independent wallets share a certified sponsor nonce; dispatch sequentially
    # so the second wallet sees the newly certified nonce instead of a stale attempt.
    aa=a.grant()
    bb=b.grant()
    assert aa!=bb
    # No private artefact paths exist and malformed status/requests are not accepted.
    assert a.page.evaluate("""async()=>{const unreachable=await fetch('/current.json');
      const raw=await fetch('/operations/pay',{method:'POST',body:'{}'});
      return unreachable.status===404 && raw.status===404}""")
    ida=a.pay(lost=True)
    va=a.verify(5)
    idb=b.pay()
    vb=b.verify(6)
    assert ida!=idb
    ret=Visitor(browser,"en",a.recovery)
    assert ret.balance(9)==aa
    vr=ret.verify(5,ida)
    print(f"PASS browser two contexts and clean EN recovery; verify_seconds={va:.2f},{vb:.2f},{vr:.2f}",flush=True)
    browser.close()
