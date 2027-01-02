"""Independent byte-level verification of the proposed overlay and retained frozen clauses."""
import argparse,hashlib,json,zipfile,csv,io,re
from pathlib import Path
def sha(b):return hashlib.sha256(b).hexdigest()
p=argparse.ArgumentParser();p.add_argument('--review',type=Path,required=True);p.add_argument('--third',type=Path,required=True);a=p.parse_args()
d=json.loads(a.third.read_bytes())
assert sha(a.review.read_bytes())==d['frozen_review_sha256']=='45ea0d04b54b3d5b508b0ac07260f0b73d0cc93fd9afdf2530a89aad5738810d'
assert d['status'].startswith('THIRD PROSPECTIVE') and len(d['changes'])==45
z=zipfile.ZipFile(a.review);assert z.testzip() is None
all_out={}
for name,expected in d['original_source_sha256'].items():
 raw=z.read(name);assert sha(raw)==expected
 source=raw.decode('utf-8')
 entries=[r for r in d['changes'] if r['source_path']==name]
 # Locate literal old fragments on ORIGINAL and reconstruct in forward order,
 # differing from generator's reverse-offset replacement.
 spans=[]
 for r in entries:
  old=r['old'];assert sha(old.encode())==r['old_sha256']
  assert source.count(old)==1 and r['en'] and r['fr']
  assert not any(x in r['fr'] for x in ('[…','[...','TODO','TBD'))
  start=source.index(old);spans.append((start,start+len(old),r['en']))
 spans.sort();pos=0;parts=[]
 for start,end,en in spans:
  assert start>=pos;parts += [source[pos:start],en];pos=end
 parts.append(source[pos:]);out=''.join(parts)
 assert sha(out.encode())==d['proposed_english_reconstruction_sha256'][name]
 all_out[name]=out
# Every unchanged numbered main clause remains the identical exact body by
# heading-based comparison. Article headings may be affected, not numbered rights.
main=next(n for n in all_out if n.startswith('source/01-'))
def clauses(s):
 matches=list(re.finditer(r'^###\s+(\d+\.\d+)\s+.*$',s,re.M));result={}
 for m in matches:
  # Bound the original clause by the next main article/numbered clause heading.
  tail=s[m.end():];n=re.search(r'^#{2,3}\s',tail,re.M)
  result[m[1]]=m.group()+tail[:n.start() if n else len(tail)]
 return result
orig=clauses(z.read(main).decode());new=clauses(all_out[main]);assert set(orig)==set(new)
affected={r['section'] for r in d['changes'] if r['source_path']==main and re.fullmatch(r'\d+\.\d+',r['section'])}
changed={k for k in orig if orig[k]!=new[k]}
# trailing blank lines and headings checked directly. No change to unrelated clauses.
assert changed==affected,(changed,affected)
for k in ('3.2','3.3','3.4','3.5','3.6','5.1','7.1','7.5','7.11','7.12','8.1','9.5','9.11','9.16','9.17','18.1','18.2','21.1','21.2','21.4','21.5'):
 assert orig[k]==new[k],k
charter=next(n for n in all_out if n.startswith('source/02-'))
assert all_out[charter].encode()==z.read(charter)
cases=list(csv.DictReader(io.StringIO(z.read('source/R3.18-unified-acceptance-register.csv').decode('utf-8-sig'))))
assert len(cases)==163 and len({r['case_id'] for r in cases})==163 and all(r['disposition']=='HOLD' for r in cases)
print(json.dumps(dict(frozen_source_hashes_equal=True,prospective_overlay_hash_checks=len(all_out),replacement_span_checks=45,
 numbered_main_clauses=len(orig),changed_numbered_main_clauses=len(changed),unchanged_numbered_main_clauses=len(orig)-len(changed),charter_byte_identical=True,
 specifically_protected_unmodified_clauses=21,original_cases_unchanged=163,original_cases_hold=163,adoption=False),indent=2,sort_keys=True))
