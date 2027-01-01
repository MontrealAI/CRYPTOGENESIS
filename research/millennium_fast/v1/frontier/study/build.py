"""Reprint the two 17-page studies offline with Python Playwright, Chromium and ImageMagick.
Réimpression hors ligne des deux études de 17 pages avec Playwright pour Python, Chromium et ImageMagick.
CHROMIUM=/path/to/chromium python3 -B build.py
The exact first edition supplies the tables and vector charts already embedded in Study-*.html.
Les tableaux et graphiques vectoriels intégrés dans Study-*.html proviennent de la première édition.
The four original PNGs in ../art and the typefaces in ../print/fonts are required.
Les quatre PNG originaux de ../art et les polices de ../print/fonts sont nécessaires.
The timestamp, JPEG encoding and font rendering may affect the PDF bytes.
L’horodatage, le codage JPEG et le rendu des polices peuvent influer sur les octets du fichier.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import os, shutil, subprocess
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
PLATES = ("keepsake", "evidence", "transit", "orreries")
LAYOUT = """() => Array.from(document.querySelectorAll('article'),(article,i)=>{
  const main=article.querySelector('main'), footer=article.querySelector('footer');
  const gap=()=>footer.getBoundingClientRect().top-(i?main:article.querySelector('.title')).getBoundingClientRect().bottom;
  if(i && i!==2 && i!==12)for(let k=1;k<=6 && gap()>=100;k++)main.style.zoom=1+k*.016;
  for(let k=1;i && k<=12 && gap()<18;k++)main.style.zoom=1-k*.015;
  return [Math.floor(gap()), main.scrollWidth-main.clientWidth-(i===12?58:0)];
})"""
def render(browser, folder, lang):
    name="Study-"+lang
    html=(ROOT/(name+".html")).read_text(encoding="utf-8")
    doc=folder/(name+".html")
    doc.write_text(html.replace("../art/","").replace(".png\"", ".jpg\""),encoding="utf-8")
    page=browser.new_page(viewport={"width":800,"height":1110},offline=True)
    page.emulate_media(media="print")
    page.goto(doc.as_uri(),timeout=90000)
    page.evaluate("document.fonts.ready")
    if not page.evaluate("""()=>document.images.length===4 && Array.from(document.images).every(i=>i.complete && i.naturalWidth>0 && i.alt) && Array.from(document.fonts).every(f=>f.status==='loaded')"""):
        raise RuntimeError("Check fonts and plates / Vérifier les polices et les illustrations")
    bounds=page.evaluate(LAYOUT)
    print(name,bounds,flush=True)
    if len(bounds)!=17 or any(gap<17 or excess>1 for gap,excess in bounds):
        raise RuntimeError("Check text bounds / Vérifier les limites du texte")
    page.pdf(path=str(ROOT/(name+".pdf")),print_background=True,
             prefer_css_page_size=True,tagged=True,outline=True)
    page.close()

if __name__=="__main__":
    with TemporaryDirectory() as d, sync_playwright() as pw:
        folder=Path(d)
        shutil.copytree(ROOT.parent/"print/fonts",folder/"fonts")
        (folder/"report.css").write_text((ROOT/"report.css").read_text().replace("../print/fonts/","fonts/"))
        for name in PLATES:
            subprocess.run([shutil.which("magick") or "convert",str(ROOT.parent/"art"/(name+".png")),
                            "-strip","-sampling-factor","4:4:4","-quality","92",str(folder/(name+".jpg"))],check=True)
        browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM",shutil.which("chromium")),
                                   args=["--disable-dev-shm-usage"])
        for lang in ("EN","FR"):
            render(browser,folder,lang)
        browser.close()
