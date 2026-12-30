"""Qualified documentary reconstruction. No operative or financial authority."""
from hashlib import sha256
from html import escape
import json

SOURCE = "docs/encyclopedia/reconstruction-20261230/"
READER = "Omega-Encyclopedia-v8.8.8-EN-FR-Final.html"
MANIFEST = "reconstruction-manifest.json"
SUMS = "Omega-SHA256-Final.txt"
TAG = "encyclopedia-omega-v8.8.8-reconstruction-20261230"
RELEASE = "https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/" + TAG
DOWNLOAD = "https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/" + TAG + "/"
COVERS = ("reconstruction-cover-en.jpg", "reconstruction-cover-fr.jpg")
STATIC = ("index.html", "fr.html", READER, MANIFEST, SUMS, "reconstruction.css", *COVERS)
PINS = {'Omega-Changes-Final.csv': (6428, '987de4e7e9302216f1cbecf86a74cea98323cb6e3e95adbde1ff5a684e37e990'), 'Omega-Concordance-EN-FR-Final.pdf': (39422, '0bdbc4248b57c170b5eb8b44a107c937c659c2b6ed1b18270b39146cf27be833'), 'Omega-Editorial-Sources-Final.zip': (120498450, '5a55b4469b704a5aa3407003ffe525e9675cfaf874d973fcb0042bbe97469756'), 'Omega-Encyclopedia-v8.8.8-EN-FR-Final.html': (14928132, 'c8d099d0fb46bb1bce76d778507b475f86a537c425d0bcb41d73d5fe2ab7b34a'), 'Omega-Encyclopedia-v8.8.8-EN-Final.pdf': (30801351, 'b1e249e43349b390d8c75cd0e879bd882983ac62ec65c17bd1a2fbc6e37d568b'), 'Omega-Encyclopedia-v8.8.8-FR-Final.pdf': (30982047, '8738de4b9a4dc9c424b0fa03dc600a7cded0b00e5f5d11cdd7602dedb6de089e'), 'Omega-Encyclopedia-v8.8.8-Final-Collection.zip': (225479890, '6b9a4f3c368dc9e2f9f0c7438ed752e2577dbe86bfd48b00b1ac166431f4deb3'), 'Omega-Lineage-Final.csv': (57402, '7a1efaa8a182ff296382db492009bcf2fb5b261ba026db365d2a42d42f9daa18'), 'Omega-Reconstruction-Kit-Final.zip': (41853207, 'afce2c445c0f3e8f4718405e28172def413ff58ff83920bb31ac76b68502214b'), 'Omega-SHA256-Final.txt': (901, '4fff02fceefad0bb3ff2a60f870e338261fa558d986373cec2b4a4abb2d228f9'), 'Omega-Verification-EN-FR-Final.pdf': (43603, '69a8fc2aec93cf718288246fddf66f24e72f7811988a126b050082ea398446ab')}
PARTS = (('reader-part-00', 3600000, '8b78e3197fe6031958aca000f5080861e7c98dd62a4d0eaa40a3cc37aaf5d9f3'), ('reader-part-01', 3600000, '0899825eb37b0fa9fb766629f14d7f2c542da8ddeb96db3c0d252336779effb8'), ('reader-part-02', 3600000, '9af1ffb41994669c1a9d61039942122b0b2e05f148da8dbcedd7a5df6342cc38'), ('reader-part-03', 3600000, 'f9fcec61ebbaa8a043e129a5483c6d1918b55959af12b39740bb12885c24a31c'), ('reader-part-04', 528132, '67fc1c3483a65a82073c795a0b52e43da907532bd056af15d089ed3a9d7073ab'))
COVER_PINS = {'reconstruction-cover-en.jpg': (322992, 'ebe31c30e238f44f09358ae07e65d5e02fcf10076fcf46f81d61021380fd7594'), 'reconstruction-cover-fr.jpg': (324510, '196fd94977178a99e2667e406f05861d2177871fb6d30add83bc9a69a34cb3c0')}
READER_PIN=PINS[READER][1]
ORDER = (
 ("Omega-Encyclopedia-v8.8.8-EN-Final.pdf","English illustrated volume","Édition anglaise illustrée","425 pages","425 pages"),
 ("Omega-Encyclopedia-v8.8.8-FR-Final.pdf","French illustrated volume","Édition française illustrée","425 pages","425 pages"),
 (READER,"Bilingual offline reader","Lecteur bilingue hors ligne","508 evidence entries","508 entrées de preuves"),
 ("Omega-Encyclopedia-v8.8.8-Final-Collection.zip","Complete collection","Collection intégrale","All ten companion files","Les dix fichiers constitutifs"),
 ("Omega-Reconstruction-Kit-Final.zip","Reconstruction kit","Trousse de reconstitution","Reproduce the historical verification","Reproduire la vérification historique"),
 ("Omega-Editorial-Sources-Final.zip","Editorial sources","Sources éditoriales","Original artwork and build tools","Illustrations originales et outils de composition"),
 ("Omega-Verification-EN-FR-Final.pdf","Independent verification","Registre de vérification","Native evidence and exact limits","Preuves natives et limites précises"),
 ("Omega-Concordance-EN-FR-Final.pdf","Bilingual concordance","Concordance bilingue","Page and evidence mapping","Correspondance des pages et des preuves"),
 ("Omega-Lineage-Final.csv","Lineage register","Registre de filiation","471 preserved controls","471 contrôles conservés"),
 ("Omega-Changes-Final.csv","Changes register","Registre des modifications","Auditable revision history","Historique vérifiable des révisions"),
 (SUMS,"SHA-256 manifest","Manifeste SHA-256","Authenticate nine individual assets; collection has an internal manifest","Authentifier neuf fichiers; la collection contient son propre manifeste"),
)
COPY={
 "en":{
  "title":"The Civilizational Reconstruction Encyclopedia Ω",
  "edition":"Illustrated reconstruction edition · 30 December 2026",
  "intro":"A civilization-scale atlas of the architecture, history, evidence and enduring principles of SOVEREIGN Ω. Explore two illustrated volumes and independently reproduce the documented engineering.",
  "read":"Read online","pdf":"English PDF","switch":"Français","constitution":"Constitution Ω","home":"SOVEREIGN Ω home",
  "metrics":["pages per edition","original illustrations","historical controls","verified signatures"],
  "scope":"Documentary qualification: verified reconstruction and historical replay. W28 remains 5 PASS / 6 HOLD; all 163 full operational cases remain HOLD. No adoption, production authority, live settlement or Financial Genesis is implied.",
  "all":"Explore the library","files":"11 original downloads","old":"Earlier 357-page audited edition","proof":"Verify the originals",
  "proofintro":"Place the SHA-256 manifest beside the original files and verify them:","release":"Immutable GitHub release","footer":"One Genesis. One Constitution. Infinite Evolution.",
 },
 "fr":{
  "title":"L’Encyclopédie de la reconstruction civilisationnelle Ω",
  "edition":"Édition illustrée de reconstitution · 30 décembre 2026",
  "intro":"Un atlas à l’échelle d’une civilisation : l’architecture, l’histoire, les preuves et les principes pérennes de SOVEREIGN Ω. Découvrez deux volumes illustrés et reproduisez les résultats techniques documentés.",
  "read":"Lire en ligne","pdf":"PDF français","switch":"English","constitution":"Constitution Ω","home":"Accueil SOVEREIGN Ω",
  "metrics":["pages par édition","illustrations originales","contrôles historiques","signatures vérifiées"],
  "scope":"Qualification documentaire : reconstitution et relecture historique vérifiées. W28 : 5 réussites et 6 cas en attente; les 163 cas de qualification opérationnelle intégrale demeurent en attente. Ni adoption, ni autorisation de production, ni règlement sur réseau actif, ni Genèse financière ne sont attestés.",
  "all":"Découvrir la bibliothèque","files":"11 fichiers originaux","old":"Édition technique auditée antérieure de 357 pages","proof":"Vérifier les originaux",
  "proofintro":"Placez le manifeste SHA-256 à côté des fichiers originaux, puis vérifiez-les :","release":"Publication GitHub immuable","footer":"Une Genèse. Une Constitution. Une évolution infinie.",
 }
}
def require(ok,msg):
 if not ok:raise ValueError(msg)
def checked(raw,pin,name):
 require((len(raw),sha256(raw).hexdigest())==pin,"Reconstruction bytes differ: "+name)
 return raw
def route(lang): return "index.html" if lang=="en" else "fr.html"
def label(lang): return "Encyclopedia Ω" if lang=="en" else "Encyclopédie Ω"
def notice(lang,prefix=""):
 d=COPY[lang]
 return (f'<section class="vision-card encyclopedia-entry"><p class="eyebrow">{d["edition"]}</p><h2>{d["title"]}</h2><p>{d["intro"]}</p><a class="button secondary" href="{prefix}encyclopedia/{route(lang)}">{label(lang)} →</a></section>')
def page(lang):
 d=COPY[lang];fr=lang=="fr";other="en" if fr else "fr"
 name=f"Omega-Encyclopedia-v8.8.8-{lang.upper()}-Final.pdf"
 cards=[]
 for f,en,frtitle,note,frnote in ORDER:
  size=PINS[f][0];unit=("Mo" if fr else "MB") if size>=1e6 else ("ko" if fr else "KB");s=f"{size/(1e6 if size>=1e6 else 1e3):.2f}"
  if fr:s=s.replace(".",",")
  cards.append(f'<a class="card" href="{DOWNLOAD}{f}"><span class="type">{f.rsplit(".",1)[1].upper()} · {s} {unit}</span><strong>{escape(frtitle if fr else en)}</strong><span>{escape(frnote if fr else note)}</span><span class="download">↓</span></a>')
 metric="".join(f'<div><dt>{v}</dt><dd>{a}</dd></div>' for v,a in zip(("425","17","471","180"),d["metrics"]))
 return f"""<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{d['title']} · v8.8.8 ∞</title><meta name="description" content="{escape(d['intro'],quote=True)}"><link rel="stylesheet" href="reconstruction.css"><link rel="alternate" hreflang="{other}" href="{route(other)}"></head><body><a class="skip" href="#content">{'Aller au contenu' if fr else 'Skip to content'}</a><header><a class="brand" href="../{route(lang)}">🌌♾️ SOVEREIGN Ω</a><nav><a href="../constitution/{route(lang)}">{d['constitution']}</a><a href="{route(other)}" lang="{other}">{d['switch']} ↗</a></nav></header><main id="content"><section class="hero"><div><p class="eyebrow">SOVEREIGN Ω · v8.8.8 ∞ · R3.18</p><h1>{d['title']}</h1><p class="edition">{d['edition']}</p><p class="intro">{d['intro']}</p><div class="actions"><a class="primary" href="{READER}#{lang}/home">{d['read']} →</a><a class="secondary" href="{DOWNLOAD}{name}">{d['pdf']} ↓</a></div><dl class="metrics">{metric}</dl></div><figure><img src="reconstruction-cover-{lang}.jpg" alt="{'Couverture de l’édition française' if fr else 'Cover of the English illustrated edition'}"></figure></section><aside class="scope"><strong>W28 · 5 PASS / 6 HOLD</strong><p>{d['scope']}</p></aside><section id="downloads"><p class="eyebrow">{d['files']}</p><h2>{d['all']}</h2><div class="grid">{''.join(cards)}</div></section><section class="proof"><h2>{d['proof']}</h2><p>{d['proofintro']}</p><code>sha256sum -c {SUMS}</code><code>shasum -a 256 -c {SUMS}</code><div class="actions"><a class="secondary" href="{SUMS}">SHA-256 ↓</a><a class="secondary" href="{MANIFEST}">JSON ↓</a><a class="secondary" href="{RELEASE}">{d['release']} ↗</a></div><p><a href="audited-{lang}.html">{d['old']} ↗</a></p></section></main><footer><a href="../{route(lang)}">{d['home']}</a><p>{d['footer']}</p></footer></body></html>"""
def publish(root,read_file):
 raw=read_file(root,SOURCE+MANIFEST);manifest=json.loads(raw)
 require(manifest["schema"]=="encyclopedia-reconstruction/1" and manifest["release"]==RELEASE and manifest["status"]=="documentary-qualified-operational-hold" and manifest["w28"]=={"pass":5,"hold":6},"Reconstruction manifest identity differs")
 require({r["name"]:(r["bytes"],r["sha256"]) for r in manifest["assets"]}==PINS and len(manifest["assets"])==11,"Reconstruction release roster differs")
 require([(r["path"],r["bytes"],r["sha256"]) for r in manifest["reader_parts"]]==list(PARTS),"Reconstruction part manifest differs")
 require({r["name"]:(r["bytes"],r["sha256"]) for r in manifest["covers"]}==COVER_PINS,"Reconstruction cover pins differ")
 reader=b"".join(checked(read_file(root,SOURCE+n),(size,h),n) for n,size,h in PARTS)
 checked(reader,PINS[READER],READER)
 sums=checked(read_file(root,SOURCE+SUMS),PINS[SUMS],SUMS)
 require({n:h for h,n in (x.split(maxsplit=1) for x in sums.decode().splitlines())}=={n:v[1] for n,v in PINS.items() if n not in (SUMS,"Omega-Encyclopedia-v8.8.8-Final-Collection.zip")},"Reconstruction checksum roster differs")
 result={MANIFEST:raw,SUMS:sums,READER:reader,"index.html":page("en").encode(),"fr.html":page("fr").encode(),"reconstruction.css":read_file(root,SOURCE+"reconstruction.css")}
 for n,pin in COVER_PINS.items():result[n]=checked(read_file(root,SOURCE+n),pin,n)
 require(set(result)==set(STATIC),"Reconstruction output roster differs")
 return result
def preserve_audited(files):
 preserved=dict(files)
 for lang in ("en","fr"):
  other="fr" if lang=="en" else "en"
  raw=preserved.pop(route(lang)).decode().replace(f'href="{route(other)}"',f'href="audited-{other}.html"')
  preserved["audited-"+lang+".html"]=raw.encode()
 return preserved
