"""Build both publication routes and the self-contained reader from the pinned records."""
import hashlib as h,json,base64,sys,argparse,re,shutil
from pathlib import Path as P
D=P(__file__).resolve().parent
R=D.parent
V=R.parent/'product' if (R.parent/'product').exists() else R.parent/'v1'
sys.path.insert(0,str(R/'audit'))
from browser_inputs import generate,recorded_trial
def hash(b):return h.sha256(b).hexdigest()
def data(p):return json.loads(p.read_bytes())
def b64(b):return base64.b64encode(b).decode('ascii')
def receipts(p,end,pin):
 a=data(p/'results.json')
 assert hash((p/'pin.json').read_bytes())==pin
 assert a['pin']['height']==end and a['pin']==data(p/'pin.json')
 rows=[];tx={}
 for j in range(1,end+1):
  item,=data(p/'seals'/f'{j:08}.json')['native_block']['body']['transactions']
  raw=json.dumps(item,separators=(',',':'),sort_keys=True).encode('ascii')
  key=hash(raw);assert key==a['events'][j-1]['transaction'] and item['body']['chain_id']==a['pin']['chain_id']
  tx[key]=(j,item['body']['payload'],raw)
 for x in a['orders']:
  key=x['payment']['transaction'];height,payload,raw=tx[key]
  assert payload['action']=='job_settle' and payload['input']['job']==x['job']
  rows.append(dict(id=key,job=x['job'],height=height,amount=x['agreement']['amount'],batch=x['agreement']['milestone'],start=x['funding']['height'],raw=b64(raw)))
 return dict(rows=rows,pin=pin,chain=a['pin']['chain_id'],timeline=a['events'])
def build(out,hosted=False,french=False):
 with recorded_trial() as trial:
  proof={'56':receipts(trial,56,'fc7c02a96d6762dce45b0320c54f0face21a83ba99a76710d84547fc9b00d2ef'),'42':receipts(V/'run',42,'6a33879eeb190b6b80e3ce59b5d631a5fb2a36619271b4f311796c5ef5e9e8b2')}
  repair=generate('B',trial)
 e=data(R/'economy/preflight.json')
 stress=data(R/'economy/stress.json')
 assert e['screentest']['screen/ordinary']['profit']==78830 and len(stress['rows'])==24
 obj=dict(proof=proof,repair=repair,markets=e['screentest'],stress=stress['rows'],scale=data(V/'economics/scaling.json')['cases'],hosted=hosted)
 s=(D/'template.html').read_text().replace('@@LOGIC@@',(R/'audit/recover.js').read_text()).replace('@@DATA@@',json.dumps(obj,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c'))
 s=s.replace('@@FR@@',str(french).lower()).replace('@@LANG@@','fr-CA' if french else 'en')
 s=s.replace('@@TITLE@@','L’économie productive' if french else 'The productive economy').replace('@@SKIP@@','Aller au contenu' if french else 'Skip to content')
 fb=''
 if hosted:
  pdf='Economy-II-'+('FR' if french else 'EN')+'.pdf'
  fb='<object data="'+pdf+'" type="application/pdf" width="100%" height="750"><p>'+('Votre navigateur n’affiche pas les PDF intégrés.' if french else 'Your browser does not display embedded PDFs.')+' <a href="'+pdf+'" download>PDF</a></p></object>'
 s=s.replace('@@FALLBACK@@',fb)
 for n in ['cover','proof','hero','new']:
  p=D/'art'/(n+'.jpg')
  s=s.replace('@@'+n+'@@',p.name if hosted else 'data:image/jpeg;base64,'+b64(p.read_bytes()))
  if hosted:shutil.copyfile(p,out.parent/p.name)
 for name in ['Serif','Italic','Sans','Bold']:
  s=s.replace('@@'+name+'@@','data:font/woff;base64,'+b64((D/'fonts'/(name+'.woff')).read_bytes()))
 assert '@@' not in s
 out.write_text(s)
 print(out.name,out.stat().st_size,hash(out.read_bytes()))
if __name__=='__main__':
 out=P(sys.argv[1]);out.mkdir(exist_ok=True,parents=True)
 build(out/'Economy-II.html')
 build(out/'index.html',True)
 build(out/'fr.html',True,True)
