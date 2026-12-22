"""Real Chromium; two independent contexts on one reviewed disposable fixture."""
from pathlib import Path
from playwright.sync_api import expect, sync_playwright
import os
import re
import sys
import time

origin=sys.argv[1]
assert re.fullmatch(r"https://127\.0\.0\.1:[0-9]{1,5}",origin)
peer=os.environ.get("DISPOSABLE_VISITOR_APPLICATION_BOUNDARY")=="1"
text={
 "fr":("fr.html","Trouver les NŒUDS approuvés","Créer un code de portefeuille","Ouvrir ou récupérer",
       "Demander des TEST une fois","Montant en TEST","Examiner le paiement","Signer et envoyer une fois",
       "Identifiant du paiement","Vérifier les reçus localement","Paiement vérifié sur cet appareil au bloc "),
 "en":("index.html","Find approved NODEs","Create a wallet code","Open or recover",
       "Request TEST once","Amount in TEST","Review payment","Sign and send once",
       "Payment ID","Verify receipts locally","Verified on this device at block ")}
class Visitor:
    def __init__(self,browser,lang,recovery=None):
        self.ctx=browser.new_context(viewport={"width":390,"height":844},is_mobile=True,has_touch=True) if peer and lang=="fr" else browser.new_context()
        self.page=self.ctx.new_page()
        self.words=text[lang]
        if peer:
            self.page.goto(origin+"/")
            if lang=="fr":
                self.page.get_by_role("link",name="Français").click()
        else:
            self.page.goto(origin+"/"+self.words[0])
        if peer:
            expect(self.page.locator("header .eyebrow")).to_contain_text("ESSAI LOCAL" if lang=="fr" else "LOCAL TEST")
            expect(self.page.locator("#proofs")).to_be_hidden()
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
        assert self.page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        return row.inner_text().split(" · ")[0]
    def grant(self):
        self.pw.fill(self.recovery)
        self.button(4).click()
        return self.balance(25)
    def pay(self,recipient,lost=False):
        if peer:
            self.box.get_by_label("Portefeuille destinataire" if self.words[0]=="fr.html" else "Receiving wallet").fill(recipient)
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
    triple=os.environ.get("DISPOSABLE_VISITOR_TRIPLE_RACE")=="1"
    visitors=[a,b,Visitor(browser,"fr")] if triple else [a,b]
    if os.environ.get("DISPOSABLE_VISITOR_GRANT_RACE")=="1":
        answers={}
        for index,v in enumerate(visitors):
            def collect(response,index=index):
                if response.url==origin+"/operations/grant" and response.request.method=="POST":
                    answers.setdefault(index,response.status)
            v.page.on("response",collect)
        first=time.monotonic()
        for v in visitors:
            v.pw.fill(v.recovery)
            v.button(4).click()
        until=time.monotonic()+180
        while len(answers)!=len(visitors) and time.monotonic()<until:
            a.page.wait_for_timeout(100)
        assert sorted(answers.values())==[200]+[409]*(len(visitors)-1), answers
        accounts=[None]*len(visitors)
        waiting_languages=[]
        for index,v in enumerate(visitors):
            status=v.box.locator("[data-grant-status]")
            assert status.get_attribute("aria-live")=="polite"
            fr=v.words[0]=="fr.html"
            if answers[index]==200:
                accounts[index]=v.balance(25)
                expect(status).to_have_text("Financement vérifié." if fr else "Funding verified.")
            else:
                waiting_languages.append("FR" if fr else "EN")
                expect(status).to_contain_text("En attente du financement vérifié." if fr else "Waiting for verified funding.")
                expect(v.button(4)).to_be_disabled()
                v.box.get_by_role("button",name="Actualiser les blocs certifiés" if fr else "Refresh certified blocks",exact=True).click()
                expect(status).to_contain_text("Vous pouvez redemander des TEST." if fr else "Ready to request TEST again.",timeout=180000)
                expect(v.button(4)).to_be_enabled()
                accounts[index]=v.grant()
                expect(status).to_have_text("Financement vérifié." if fr else "Funding verified.")
        print(f"PASS {len(visitors)} wallets, accessible waiting/ready and explicit fresh retry; race_seconds={time.monotonic()-first:.2f} waiting_languages={','.join(waiting_languages)}",flush=True)
    else:
        accounts=[v.grant() for v in visitors]
    assert len(set(accounts))==len(visitors)
    assert a.page.evaluate("""async()=>{const unreachable=await fetch('/current.json');
      const raw=await fetch('/operations/pay',{method:'POST',body:'{}'});
      return unreachable.status===404 && raw.status===404}""")
    ids=[]
    secs=[]
    first_height=3+len(visitors)
    for index,v in enumerate(visitors):
        ids.append(v.pay(accounts[(index+1)%len(accounts)],lost=index==0))
        secs.append(v.verify(first_height+index))
    if peer:
        a.box.get_by_role("button",name="Suivre les blocs en direct").click()
        expect(a.box.locator("p[aria-live=polite]").filter(has_text="Historique vérifié jusqu’au bloc "+str(first_height+len(visitors)-1))).to_be_visible(timeout=180000)
        a.box.get_by_role("button",name="Suspendre le suivi").click()
        print("PASS read-only verified live block watch",flush=True)
    assert len(set(ids))==len(visitors)
    ret=Visitor(browser,"en",a.recovery)
    assert ret.balance(16 if peer else 9)==accounts[0]
    if os.environ.get("DISPOSABLE_VISITOR_WITNESS_RENEWAL")=="1":
        old_cid=Path("test-prior-public-cid").read_text()
        assert re.fullmatch(r"b[a-z2-7]{58}",old_cid)
        # Fresh profile: explicitly fetch superseded proof, without an old browser cache.
        digest=ret.page.evaluate("""async cid=>{
          const response=await fetch('/ipfs/'+cid+'?format=raw',{cache:'reload'});
          if(!response.ok) throw new Error('superseded proof unavailable');
          return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await response.arrayBuffer())));
        }""",old_cid)
        from base64 import b32encode
        assert old_cid=="b"+b32encode(b"\x01\x55\x12\x20"+bytes(digest)).decode().lower().rstrip("=")
        print("PASS clean browser retrieved and rehashed superseded public CID",flush=True)
    if peer:
        expect(ret.box.get_by_label(ret.words[8],exact=True)).to_have_value(ids[0])
        secs.append(ret.verify(first_height))
        print("PASS one bilingual root, peer payments and code-only receipt recovery",flush=True)
    else:
        secs.append(ret.verify(first_height,ids[0]))
    print("PASS browser independent contexts and clean EN recovery; verify_seconds="+",".join(f"{x:.2f}" for x in secs),flush=True)
    if os.environ.get("DISPOSABLE_VISITOR_CID_CACHE")=="1":
        damaged=browser.new_context()
        changed=[]
        def bad_fixture_bytes(route):
            changed.append(True)
            route.fulfill(status=200,content_type="application/octet-stream",body=b"changed disposable bytes")
        damaged.route("**/ipfs/*?format=raw",bad_fixture_bytes)
        page=damaged.new_page()
        page.goto(origin+"/index.html")
        box=page.locator("#walletCandidate")
        box.get_by_role("button",name="Find approved NODEs",exact=True).click()
        expect(box.get_by_role("status")).to_contain_text("Unable to verify",timeout=180000)
        expect(box.get_by_role("button",name="Create a wallet code",exact=True)).to_be_disabled()
        assert changed
        damaged.close()
        print("PASS changed CID response refused; wallet creation remained disabled",flush=True)
    browser.close()
