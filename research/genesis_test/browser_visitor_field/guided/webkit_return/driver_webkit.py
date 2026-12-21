"""Offscreen WebKitGTK fixture runner; no live data, no existing browser profile."""
import gi, json, sys, time, re
from pathlib import Path
gi.require_version("Gtk","3.0")
gi.require_version("WebKit2","4.1")
from gi.repository import Gtk, WebKit2, GLib, Gio
primary=sys.argv[1]
access=sys.stdin.readline().strip()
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
        self.view.get_user_content_manager().add_script(WebKit2.UserScript.new('''
        (()=>{const original=window.fetch.bind(window);window.fixturePosts=[];
          window.fetch=async (...args)=>{
            const input=args[0], options=args[1]||{};
            const url=new URL(typeof input==='string'?input:input.url,location.href);
            if(window.fixtureNoStatus && url.pathname.startsWith('/operations/status/')) throw Error('fixture transport offline');
            const response=await original(...args);
            if(options.method==='POST' && /^\/operations\/(grant|pay)$/.test(url.pathname)){
              fixturePosts.push(url.pathname);
              if(response.ok)throw Error('fixture drops actual response');
            }
            return response;
          };})();
        ''',WebKit2.UserContentInjectedFrames.TOP_FRAME,WebKit2.UserScriptInjectionTime.START,[],[]))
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
legacy=bool(__import__('os').environ.get('FIXTURE_LEGACY_MODE'))
def first(b,lang,origin):
    b.go(origin,('/start/fr' if lang=='fr' else '/start')+'#'+access)
    b.wait("return root?.querySelector('h2')?.textContent","private wallet")
new=Browser(); first(new,'fr',primary)
new.click('Créer un portefeuille')
new.wait("return note()?.includes('Portefeuille ouvert')","native Worker and local wallet open")
assert new.js("return isSecureContext && !!navigator.locks && !!crypto.subtle")
new.wait("""const s=root.querySelector('summary');return s && click(s)""","open recovery backup")
code=new.wait("return root.querySelector('code')?.textContent","generated local fixture code")
assert re.fullmatch("[a-f0-9]{64}",code)
new.click('Demander des TEST une fois')
new.wait("return fixturePosts.length===1 && fixturePosts[0]==='/operations/grant'","one original HTTPS grant POST")
saved=new.js("return Object.entries(localStorage).find(([k])=>k.startsWith('test-grant-v1:'))")
assert saved and (saved[1]=='hold' if legacy else re.fullmatch("[a-f0-9]{64}",saved[1]))
if legacy:
    Path('legacy-ack-lost').touch()
    waiter=Path('upgrade-ready')
else:
    waiter=Path('rotate-origin')
stop=time.monotonic()+180
while not waiter.is_file() and time.monotonic()<stop:time.sleep(.15)
assert waiter.is_file(),'replacement private fixture did not appear'
gid=waiter.read_text() if legacy else saved[1]
other=primary if legacy else waiter.read_text()
if legacy:
    b=new
    b.go(other,'/fr.html')
    assert b.js('return localStorage.getItem(v)',saved[0])=='hold'
else:
    new.close()
    b=Browser(); first(b,'fr',other)
    assert other!=primary and b.js("return Object.keys(localStorage).every(k=>!k.startsWith('test-grant-v1:'))")
def recover(b,secret,fr=True):
    b.click('Récupérer un portefeuille' if fr else 'Recover a wallet')
    b.code(secret)
    b.click('Ouvrir le portefeuille récupéré' if fr else 'Open recovered wallet')
b.js('window.fixtureNoStatus=true; return true')
recover(b,'1'*64)
b.wait("return note()?.includes('n’a pas pu être ouvert')","wrong code refused")
b.code(code)
b.click('Ouvrir le portefeuille récupéré')
b.wait("return root.textContent.includes(v) && root.textContent.includes('en attente ou partielle')","pinned grant ID preserved",gid)
assert b.js("return b('Demander des TEST une fois').hidden && b('Examiner le paiement').closest('section').hidden && fixturePosts.length===0")
Path('allow-native-grant').touch()
# No browser status transport yet: allow fixture to finish its native H3, then
# test against externally observed disposable readback through the local mailbox.
stop=time.monotonic()+120
status=Path('mail/status')/(gid+'.json')
while not status.is_file() and time.monotonic()<stop:time.sleep(.15)
assert status.is_file() and json.loads(status.read_bytes())['status']=='Finalized'
b.click('Vérifier la demande de TEST')
b.wait("return !b('Vérifier la demande de TEST').disabled","missing status recheck")
assert b.js("return b('Examiner le paiement').closest('section').hidden && fixturePosts.length===0")
b.js('window.fixtureNoStatus=false; return true')
b.click('Vérifier la demande de TEST')
b.wait("return root.textContent.includes('Solde TEST vérifié sur cet appareil. '+v) && account()?.endsWith('100 TEST')","exact native H3 and grant status",gid)
name=b.js("return account().split(' · ')[0]")
assert b.js("""return field(f('Montant en TEST'),'7') && f('Portefeuille destinataire').value==='alice'""")
b.click('Examiner le paiement')
b.click('Signer et envoyer une fois')
tx=b.wait("""const x=f('Identifiant du paiement').value;return /^[a-f0-9]{64}$/.test(x)?x:null""","native payment ID")
stop=time.monotonic()+120
status=Path('mail/status')/(tx+'.json')
while not status.is_file() and time.monotonic()<stop:time.sleep(.15)
assert status.is_file()
b.click('Vérifier les reçus localement')
b.wait("return note()?.includes('Paiement vérifié sur cet appareil au bloc 4')","verified H4 on native WebKit Worker")
assert b.js("return fixturePosts.length===1 && fixturePosts[0]==='/operations/pay'")
if legacy: assert b.js("(void 0); return localStorage.getItem(v)",saved[0])=='hold'
fresh=Browser(); first(fresh,'en',other)
recover(fresh,code,False)
fresh.wait("return account()===v+' · 84 TEST'","fresh English wallet recovery",name)
assert fresh.js("return field(f('Payment ID'),v)",tx)
fresh.click('Verify receipts locally')
fresh.wait("return note()?.includes('Verified on this device at block 4')","independent EN H4 receipt")
assert fresh.js("return !JSON.stringify(Object.entries(localStorage)).includes(v) && !JSON.stringify(Object.entries(sessionStorage)).includes(v)",code)
for view in (fresh,b): view.close()
print('PASS WebKitGTK '+str(WebKit2.get_minor_version())+'.'+str(WebKit2.get_micro_version())+
      (': original legacy hold retained at same HTTPS origin' if legacy else ': clean rotated HTTPS origin recovered exact pending grant')+
      '; missing exact status refused; one grant, one payment, independently verified native H4 receipts EN/FR.',flush=True)
