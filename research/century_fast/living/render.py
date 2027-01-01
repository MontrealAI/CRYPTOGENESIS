"""Rebuild the bilingual standalone web reader from this release and the v1 image plates."""
import sys,json,base64,hashlib
from pathlib import Path
p=Path(__file__).resolve().parent
def text(n):return (p/n).read_text()
def data(n):return json.dumps(json.loads(text(n)),ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
def b64(b):return base64.b64encode(b).decode()
page=text('template.html')
for t,k in [('PANEL','ui.html'),('ARCHIVE','archive.html'),('STYLE','observatory.css')]:page=page.replace('%%'+t+'%%',text(k))
for t,k,d in [('ART','Orchard','4df1cf01409047ac73441ecafe4b0de17e51637944c21f5de1984d778d26ee05'),('ART2','Court','f8db8061244077e7ad5653ee2a0a67a93772045a5d73ade3240bb5244fb14d2b')]:
 raw=(Path(sys.argv[1])/(k+'.jpg')).read_bytes()
 assert hashlib.sha256(raw).hexdigest()==d
 page=page.replace('%%'+t+'%%',b64(raw))
info='const calibrationHistory='+data('history/editions.json')+',register='+data('sources/register.json')+',mapProof='+data('sources/map.json')+',snapshot='+data('history/snapshot.json')+';'
code='\n'.join([text('long.js'),text('observe.js'),text('review.js'),text('calibrate.js'),info,text('reader.js').replace('%%OBS%%',text('panel.js')+'\n'+text('explore.js'))])
page=page.replace('%%HASH%%',b64(hashlib.sha256(code.encode()).digest())).replace('%%CODE%%',code)
assert '</script' not in code and '%%' not in page
Path(sys.argv[2]).write_text(page)
