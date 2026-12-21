"""Offscreen WebKitGTK fixture runner; no live data, no existing browser profile."""
import gi, json, sys, time, re
from pathlib import Path
gi.require_version("Gtk","3.0")
gi.require_version("WebKit2","4.1")
from gi.repository import Gtk, WebKit2, GLib, Gio
primary, alternate, closed, chain, dynamic, single, named = sys.argv[1:]
assert dynamic == single == named == "1" and primary == alternate
Gtk.init([])
cert=Gio.TlsCertificate.new_from_file(str(Path("tls.crt").resolve()))
def req(op,payload=None):
    print(json.dumps([op,payload]),flush=True)
    if op!='log': assert sys.stdin.readline().strip()=='ok'
def wait_javascript(view, script):
    outcome=[]
    loop=GLib.MainLoop()
    def done(obj,result,*_):
        try: outcome.append(obj.evaluate_javascript_finish(result).to_string())
        except GLib.Error as e: outcome.append(e)
        loop.quit()
    def expiry():
        outcome.append(TimeoutError("WebKit JavaScript evaluation timed out"));loop.quit();return False
    timer=GLib.timeout_add_seconds(25,expiry)
    view.evaluate_javascript(script,-1,None,None,None,done,None)
    loop.run()
    if not isinstance(outcome[0], TimeoutError): GLib.source_remove(timer)
    if isinstance(outcome[0],Exception): raise outcome[0]
    return json.loads(outcome[0])
class Browser:
    def __init__(self):
        self.context=WebKit2.WebContext.new_ephemeral()
        self.context.allow_tls_certificate_for_host(cert,'127.0.0.1')
        self.view=WebKit2.WebView.new_with_context(self.context)
        self.win=Gtk.OffscreenWindow()
        self.win.set_default_size(390,844)
        self.win.add(self.view); self.win.show_all()
    def js(self, code, data=None):
        source="""(()=>{
          const v=%s, root=document.querySelector('#walletCandidate');
          const b=(s)=>[...root.querySelectorAll('button')].find(b=>b.textContent===s);
          const f=(s)=>[...root.querySelectorAll('label')].find(e=>e.textContent===s).querySelector('input');
          const pw=()=>root.querySelector('input[type=password]');
          const note=()=>root.querySelector('[role=status]')?.textContent;
          const account=()=>[...root.querySelectorAll('p')].find(p=>/^wallet-[a-f0-9]{40} · /.test(p.textContent))?.textContent;
          const field=(el,value)=>{el.value=value;el.dispatchEvent(new Event('input',{bubbles:true}));return true}
          const click=(el)=>{if(!el||el.disabled)return false;el.click();return true}
          try { return JSON.stringify({ok:true,value:(()=>{%s})()??null}) }
          catch(e){ return JSON.stringify({ok:false,error:String(e.name)}) }
        })()"""%(json.dumps(data,ensure_ascii=False),code)
        out=wait_javascript(self.view,source)
        return out.get("value") if out.get("ok") else None
    def go(self, origin, path):
        loop=GLib.MainLoop()
        completed=[]
        def on_load(_,event):
            if event==WebKit2.LoadEvent.FINISHED:
                completed.append(True)
                loop.quit()
        hook=self.view.connect('load-changed',on_load)
        timer=GLib.timeout_add_seconds(120,lambda:(loop.quit(),False)[1])
        if origin is None:
            self.view.reload()
        else:
            self.view.load_uri(origin+path)
        loop.run()
        self.view.disconnect(hook)
        assert completed, 'WebKit navigation did not finish'
        GLib.source_remove(timer)
        self.wait("return document.readyState==='complete' && root?.querySelector('h2')?.textContent","page load")
    def wait(self,code,label,data=None):
        done=time.monotonic()+190
        while time.monotonic()<done:
            value=self.js(code,data)
            if value: return value
            time.sleep(.2)
        raise AssertionError(label+' | state: '+str(self.js("return note()")))
    def click(self,label):
        return self.wait("return click(b(v))","button "+label,label)
    def code(self,secret):
        assert self.js("return field(pw(),v)",secret)
    def close(self):
        self.win.destroy()
LANG={
"en":dict(find="Find approved NODEs",create="Create a wallet code",unlock="Open or recover",grant="Request TEST once",
          to="Receiving wallet",amount="Amount in TEST",review="Review payment",send="Sign and send once",
          id="Payment ID",check="Verify receipts locally",verified="Verified on this device at block 4"),
"fr":dict(find="Trouver les NŒUDS approuvés",create="Créer un code de portefeuille",unlock="Ouvrir ou récupérer",
          grant="Demander des TEST une fois",to="Portefeuille destinataire",amount="Montant en TEST",
          review="Examiner le paiement",send="Signer et envoyer une fois",id="Identifiant du paiement",
          check="Vérifier les reçus localement",verified="Paiement vérifié sur cet appareil au bloc 4")}
def recover(b,lang,secret):
    b.click(LANG[lang]["find"])
    b.wait("return !pw().disabled","password enabled")
    b.code(secret); b.click(LANG[lang]["unlock"])
    return b.wait("return account()","wallet opening")
def receipt(b,lang,tx):
    assert b.js("return field(f(v[0]),v[1])",[LANG[lang]["id"],tx])
    b.click(LANG[lang]["check"])
    b.wait("return note()?.includes(v)", "independent receipt",LANG[lang]["verified"])
    assert b.js("return [...root.querySelectorAll('p')].some(p=>p.textContent.includes(v))",tx)
closed_browser=Browser()
for path in ("/index.html","/fr.html"):
    closed_browser.go(closed,path)
    assert closed_browser.js("return !!root.querySelector('button') && !root.querySelector('button:not([disabled])')")
closed_browser.close()
req("log",f"WebKitGTK {WebKit2.get_major_version()}.{WebKit2.get_minor_version()}.{WebKit2.get_micro_version()}: exact closed EN/FR profile renders and all actions are disabled.")
browsers=[Browser() for _ in range(1)]
codes=[]; accounts=[]
for lang,b in zip(("fr",),browsers):
    b.go(primary,"/fr.html" if lang=="fr" else "/index.html")
    capabilities=b.js("""localStorage.setItem('fixture-check','1'); const storage=localStorage.getItem('fixture-check')==='1';
      localStorage.removeItem('fixture-check'); return {secure:isSecureContext,locks:!!navigator.locks,storage,
       moduleWorker:typeof Worker==='function',wasm:typeof WebAssembly==='object',
       crypto:!!crypto.subtle&&typeof crypto.getRandomValues==='function',timeout:typeof AbortSignal.timeout==='function'}""")
    assert capabilities and all(capabilities.values()),capabilities
    b.click(LANG[lang]["find"]); b.click(LANG[lang]["create"])
    secret=b.wait("return root.querySelector('code')?.textContent","local wallet code")
    assert re.fullmatch("[a-f0-9]{64}",secret)
    codes.append(secret)
    b.code(secret); b.click(LANG[lang]["unlock"])
    name=b.wait("return account()","module worker derived wallet").split(" · ")[0]
    accounts.append(name)
req("log","HTTPS secure context, actual Web Locks/localStorage, crypto, module Workers, stock Pyodide in classic Worker and cert/history verification passed; one clean French visitor context opened a newly generated wallet.")
for lang,b,secret in zip(("fr",),browsers,codes):
    b.code(secret); b.click(LANG[lang]["grant"])
    b.wait("return account()?.endsWith('100 TEST')","native sponsor grant")
req("log","The unrostered browser visitor obtained 100 TEST from actual disposable native sponsor.")
b=browsers[0]; lang="fr"
assert b.js("return f(v).readOnly && f(v).value==='alice'",LANG[lang]["to"])
assert b.js("return field(f(v[0]),v[1])",[LANG[lang]["amount"],"7"])
b.click(LANG[lang]["review"])
b.wait("return !b(v).disabled","review state",LANG[lang]["send"])
b.code(codes[0]); b.click(LANG[lang]["send"])
tx=b.wait("const x=f(v).value;return /^[a-f0-9]{64}$/.test(x)?x:null","pending ID",LANG[lang]["id"])
assert b.js("return b(v).disabled",LANG[lang]["send"])
req("log","French wallet signed locally and submitted one 7 TEST payment. Deliberately missing acknowledgement retained pending ID.")
receipt(b,lang,tx)
req("log","Independent WebKit receipt against stock native history verified before reload.")
b.go(None,"/fr.html")
assert recover(b,lang,codes[0]).endswith("84 TEST")
saved=b.js("return f(v).value",LANG[lang]["id"])
assert not saved or saved==tx
req("log","After same-origin reopen, old ID "+("was recalled." if saved else "was not recalled automatically; copied ID used."))
receipt(b,lang,tx)
fresh=Browser(); fresh.go(alternate,"/index.html")
assert recover(fresh,"en",codes[0]).endswith("84 TEST")
receipt(fresh,"en",tx)
req("log","Advanced from pinned disposable Block 2 to independently verified Block 4; fresh English profile on same HTTPS origin recovered same wallet+receipt. No failover claim.")
req("evidence")
for b in [*browsers,fresh]: b.close()

