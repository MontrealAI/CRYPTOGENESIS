"""Validate actual local hyperlinks in both languages after extracting all four research kits.
Vérifier les liens locaux dans les deux langues une fois les quatre archives extraites.
CHROMIUM=/path/to/chromium python3 -IB design/local.py
"""
import hashlib,os
from pathlib import Path
from urllib.parse import urlsplit,unquote
from playwright.sync_api import sync_playwright

here=Path(__file__).resolve().parent.parent
root=here.parent
kits=('Millennium-v1.zip','Millennium-Frames.zip','Millennium-Frontier.zip','Living-Frontier-v1.zip')
def check(browser,entry,nested):
    page=browser.new_page(viewport={'width':390,'height':850},is_mobile=True,has_touch=True,reduced_motion='reduce')
    page.set_default_timeout(120000)
    errors=[]
    page.on('pageerror',lambda err:errors.append(str(err)))
    page.goto(entry.as_uri())
    page.wait_for_function("document.getElementById('status').hidden")
    if entry.name!='Millennium-12.html':
        page.wait_for_function("document.getElementById('j-check').dataset.state==='ok'")
    for i in range(2):
        page.locator('#lang').focus()
        page.keyboard.press('Enter')
        refs=page.eval_on_selector_all('a[href]',"""nodes=>nodes.filter(a=>a.protocol==='file:'&&!a.hash).map(a=>a.href)""")
        paths=[Path(unquote(urlsplit(ref).path)) for ref in refs]
        for p in paths:
            assert p.resolve().is_relative_to(root.resolve()) and p.is_file(),p.name
        for name,k in [('summary.csv','research/data/summary.csv'),('proof.zip','native/proof.zip'),('Millennium-EN.pdf','Millennium-EN.pdf'),('Millennium-FR.pdf','Millennium-FR.pdf'),('Audit-EN-FR.md','Audit-EN-FR.md')]:
            target=(root/'v1'/k) if nested else (root/name)
            assert target in paths,target
        for k in kits[:2] if entry.name=='Millennium-12.html' else kits:
            assert root/k in paths,k
        assert not errors,errors
        print(entry.name,page.get_attribute('html','lang'),len(paths),'PASS')
    page.close()

with sync_playwright() as p:
    for file in [root/'frames-kit/Millennium-12.html',here/'Millennium-Live.html',root/'Millennium-Live.html',root/'fr.html']:
        if file.parent==root and not file.exists():continue
        browser=p.chromium.launch(**({'executable_path':os.environ['CHROMIUM']} if os.getenv('CHROMIUM') else {}))
        try:check(browser,file,file.parent!=root)
        finally:browser.close()
