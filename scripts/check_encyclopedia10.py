"""Publish nothing. Prepare an authenticated draft or check public anonymous readback."""
import json, hashlib, os, subprocess, sys, urllib.request
from pathlib import Path

REPO = 'MontrealAI/CRYPTOGENESIS'
TAG = 'encyclopedia-omega-v8.8.8-edition10-20261231'
PIN = '685a62463803d27dfcd194ca79828802748e9cd1b14c2c58a27db4f2a7a139d7'
BASE = 'https://api.github.com/repos/' + REPO + '/'
TITLE = 'SOVEREIGN Ω · Encyclopedia v8.8.8 ∞ · Illustrated Edition 10 / Édition illustrée 10'
NOTES = """**EN** · Download the bilingual HTML and open it offline. The English book has 422 pages and the French book has 447. The 42 illustrations accompany all 471 historical controls and a searchable atlas. Start with the guide inside the collection.

**FR** · Téléchargez le fichier HTML bilingue pour le consulter hors ligne. L’édition française compte 447 pages et l’édition anglaise, 422. Aux 42 illustrations s’ajoutent les 471 contrôles historiques et un atlas interrogeable. Le guide qui accompagne le recueil vous orientera dès la première lecture.

**Documentary approval / Approbation documentaire** · 19/19, R01–R06. R3.18 frozen / figée. W28 · 5 PASS, 6 HOLD. All 163 operational decisions remain on hold. Les 163 décisions opérationnelles demeurent en suspens. No activation or adoption. Aucune activation ni adoption.

MONTREAL.AI · AI assisted with writing, translation and verification and generated the illustrations. L’intelligence artificielle a contribué à la rédaction, à la traduction et à la vérification du texte, et a produit les illustrations.

**SHA-256**
"""
def need(ok, detail):
    if not ok: raise RuntimeError(detail)

def get(path):
    with urllib.request.urlopen(BASE + path, timeout=90) as f:
        return json.load(f)

def gh(path):
    return json.loads(subprocess.check_output(['gh','api','repos/'+REPO+'/'+path]))

def lock():
    data = Path('docs/encyclopedia/edition10-20261231/edition10-manifest.json').read_bytes()
    need(hashlib.sha256(data).hexdigest()==PIN,'Unexpected manifest')
    info=json.loads(data)
    assets={r['name']:r for r in info['assets']}
    need(len(assets)==len(info['assets'])==11 and info['tag']==TAG,'Roster')
    return assets

def verify(assets, release, public):
    need(release['tag_name']==TAG and not release['prerelease'] and release['draft'] is (not public),'Identity')
    need(sorted(r['name'] for r in release['assets'])==sorted(assets),'Asset set')
    if public:
        need(release['immutable'] and get('releases/latest')['tag_name']!=TAG,'Immutability / Latest')
        need(get('commits/'+TAG)['sha']==release['target_commitish'],'Tag')
    for a in release['assets']:
        name=a['name']
        record=assets[name]
        need(a['size']==record['bytes'] and a['state']=='uploaded',name)
        u='https://github.com/'+REPO+'/releases/download/'+TAG+'/'+name
        if public:
            need(a['browser_download_url']==u,name)
            with urllib.request.urlopen(u,timeout=120) as stream:
                h=hashlib.file_digest(stream,'sha256').hexdigest()
        else:
            api='repos/'+REPO+'/releases/assets/'+str(int(a['id']))
            with subprocess.Popen(['gh','api',api,'-H','Accept: application/octet-stream'],stdout=subprocess.PIPE) as proc:
                h=hashlib.file_digest(proc.stdout,'sha256').hexdigest()
                need(proc.wait()==0,name)
        need(h==record['sha256'],name)
        print(h,name,flush=True)

def main(mode):
    assets=lock()
    if mode=='verify-public':
        verify(assets,get('releases/tags/'+TAG),True)
        return
    need(mode=='prepare-draft','Mode')
    head=os.environ['GITHUB_SHA']
    need(os.environ['GITHUB_REF']=='refs/heads/main' and gh('commits/main')['sha']==head,'Canonical revision')
    need(not any(r['ref']=='refs/tags/'+TAG for r in gh('git/matching-refs/tags/'+TAG)),'Tag exists')
    def matches():
        return subprocess.check_output(['gh','api','--paginate','repos/'+REPO+'/releases?per_page=100','--jq','.[] | select(.tag_name == "'+TAG+'") | .id']).splitlines()
    need(not matches(),'Draft or release exists')
    paths=[Path('payload',name) for name in sorted(assets)]
    for p in paths:
        with p.open('rb') as f:
            need(p.is_file() and not p.is_symlink() and hashlib.file_digest(f,'sha256').hexdigest()==assets[p.name]['sha256'],p.name)
    notes=NOTES+'\n'.join('    '+assets[p.name]['sha256']+'  '+p.name for p in paths)
    subprocess.run(['gh','release','create',TAG,'--repo',REPO,'--draft','--latest=false','--target',head,'--title',TITLE,'--notes',notes,*map(str,paths)],check=True)
    ids=matches()
    need(len(ids)==1,'Expected one draft')
    result=gh('releases/'+str(int(ids[0])))
    need(result['target_commitish']==head,'Draft revision')
    verify(assets,result,False)
    print('Verified draft only. Inspect the draft before publication.')

if __name__=='__main__': main(sys.argv[1])
