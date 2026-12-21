"""Source-only private guided overlay for an exact pinned signer-free renderer."""
import argparse, base64, hashlib, importlib.util, json, os, re, tempfile, time
from pathlib import Path

BASE="164cded503a54b4e99c0d0f3a7cc7ff35174d7d863ebc5365c4a1df41ffaa9d8"
GUIDE="34134e3a93ab3ef94f688ed12a117e810f6d0db5bf7f8147d6f2bb75351087f2"
def sha(b): return hashlib.sha256(b).hexdigest()
def sri(b): return "sha384-"+base64.b64encode(hashlib.sha384(b).digest()).decode()
def required(ok):
    if not ok: raise ValueError("guided private input differs from the reviewed source")
def replace(s,a,b):
    required(s.count(a)==1)
    return s.replace(a,b)

def render(gateway_source,closed,old_modules,guided_source,profile,out,*,ends_at,disposable=False,visitor_return=None):
    # Import only the exact reviewed base; this route never starts a listener.
    required(type(ends_at) is int and time.time()<ends_at<2**53)
    raw_gateway=gateway_source.read_bytes()
    required(sha(raw_gateway)==BASE and sha(guided_source.read_bytes())==GUIDE and not out.exists())
    spec=importlib.util.spec_from_loader("pinned_private_renderer",loader=None)
    gateway=importlib.util.module_from_spec(spec)
    exec(compile(raw_gateway,str(gateway_source),"exec"),gateway.__dict__)
    with tempfile.TemporaryDirectory(dir=out.parent,prefix=".guided-private-") as temp:
        panel=Path(temp)/"build"
        gateway.render(closed,old_modules,profile,panel,disposable=disposable)
        old=(panel/"verify.js").read_bytes()
        js=old.decode()
        line=next(l for l in js.splitlines() if l.startswith("  const PROFILE = "))
        conf=json.loads(line.removeprefix("  const PROFILE = "))
        required(len(conf["origins"])==1 and conf["readMode"]=="private-single-test")
        conf["guidedWallet"]=True
        conf["guidedEndsAt"]=ends_at
        if visitor_return is not None:
            required(type(visitor_return) is dict and set(visitor_return)=={"account","id"}
             and re.fullmatch(r"wallet-[0-9a-f]{40}",visitor_return["account"])
             and re.fullmatch(r"[0-9a-f]{64}",visitor_return["id"]))
            conf["visitorReturn"]=visitor_return
        js=replace(js,line,"  const PROFILE = "+gateway.canon(conf).decode())
        js=replace(js,"privateRecipient:PROFILE.privateRecipient,grant:grantBrowser,submit:payBrowser})",
            "privateRecipient:PROFILE.privateRecipient,guidedWallet:true,guidedEndsAt:PROFILE.guidedEndsAt,grant:grantBrowser,submit:payBrowser})")
        js=replace(js,"guidedEndsAt:PROFILE.guidedEndsAt,grant:grantBrowser,submit:payBrowser})",
            """guidedEndsAt:PROFILE.guidedEndsAt,visitorReturn:PROFILE.visitorReturn,grant:proof=>browserOperation('grant',JSON.stringify(proof)),submit:payBrowser,
              status:async id=>{
                if(!/^[0-9a-f]{64}$/.test(id))throw Error('Invalid operation');
                const r=await fetch('/operations/status/'+id,{credentials:'same-origin',cache:'no-store',redirect:'error'});
                if(!r.ok)throw Error('Operation unavailable');
                const o=await r.json();
                if(!validOperation(o)||o.id!==id)throw Error('Operation unavailable');
                return o
              }})""")
        js=replace(js,"Ready to check certified history. Payments are closed.","Private TEST only. Check current proofs in the wallet above.")
        js=replace(js,"Prêt à vérifier l’historique certifié. Paiements fermés.",
            "Essai TEST privé seulement. Vérifiez les preuves actuelles dans le portefeuille ci-dessus.")
        published=js.encode()
        (panel/"verify.js").write_bytes(published)
        (panel/"entrance.mjs").write_bytes(guided_source.read_bytes())
        labels={
          "index.html":(
            "READ-ONLY PREVIEW","PRIVATE TEST",
            "The live network is closed. You can already check the original historical receipt in your browser.",
            "Private wallet trial. TEST has no monetary value. The public TESTnet is not open."),
          "fr.html":(
            "APERÇU EN LECTURE SEULE","ESSAI TEST PRIVÉ",
            "Le réseau en direct est fermé. Vous pouvez déjà vérifier le reçu historique original dans votre navigateur.",
            "Essai privé du portefeuille. Les TEST sont sans valeur monétaire. Le réseau TEST public n’est pas ouvert."),
        }
        for name,(a,b,c,d) in labels.items():
            p=panel/name
            s=replace(replace(p.read_text(),a,b),c,d)
            s=replace(s,sri(old),sri(published))
            # Keep stock nodes in the document for verify.js, but present only the private
            # wallet navigation. This does not change the stock closed/public pages.
            for x in ('<section class="panel" aria-labelledby="proofs">',
                      '<section aria-labelledby="flow">','<section id="participate" aria-labelledby="operator">'):
                s=replace(s,x,x[:-1]+' hidden style="display:none">')
            p.write_text(s)
        path=panel/"build.json"
        recorded=gateway.parse(path.read_bytes())
        recorded["guidedEndsAt"]=ends_at
        for name in ("entrance.mjs","verify.js","index.html","fr.html"):
            recorded["files"][name]=sha((panel/name).read_bytes())
        record=gateway.canon(recorded)
        path.write_bytes(record)
        # Destination must be new; controller must auth and pin its new build SHA.
        required(not out.exists())
        os.rename(panel,out)
    return sha(record)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("gateway-source","closed","old-modules","guided-source","profile","out"):
        p.add_argument("--"+name,required=True,type=Path)
    p.add_argument("--ends-at",required=True,type=int)
    p.add_argument("--visitor-return",type=Path)
    args=p.parse_args()
    print(render(args.gateway_source,args.closed,args.old_modules,args.guided_source,
                 json.loads(args.profile.read_bytes()),args.out,ends_at=args.ends_at,visitor_return=json.loads(args.visitor_return.read_bytes()) if args.visitor_return else None))

