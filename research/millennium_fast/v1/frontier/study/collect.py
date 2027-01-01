"""Join original ten-path study and dated Observatory while retaining destinations."""
from pathlib import Path
import fitz, re,html,sys
P=Path(__file__).resolve().parent
dst=Path(sys.argv[1])
for l in ['EN','FR']:
 en=l=='EN'
 a=fitz.open(P/('Study-'+l+'.pdf'));b=fitz.open(P.parent/'print'/('Frontier-'+l+'.pdf'))
 v=fitz.open(P.parent/'transition'/('Intro-'+l+'.pdf'))
 titles=re.findall(r'<header>.*?<b>([^<>]+)</b></header>',(P/('Study-'+l+'.html')).read_text())
 assert len(titles)==16
 toc=[[1,'MILLENNIUM Ω × FAST TAKEOFF Ω',1]]+[[2,html.unescape(t),i+2] for i,t in enumerate(titles)]
 toc+=[[1,'CENTURY Ω × MILLENNIUM Ω',18]]+[[2,x[1],17+x[2]] for x in v.get_toc()]
 toc+=[[1,'FRONTIER Ω ALPHA',20]]+[[2,x[1].split('/')[-1].strip(),19+x[2]] for x in b.get_toc()]
 a.insert_pdf(v)
 a.insert_pdf(b)
 a.set_toc(toc)
 a.set_page_labels([{'startpage':0,'style':'D','firstpagenum':1},{'startpage':17,'style':'R','firstpagenum':1},{'startpage':19,'style':'D','prefix':'Ω · ','firstpagenum':1}])
 a.set_metadata(dict(title='MILLENNIUM Ω × FAST TAKEOFF Ω   /   FRONTIER Ω ALPHA',author='MONTREAL.AI',subject='Living Frontier Observatory' if en else 'Observatoire vivant des avancées',creationDate="D:20261231000000Z",modDate="D:20261231000000Z"))
 page=a[0];z=page.search_for('FRONTIER')[0];page.insert_link({'kind':fitz.LINK_GOTO,'from':fitz.Rect(43,z.y0-3,520,z.y1+3),'page':17,'to':fitz.Point(0,0)})
 dest=dst/('Millennium-Live-'+l+'.pdf')
 a.save(dest,garbage=2,deflate=True,no_new_id=True)
 c=fitz.open(dest);assert len(c)==24 and len(c.get_toc())==26
 src=fitz.open(P/('Study-'+l+'.pdf'))
 links=[x for p in c for x in p.get_links()]
 assert len(links)==62 and len([x for x in links if x.get('uri','').startswith('https://')])==46
 assert sorted(x['page'] for x in links if 'page' in x)==list(range(2,18))
 for i,p in enumerate(c):
  q=src[i] if i<17 else v[i-17] if i<19 else b[i-19]
  assert p.get_pixmap().digest==q.get_pixmap().digest and p.get_text()==q.get_text()
 print(dest.name,dest.stat().st_size,'24 page render matches, 62 links')
