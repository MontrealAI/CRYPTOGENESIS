"""Offline bilingual navigation. Authoritative review excerpts stay in English."""
from html import escape as e


def render(data):
    cards = []
    def card(key, heading, body):
        cards.append(f'<details><summary><b>{e(key)}</b> {e(heading)}</summary><pre>{e(body)}</pre></details>')
    for row in data['cases']:
        card(str(row['number']).zfill(2), row['fr'], row['minimum']+'\n\n'+row['gate']+' · '+
             row['references']+'\n'+row['candidate_test'])
    for row in data['matrix']:
        key = row['id']
        card(key,row['title'],f"p. {row['page']} · {row['authority']}\n\n"+row['requirement']+
             '\n\n'+row['control']+'\n'+row['gap']+'\n'+str(row['cases'])+' · '+row['link']+
             '\n'+(row['offline_check'] or '')+'\n'+row['section_sha256'])
    for key,row in {**data['supplement_review'],**data['applications']}.items():
        card(key,'Supplement / Supplément' if key.startswith('Q') else 'Application · p. '+key,row['text'])
    return '''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ω · R2 | Acceptance / Acceptation</title>
<style>body{margin:auto;max-width:880px;padding:4vw;background:#f8f7f3;color:#132e39;font:17px/1.5 system-ui}
h1{font: bold clamp(30px,5vw,52px) Georgia}strong{color:#94421e}input{font:inherit;padding:12px;width:92%}
summary{padding:14px 0;cursor:pointer;border-bottom:1px solid #cecfc9}b{display:inline-block;width:64px}
pre{white-space:pre-wrap;font:inherit;overflow-wrap:anywhere;background:white;padding:16px}
summary:after{content:" HOLD";color:#94421e;font-size:12px}small{overflow-wrap:anywhere}</style>
<header>Ω &nbsp; / &nbsp; v8.8.8 &nbsp; · &nbsp; ENGLISH REVIEW R2</header>
<h1>Acceptance register<br>Registre d’acceptation</h1>
<strong>HOLD · EN ATTENTE &nbsp; / &nbsp; 0 of 29 independently accepted · 0 sur 29 acceptés</strong>
<p>No verified TEST mandate, origin or case receipts. Test links are leads only. English review text is unsigned.</p>
<p lang="fr">Mandat TEST, genèse et preuves à confirmer. Les tests cités sont des pistes.
Les résumés français facilitent la lecture du projet anglais non signé. Aucune autorisation.</p>
<small>PDF SHA-256 · '''+data['review_pdf']+'''</small>
<p><input type="search" aria-label="Search / Recherche" placeholder="Search / Recherche · 18.13, Q5, reçu…"></p>
<output></output>'''+''.join(cards)+'''<script>
const rows=[...document.querySelectorAll("details")],box=document.querySelector("input");
box.oninput=()=>{for(const r of rows)r.hidden=!r.textContent.toLowerCase().includes(box.value.toLowerCase());
document.querySelector("output").textContent=rows.filter(r=>!r.hidden).length+" / "+rows.length};box.oninput()
</script></html>'''
