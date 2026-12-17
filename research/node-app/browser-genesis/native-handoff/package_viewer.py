"""Prepare a private, offline replay kit from a successfully checked archive."""
from pathlib import Path
import hashlib,sys,zipfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
from viewer import server
here=Path(__file__).resolve().parent
web,archive,sha,out=sys.argv[1:]
srv,_=server(Path(web),Path(archive),sha)
with srv:
    pass
with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED) as z:
    for name in ['viewer.py','viewer.html','viewer.sha256']:
        z.write(here/name,name)
    for line in (here/'viewer.sha256').read_text().splitlines():
        digest,name=line.split()
        data=(Path(web)/name).read_bytes()
        if hashlib.sha256(data).hexdigest()!=digest:raise ValueError(name)
        z.writestr('web/'+name,data)
    z.write(archive,'archive.json')
    z.writestr('start.py',f'''from pathlib import Path
import sys,webbrowser
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
from viewer import server
app,url=server(here/'web',here/'archive.json','{sha}')
with app:
    print(url,flush=True)
    webbrowser.open(url)
    try:app.serve_forever()
    except KeyboardInterrupt:pass
''')
    z.writestr('START-HERE.txt',"""BROWSER GENESIS · UNSIGNED · Private engineering review / Essai privé
Extract this folder. With Python 3.10+ run python3 -I -B start.py
Use Chrome or Chromium. Select Verify both payments. Stop with Ctrl+C.
This replays one disposable TEST history. No wallet, signing or live payments.
Do not bypass operating system warnings. Keep the browser on this computer.

Décompressez ce dossier. Avec Python 3.10 ou plus récent, lancez python3 -I -B start.py
Utilisez Chrome ou Chromium. Choisissez Vérifier les deux paiements. Arrêt avec Ctrl+C.
Historique TEST temporaire. Aucun portefeuille, aucune signature, aucun paiement en direct.
Respectez les avertissements du système. Utilisez le navigateur sur cet ordinateur.
""")
