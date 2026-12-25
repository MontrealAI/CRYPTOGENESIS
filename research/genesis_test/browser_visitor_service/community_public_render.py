"""Render the public wallet from pinned reader assets and verified H5 evidence."""
from pathlib import Path
import base64,hashlib,json,re,ipaddress
from community_h5_policy import pin,check,CHAIN,TIP

READER="d1f808e890bd7c2e42e8a00e4c54e05f76cff4e9f64b2e6809e39a332a8ed4eb"
RUNTIME="28127a09e839495dc194dc3f56b635df5aae52c7eeab5077d8125891ec00aa72"
PAGES={
    "index.html":("2d8a96aa1e70374c7c2090950a164c0dbe3b36a2c8e4f6337fc98060eb43ad27",
        "PRIVATE TEST","PUBLIC TEST",
        "Private wallet trial. TEST has no monetary value. The public TESTnet is not open.",
        "Founder-operated test window. TEST has no monetary value. Create a wallet, request 25 TEST and verify a payment on this device."),
    "fr.html":("4b0fcb8b3cbb0b919ce89adedc6f6efa71726cd72f044454939f0e8bb3ab0886",
        "ESSAI TEST PRIVÉ","ESSAI PUBLIC",
        "Essai privé du portefeuille. Les TEST sont sans valeur monétaire. Le réseau TEST public n’est pas ouvert.",
        "Essai exploité par le fondateur. Les TEST sont sans valeur monétaire. Créez un portefeuille, demandez 25 TEST et vérifiez un paiement sur cet appareil.")}
MODULES=("entrance.mjs","journey.mjs","wallet.mjs","local.mjs")

# Visual identity only. No external assets; applied after stock page and JS pins pass.
SOVEREIGN_STYLE="""
/* SOVEREIGN public identity — visual-only overrides. */
:root{
  color-scheme:dark;
  --sovereign-gold:#f5d99a;
  --sovereign-ivory:#faf7f1;
  --sovereign-muted:#d7cde4;
  --sovereign-base:#120b20;
  --sovereign-line:#655073;
}
html{background:#110d1a}
body{
  margin:0;color:var(--sovereign-ivory);
  background:radial-gradient(at 50% 0,#382050 0,#120b20 34%,#110d1a 100%);
  font:16px/1.55 system-ui,sans-serif;
  min-height:100vh;
}
header{
  background:#160e23;color:var(--sovereign-ivory);
  border-color:var(--sovereign-line);
}
main{box-sizing:border-box;width:min(calc(100% - 2rem),76rem);max-width:76rem;margin-inline:auto}
h1,h2,h3{
  color:var(--sovereign-gold);font-family:Georgia,"Times New Roman",serif;
  font-weight:400;overflow-wrap:anywhere;
}
h1{font-size:clamp(2rem,5vw,3.5rem);line-height:1.08;letter-spacing:-.035em}
h2{font-size:clamp(1.65rem,3vw,2.4rem);line-height:1.16;letter-spacing:-.025em}
h3{font-size:clamp(1.2rem,2.5vw,1.6rem);line-height:1.25}
a{color:var(--sovereign-gold);text-underline-offset:.2em}
.panel,article.card,#walletCandidate>.panel{
  color:var(--sovereign-ivory);
  background:linear-gradient(145deg,#2b1b3d,#1b1329);
  border:1px solid var(--sovereign-line);
  border-radius:.7rem;box-shadow:none;
}
#walletCandidate>.panel{padding:clamp(1rem,3vw,1.7rem)}
#walletCandidate .panel>section{
  min-width:0;padding:clamp(.9rem,2vw,1.3rem) 0;
  border-top:1px solid var(--sovereign-line);
}
#walletCandidate .panel>section h3{color:var(--sovereign-gold)}
#walletCandidate label{display:block;margin:.8rem 0;color:var(--sovereign-muted)}
#walletCandidate input,#walletCandidate textarea{
  box-sizing:border-box;display:block;width:100%;min-width:0;
  min-height:2.75rem;padding:.7rem .85rem;
  border:1px solid #a08dad;border-radius:.4rem;background:var(--sovereign-base);
  color:var(--sovereign-ivory);font:inherit;
}
#walletCandidate code:not(:empty),pre{
  overflow-wrap:anywhere;word-break:break-word;white-space:pre-wrap;
  color:var(--sovereign-ivory);background:var(--sovereign-base);
}
button,#walletCandidate button{
  min-height:2.75rem;max-width:100%;padding:.7rem 1rem;
  color:var(--sovereign-ivory);background:transparent;
  border:1px solid #a08dad;border-radius:.4rem;
  font:650 .95rem/1.45 system-ui,sans-serif;
  white-space:normal;overflow-wrap:anywhere;
}
#walletCandidate .panel>section:first-of-type button:not(:disabled){
  color:var(--sovereign-base);background:var(--sovereign-gold);border-color:var(--sovereign-gold);
}
button:not(:disabled):hover,#walletCandidate button:not(:disabled):hover{
  border-color:var(--sovereign-gold);box-shadow:0 0 0 1px var(--sovereign-gold);
}
button:disabled,#walletCandidate button:disabled{
  opacity:.7;cursor:default;color:var(--sovereign-muted);background:var(--sovereign-base);
  border-color:var(--sovereign-line);
}
a:focus-visible,button:focus-visible,input:focus-visible,textarea:focus-visible{
  outline:3px solid var(--sovereign-gold);outline-offset:3px
}
#walletCandidate [role=status]{
  border:1px solid var(--sovereign-line);border-left:3px solid var(--sovereign-gold);
  border-radius:.4rem;padding:.9rem;background:var(--sovereign-base);
  color:var(--sovereign-ivory);
}
[hidden]{display:none!important}
@media(max-width:38rem){
  main{width:calc(100% - 1.25rem)}
  #walletCandidate button{box-sizing:border-box;width:100%;margin:.3rem 0}
}
"""

def sha(b):return hashlib.sha256(b).hexdigest()
def sri(b):return "sha384-"+base64.b64encode(hashlib.sha384(b).digest()).decode()
def replace(s,a,b):
    check(s.count(a)==1)
    return s.replace(a,b)


def render(root,modules,module_pin,ip,room,floor):
    address=ipaddress.IPv4Address(ip)
    check(address.is_global and not address.is_multicast and str(address)==ip)
    check(re.fullmatch("[a-f0-9]{64}",room) and pin(floor["chain"])==CHAIN and
          floor["height"]==5 and pin(floor["tip"])==TIP and
          re.fullmatch("[a-f0-9]{64}",floor["head"]) and
          re.fullmatch("b[a-z2-7]{58}",floor["cid"]))
    origin="https://"+ip
    def read(path):
        check(path.resolve(strict=True)==path and path.is_file())
        return path.read_bytes()
    assets={str(p.relative_to(root)):read(p) for p in (root/"runtime").rglob("*") if p.is_file()}
    check(pin({n:sha(b) for n,b in assets.items()})==RUNTIME)
    front={n:read(modules/n) for n in MODULES}
    check(pin({n:sha(b) for n,b in front.items()})==module_pin=="3e852f25e1b4dc37b53bcae18f2a0e7b4b6c363327e1e6a5634d62f1290049ce")
    assets.update(front)
    old=read(root/"verify.js")
    check(sha(old)==READER)
    src=old.decode()
    prefix="  const PROFILE = "
    line,=[l for l in src.splitlines() if l.startswith(prefix)]
    original=json.loads(line[len(prefix):])
    anchor=original["pins"]
    check(anchor["height"]==1 and anchor["chain"]==floor["chain"] and
          set(floor)==set(anchor) and anchor["pin"]==floor["pin"])
    cfg=dict(mode="certified-history",pins=anchor,floor=floor,origins=[origin],
             room=room,readMode="public-single-test",funding=dict(ttlBlocks=12))
    src=replace(src,line,prefix+json.dumps(cfg,sort_keys=True,separators=(",",":")))
    src=replace(src,"wallet:'visitor-disposable-1'","wallet:'community-00001-public-h5-v1'")
    start=src.index("privateRecipient:PROFILE.privateRecipient")
    end=src.index("}).catch(()=>{})",start)
    src=src[:start]+"grant:grantBrowser,submit:payBrowser})\n"+src[end:]
    src=replace(src,"Private TEST only. Check current proofs in the wallet above.",
                "Check certified blocks and receipts in your TEST wallet.")
    src=replace(src,"Essai TEST privé seulement. Vérifiez les preuves actuelles dans le portefeuille ci-dessus.",
                "Vérifiez les blocs certifiés et les reçus dans votre portefeuille TEST.")
    src=src.replace("credentials:'same-origin'","credentials:'omit'")
    assets["verify.js"]=src.encode()
    for name,(expected,a,b,c,d) in PAGES.items():
        data=read(root/name)
        check(sha(data)==expected)
        page=replace(replace(data.decode(),a,b),c,d)
        page=replace(page,"</style>",SOVEREIGN_STYLE+"</style>")
        assets[name]=replace(page,sri(old),sri(assets["verify.js"])).encode()
    profile=dict(mode="community-00001-public-h5-v1",origin=origin,chain=floor["chain"],
                 room=room,assets_sha256=pin({n:sha(b) for n,b in assets.items()}))
    return profile,assets
