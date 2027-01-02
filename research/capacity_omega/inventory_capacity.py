from pathlib import Path
import ast,csv,re,subprocess,json,sys
root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parents[2]; rows=[]; calls=[]
rx=re.compile(r'(?:MAX_|MIN_|LIMIT|CAPACITY|QUOTA|CEILING|ENVELOPE|DEADLINE|TIMEOUT|WINDOW|FUEL|PAGE_SIZE|WORD_RESERVE|RECORD_RESERVE|BLOCK_BYTES|COUNT|CHUNK_SIZE)')
for d in ('cryptogenesis','sovereign_compute'):
 for p in sorted((root/d).rglob('*.py')):
  src=p.read_text();a=ast.parse(src);name=str(p.relative_to(root));
  for n in ast.walk(a):
   if isinstance(n,(ast.Assign,ast.AnnAssign)):
    ts=n.targets if isinstance(n,ast.Assign) else [n.target]
    for t in ts:
     if isinstance(t,ast.Name) and rx.search(t.id) and (t.id.isupper() or t.id.startswith('_') and t.id[1:].isupper()):
      val=ast.get_source_segment(src,n.value) or '';hits=[str(i+1) for i,l in enumerate(src.splitlines()) if re.search(r'\b'+re.escape(t.id)+r'\b',l) and i+1!=n.lineno];rows.append([name,n.lineno,t.id,' '.join(val.split()),','.join(hits),'REVIEW — not automatically artificial'])
   if isinstance(n,ast.Call):
    fn=n.func.attr if isinstance(n.func,ast.Attribute) else n.func.id if isinstance(n.func,ast.Name) else ''
    if fn in ('_integer','setrlimit','settimeout','_bounded','range','read','readline') and any(isinstance(x,ast.Constant) and isinstance(x.value,(int,float)) for x in n.args):
     code=ast.get_source_segment(src,n) or ''
     if fn=='range' and not re.search(r'\b(?:MAX|LIMIT|cap|quota|bound|size|pages|gas)\b',code,re.I):continue
     calls.append([name,n.lineno,fn,' '.join(code.split())[:450],'REVIEW — purpose and execution path must be established'])
for path,data,heads in [('capacity-name-candidates.csv',rows,['path','line','symbol','definition','same_file_references','disposition']),('capacity-literal-candidates.csv',calls,['path','line','call','expression','disposition'])]:
 with open(path,'w',newline='') as f:w=csv.writer(f);w.writerow(heads);w.writerows(data)
print('source',subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip(),'named candidate definitions',len(rows),'literal/check candidates',len(calls))
