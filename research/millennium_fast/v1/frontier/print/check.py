"""Check print editions against the released data. PyMuPDF 1.26.6 or compatible."""
import csv
from pathlib import Path
import fitz, json, hashlib, re
P=Path(__file__).resolve().parent
def load(rel):
    return json.loads((P.parent/rel).read_bytes())
def must(ok,label):
    if not ok:
        raise ValueError(label)
eng=load('engine/results.json')
rep=load('replays/results.json')
ctx=load('context/checked.json')
hist=load('history.json')
watch=hist[-1]['streams']
must([len(watch[k]) for k in ['living-possibility-watch','possible-now','verified-invention-watch']]==[4,3,0],'watch')
must(not eng['live']['changes'] and eng['live']['millennium']==eng['baseline']['millennium'],'unchanged reference')
for lang in ('EN','FR'):
    stem='Frontier-'+lang+'.pdf'
    d=fitz.open(P/stem)
    must(len(d)==len(d.get_toc())==5,'page count')
    must(d.xref_get_key(d.pdf_catalog(),'Lang')[1]==lang.lower()+'-CA','language')
    pages=[]
    for i,page in enumerate(d):
        content=page.get_text()
        must('Ω' in content and chr(65533) not in content,'text')
        must(len(page.get_images())==0 and len(page.get_drawings())>15,'vector figures')
        must(len(page.get_links())==[4,3,2,2,4][i] and all(k['uri'].startswith('https://') for k in page.get_links()),'links')
        for w in page.get_text('words'):
            must(page.rect.contains(fitz.Rect(w[:4])),'word outside page')
        pages.append(''.join(content.split()))
    def check(page,value):
        q=f'{value:,}' if isinstance(value,int) else str(value)
        if lang=='FR':q=q.replace(',','').replace('.',',')
        q=q.replace('-','−')
        must(q in pages[page-1],f'{lang} missing {q} on page {page}')
    check(1,'629.2')
    for x in rep['proof']['exploratory']:
        if x['requests'] in (16,64) or x['requests']==257 and x['order']=='published':
            check(2,x['xz_batch']);check(2,x['xz_shared_pages'])
    check(2,rep['repair']['archives']['bytes']);check(2,rep['repair']['checks']['bytes'])
    with (P.parent/'context/benchmark.csv').open() as f:
        for v in csv.DictReader(f):
            u=float(v['tokens_per_second'])
            digits=3 if v['version']=='6.0' and v['mode']=='Server' else 2
            check(3,f'{u:,.{digits}f}')
    for tag in ('xeon-offline-transfer','xeon-current-peer'):
        case=ctx['results'][tag]
        for k in ('annualAccepted','annualOnchain','annualCapex','annualNet'):
            check(4,case['delta2027'][k])
        check(4,case['centuryDelta']['net'])
        check(4,case['millenniumDelta']['net'])
        check(4,case['millenniumDelta']['alphaNet'])
    for x in [eng['baseline'],*eng['frames']]:
        check(5,x['millennium']['onchain']);check(5,x['millennium']['verified'])
    for n in (75,76,77):
        framesize=27240*n+1+sum(len(str(k)) for k in range(1,n+1))
        check(5,2097152-framesize)
    print(stem,'5 pages · 15 links · PASS',hashlib.sha256((P/stem).read_bytes()).hexdigest())
