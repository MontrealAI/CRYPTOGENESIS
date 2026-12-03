"""Offline, locale-matched readers for the acceptance record. No remote assets."""
from __future__ import annotations
import json
from collections import Counter
from html import escape as esc
from .civilization_console_catalog import (COMPARISONS, COSTS, DELIVERABLES, GATES, LEVEL_SCOPE,
    LEVELS, ORIGINS, SECTIONS, STATUS, VERDICTS)
from .civilization_console_model import member

CSS = '''*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:#f3f5ef;color:#152b29;font:16px/1.52 "Inter","Atkinson Hyperlegible Next",Arial,sans-serif}a{color:#075e55;text-underline-offset:.21em}a:focus-visible,summary:focus-visible,button:focus-visible,input:focus-visible{outline:3px solid #dc712e;outline-offset:3px}header{background:#102f2c;color:#f5f6ec;padding:.8rem max(calc((100vw - 1180px)/2),1.2rem);display:flex;align-items:center;justify-content:space-between;gap:1rem;border-bottom:4px solid #a0ceac}header a{color:#fff;text-decoration:none}header .brand{font-weight:750;letter-spacing:.025em}header nav{display:flex;gap:1rem;align-items:center;font-size:.94rem}main{max-width:1180px;margin:0 auto;padding:2.6rem 1.2rem 4rem}h1,h2,h3{line-height:1.14;color:#143832}h1{max-width:45rem;font:clamp(2.3rem,5vw,4.7rem)/1.02 "Instrument Serif",Georgia,serif;letter-spacing:-.045em;margin:.5rem 0 1.05rem}h2{margin:0 0 1rem;font:clamp(1.65rem,3vw,2.5rem)/1.1 "Instrument Serif",Georgia,serif;letter-spacing:-.025em}h3{margin:.25rem 0 .55rem;font-size:1.1rem}p{max-width:85ch;margin:.45rem 0 .85rem}.hero{display:grid;grid-template-columns:2.3fr 1fr;gap:2rem;align-items:end;border-bottom:1px solid #aebfb5;padding-bottom:1.8rem}.verdict{padding:1.1rem 1.25rem;background:#e1e8df;border-left:4px solid #53785f}.verdict strong{display:block;font-size:1.65rem;line-height:1.18}.small,.muted,small{color:#475d58;font-size:.91rem}.nav{display:flex;gap:.55em 1.2em;flex-wrap:wrap;margin:.9rem 0 1.5rem}.nav a{font-weight:650}.meta,code,pre{font-family:"IBM Plex Mono",ui-monospace,monospace}.meta{font-size:.8rem;overflow-wrap:anywhere}.bar{display:grid;grid-template-columns:repeat(3,1fr);gap:1px;background:#b4c4b7;border:1px solid #b4c4b7;margin:1.25rem 0}.bar div,.card,details{background:#fffef8;padding:1rem 1.15rem}.bar strong{font-weight:750}.number{font:bold 1.55rem/1.1 "IBM Plex Mono",monospace;color:#186458}.panel{margin:2rem 0;scroll-margin-top:1rem}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,19rem),1fr));gap:.75rem}.card,details{border:1px solid #c2cfc3;border-radius:.3rem;min-width:0;overflow-wrap:anywhere}.card p:last-child{margin-bottom:0}.id{font-family:ui-monospace,monospace;letter-spacing:.015em;font-size:.82rem}.tag{display:inline-block;border:1px solid #a8bcb1;border-radius:1em;padding:.12rem .56rem;font-size:.78rem;font-weight:700;white-space:nowrap;color:#27443c;background:#edf1e8}.tag.pass,.tag.observed,.tag.measured{background:#d9eddd;color:#17512c}.tag.fail,.tag.adverse{background:#f6dfd8;color:#812f21;border-color:#d6a28e}.tag.partial,.tag.limited,.tag.modeled{background:#f6edcd;color:#664a0a}.table{overflow:auto;border:1px solid #bccac0;background:#fffef8;border-radius:.3rem}.table table{width:100%;border-collapse:collapse;min-width:36rem;text-align:left;font-size:.91rem}th,td{border-bottom:1px solid #d7dfd5;vertical-align:top;padding:.65rem .75rem;overflow-wrap:anywhere}th{background:#e5ece2;color:#2c5147}td:first-child{font-weight:600}details{margin:.5rem 0}summary{cursor:pointer;font-weight:650}.links{display:flex;gap:.3rem .85rem;flex-wrap:wrap}.links a{font-size:.88rem}.filter{display:flex;flex-wrap:wrap;align-items:center;gap:.65rem;margin:.6rem 0}.filter input{font:inherit;border:1px solid #729084;border-radius:.2rem;padding:.35rem .55rem;max-width:100%}pre{font-size:.84rem;background:#e6ece4;padding:.8rem;white-space:pre-wrap;overflow-wrap:anywhere}.edge{border-left:3px solid #719a79;padding:.4rem .8rem;margin:.5rem 0}.skip{position:absolute;left:-10000px}.skip:focus{left:1rem;top:.5rem;background:#fff;padding:.5rem}.visually-hidden{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}footer{margin-top:3rem;border-top:1px solid #b0c0b5;padding-top:1rem}button{font:inherit} [hidden]{display:none!important}@media(max-width:700px){main{padding:1.4rem .8rem 3rem}.hero{grid-template-columns:1fr;gap:.35rem}.bar{grid-template-columns:1fr}.grid{grid-template-columns:1fr}header nav{gap:.6rem}header{padding:.7rem .8rem}.table table{min-width:30rem}}@media print{body{color:#000;background:#fff}header,.nav,.filter,.skip,footer{display:none}main{padding:0}.panel{break-inside:avoid}.card,details,.verdict{background:#fff}.hero{display:block}.table{overflow:visible}.table table{min-width:0}summary{list-style:none}a{color:inherit}h1{font-size:30pt}}'''
JS = '''"use strict";document.querySelectorAll("[data-filter]").forEach(input=>{const group=document.getElementById(input.dataset.filter);const status=document.getElementById(input.dataset.filter+"-count");input.addEventListener("input",()=>{const q=input.value.toLocaleLowerCase();let n=0;group.querySelectorAll("[data-row]").forEach(row=>{row.hidden=!row.textContent.toLocaleLowerCase().includes(q);n+=!row.hidden});status.textContent=String(n)})});'''


def link(url, label, download=False):
    return '<a href="'+esc(url,quote=True)+'"'+(' download' if download else '')+'>'+esc(str(label))+'</a>'


def table(headers, rows, group=None):
    return '<div class="table" tabindex="0"><table><thead><tr>'+''.join('<th scope="col">'+esc(x)+'</th>' for x in headers)+'</tr></thead><tbody'+(' id="'+group+'"' if group else '')+'>'+''.join('<tr data-row>'+''.join('<td>'+str(cell)+'</td>' for cell in row)+'</tr>' for row in rows)+'</tbody></table></div>'


def render(record, standard):
    pages = {'assets/console.css':CSS.encode(), 'assets/console.js':JS.encode()}
    obs, files = record['observations'], record['files']
    for lang in ('en','fr'):
        en=lang=='en'; other='fr' if en else 'en'; t=lambda a,b:a if en else b
        tr=lambda item:esc(item[lang]); home=lambda lng:'index.html' if lng=='en' else 'fr.html'
        filename=lambda name,lng=lang:home(lng) if name=='home' else name+'-'+lng+'.html'
        datafile=lambda key:link(member(files[key]),files[key]['title'][lang],True)
        obslink=lambda key:link(filename('findings')+'#o-'+key,obs[key]['title'][lang])
        def links(ids):
            return '<div class="links">'+''.join(obslink(key) for key in ids)+'</div>' if ids else ''
        def tag(code):
            return '<span class="tag '+code+'">'+tr(STATUS[code])+'</span>'
        def section(anchor,title,body):
            return '<section id="'+anchor+'" class="panel"><h2>'+esc(title)+'</h2>'+body+'</section>'
        labels={'home':t('Overview','Vue d’ensemble'),'findings':t('Campaign','Campagne'),'register':t('Decisions','Décisions'),'economy':t('Economics','Économie'),'sources':t('Evidence & replay','Preuves et relecture'),'standard':t('Edition 2 register','Registre de l’édition 2')}
        def nav():
            return '<nav class="nav" aria-label="'+t('Sections','Rubriques')+'">'+''.join(link(filename(k),v) for k,v in labels.items())+'</nav>'
        def write(name,title,body):
            alt=filename(name,other)
            shell='<!doctype html><html lang="'+lang+'"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'self\' file:; script-src \'self\' file:; img-src \'self\' file:; base-uri \'none\'; form-action \'none\'"><title>'+esc(title)+' · CIVILIZATION GENESIS Ω</title><link rel="stylesheet" href="assets/console.css"><script src="assets/console.js" defer></script></head><body><a class="skip" href="#main">'+t('Skip to content','Aller au contenu')+'</a><header><a class="brand" href="'+home(lang)+'">CIVILIZATION GENESIS Ω</a><nav><a lang="'+other+'" hreflang="'+other+'" href="'+alt+'">'+t('Français','English')+'</a></nav></header><main id="main">'+nav()+body+'<footer>'+link('campaign.json',t('Machine-readable record','Registre lisible par machine'),True)+' · '+link('SHA256SUMS',t('File digests','Empreintes des fichiers'),True)+'</footer></main></body></html>'
            pages[filename(name)]=shell.encode()
        def filter_widget(group):
            return '<label class="filter">'+t('Filter rows','Filtrer les lignes')+' <input type="search" data-filter="'+group+'"><output aria-live="polite" id="'+group+'-count"></output></label>'
        def decision_set(group,catalog):
            rows=[]
            for ident,label in catalog.items():
                row=record[group][ident]
                rows.append(('<span id="'+group+'-'+ident+'" class="id">'+esc(ident)+'</span>',tr(label),tag(row['status']),tr(row['reason'])+links(row['observations'])))
            return filter_widget(group)+table([t('ID','ID'),t('Requirement','Exigence'),t('Decision','Décision'),t('Basis and outstanding work','Justification et travail restant')],rows,group)
        n=sum(r['status']=='pass' for r in record['gates'].values()); failed=sum(r['status']=='fail' for r in record['gates'].values())
        overall=t('GO within the declared scope','GO dans le périmètre déclaré') if n==14 else t('Core milestone remains open','Jalon principal ouvert')
        counts=Counter(row['level'] for row in obs.values()); revision=record['source']['revision']
        hero='<div class="hero"><div><p class="small">'+tr(LEVEL_SCOPE[record['source']['scope']])+' · '+esc(record['as_of'])+'</p><h1>'+tr(record['title'])+'</h1><p>'+tr(record['summary'])+'</p></div><aside class="verdict"><strong>'+overall+'</strong>'+str(n)+t(' of 14 gates passed',' exigences satisfaites sur 14')+' · '+str(failed)+t(' NO-GO',' NO-GO')+'</aside></div>'
        levelbar='<div class="bar">'+''.join('<div><span class="number">'+key+'</span> <strong>'+tr(label)+'</strong><p class="small">'+str(counts[key])+t(' sourced observations',' observations sourcées')+'</p></div>' for key,label in LEVELS.items())+'</div>'
        def panel(key):
            ids=[key2 for key2,row in obs.items() if row['section']==key]
            if not ids: return '<p class="muted">'+t('Awaiting original evidence.','En attente d’une preuve originale.')+'</p>'
            first=obs[ids[0]]
            return '<p>'+tr(first['finding'])+'</p>'+links(ids)
        quick=''.join('<article class="card"><h3>'+tr(L)+'</h3>'+panel(k)+'</article>' for k,L in SECTIONS.items() if k in {'opportunity','construction','qualification','reward','rights','operations','economy','reinvestment','successor'})
        scope=table([t('Separate verdict','Décision distincte'),t('Status','État'),t('Basis','Justification')],[(tr(L),tag(record['verdicts'][k]['status']),tr(record['verdicts'][k]['reason'])+links(record['verdicts'][k]['observations'])) for k,L in VERDICTS.items()])
        write('home',labels['home'],hero+levelbar+'<p class="meta">'+t('Source revision','Révision source')+' '+esc(revision)+'</p><p>'+link('EXECUTIVE-'+lang+'.md',t('Executive brief','Synthèse de direction'))+' · '+link('TECHNICAL-'+lang+'.md',t('Technical report','Rapport technique'))+'</p>'+section('lifecycle',t('The productive cycle','Le cycle productif'),'<div class="grid">'+quick+'</div>')+section('authority',t('Additional commissioning decisions','Décisions distinctes de mise en service'),scope))
        findings=''
        for k,L in SECTIONS.items():
            rows=''
            for ident,row in obs.items():
                if row['section']!=k: continue
                bound=[]
                for ref in row['bindings']:
                    typed=''
                    if 'pointer' in ref:
                        val=json.dumps(ref['value'],ensure_ascii=False,sort_keys=True)
                        typed=' <code>'+esc(ref['pointer'])+'</code> = <code>'+esc(val[:480])+('…' if len(val)>480 else '')+'</code>'
                    bound.append('<li>'+datafile(ref['file'])+typed+'</li>')
                rows+='<article class="card" id="o-'+ident+'"><p class="small">'+tag(row['outcome'])+' · '+row['level']+' · '+tr(ORIGINS[row['origin']])+'</p><h3>'+tr(row['title'])+'</h3><p>'+tr(row['finding'])+'</p><details><summary>'+t('Inspect original bindings','Inspecter les sources originales')+'</summary><ul>'+''.join(bound)+'</ul></details></article>'
            findings+=section(k,L[lang],'<div class="grid">'+rows+'</div>' if rows else panel(k))
        graph=''.join('<div class="edge"><strong>'+tr(e['from'])+' → '+tr(e['to'])+'</strong><br>'+tr(e['relation'])+' · '+obslink(e['observation'])+'</div>' for e in record['lineage']) or '<p>'+t('No lineage edge is qualified in this record.','Aucun lien de filiation n’est qualifié dans ce dossier.')+'</p>'
        write('findings',labels['findings'],'<h1>'+labels['findings']+'</h1>'+section('graph',t('Capability and funding graph','Graphe des capacités et du financement'),graph)+findings)
        write('register',labels['register'],'<h1>'+labels['register']+'</h1>'+section('gate-register',t('14 commissioning gates','14 exigences de mise en service'),decision_set('gates',GATES))+section('additional',t('Additional verdicts','Décisions distinctes'),decision_set('verdicts',VERDICTS))+section('deliverable-register',t('20 engineering deliverables','20 livrables d’ingénierie'),decision_set('deliverables',DELIVERABLES)))
        costrows=[]
        for ident,L in COSTS.items():
            row=record['costs'][ident]; amounts=[]
            for x in row['values']:
                ref=x['ref'];amounts.append('<strong>'+esc(str(ref['value']))+' '+tr(x['unit'])+'</strong> · '+datafile(ref['file'])+' <code>'+esc(ref['pointer'])+'</code>')
            costrows.append((tr(L),tag(row['status']),'<br>'.join(amounts),tr(row['note'])+links(row['observations'])))
        write('economy',labels['economy'],'<h1>'+labels['economy']+'</h1>'+section('accounting',t('Complete-cost register','Registre des coûts complets'),'<p>'+t('Costs retain their source units. Unmeasured rows remain visible. Economic boundaries, internal transfers, held reserves and external receipts carry separate evidence.','Chaque coût conserve son unité source. Les postes non mesurés restent visibles. Le périmètre, les transferts internes, les réserves et les recettes externes ont leurs propres preuves.')+'</p>'+table([t('Category','Poste'),t('Basis','Base'),t('Value and unit','Valeur et unité'),t('Economic boundary and evidence','Périmètre économique et preuve')],costrows))+section('comparison-register',t('Comparators and ablations','Comparaisons et ablations'),decision_set('comparisons',COMPARISONS)))
        replay=''.join('<h3>'+tr(row['title'])+'</h3><p>'+tr(row['prerequisites'])+'</p><pre>'+esc(row['command'])+'</pre><div class="links">'+''.join(datafile(k) for k in row['files'])+'</div>' for row in record['replay'])
        filetab=table([t('Evidence','Preuve'),t('Source class','Classe de source'),t('Administration','Administration'),t('Original bytes and SHA-256','Octets originaux et SHA-256')],[(datafile(k),esc(f['kind']),tr(ORIGINS[f['origin']]),str(f['bytes'])+'<br><code>'+f['sha256']+'</code>') for k,f in sorted(files.items())],'files')
        verifytext=t('An independently retained outer digest authenticates the delivered file; the reader verifies every internal original and compares typed fields with their source JSON. Native signatures, evaluator conclusions and economic assumptions have their own procedures below.','L’empreinte externe conservée séparément authentifie le fichier reçu. Le lecteur vérifie chaque original et rapproche les champs typés de leur JSON source. Les signatures natives, conclusions expérimentales et hypothèses économiques ont leurs propres procédures ci-dessous.')
        write('sources',labels['sources'],'<h1>'+labels['sources']+'</h1>'+section('replay',t('Cold replay','Relecture indépendante'),'<p>'+verifytext+'</p><pre>python3 -I verify.py PACKAGE.zip --sha256 SHA256</pre>'+replay)+section('source-files',t('Original evidence files','Fichiers de preuve originaux'),filter_widget('files')+filetab))
        stdrows=[(esc(r['id']),esc(r['domain']),esc(r['title']),esc(r['requirement']),esc(r['status'])) for r in standard]
        write('standard',labels['standard'],'<h1>'+labels['standard']+'</h1><p>'+t('140 original requirements in 11 domains. The original English text and its recorded historical statuses are preserved. Current campaign decisions are in the separate 14-row register.','140 exigences originales dans 11 domaines. Le texte anglais d’origine et ses états historiques sont reproduits fidèlement. Les décisions de la campagne figurent au registre distinct de 14 exigences.')+'</p><p>'+datafile('edition2-register')+' · '+datafile('edition2-spec')+'</p>'+filter_widget('standard')+table(['ID',t('Domain','Domaine'),t('Original title','Titre original'),t('Original requirement','Exigence originale'),t('Historic status','État historique')],stdrows,'standard'))
        executive=['# '+record['title'][lang],record['summary'][lang],f'**{overall}** · {n}/14 · {record["as_of"]}',t('These decisions describe the evidence available at the stated revision.','Ces décisions décrivent les preuves disponibles à la révision indiquée.'),'`'+revision+'`']
        for k in ('opportunity','operations','economy','successor','controls'):
            summary=next((r['finding'][lang] for r in obs.values() if r['section']==k),t('Awaiting original evidence.','Preuve originale attendue.'))
            executive.append('**'+SECTIONS[k][lang]+'** '+summary)
        executive.extend('**'+L[lang]+'** '+STATUS[record['verdicts'][k]['status']][lang]+' · '+record['verdicts'][k]['reason'][lang] for k,L in VERDICTS.items())
        pages['EXECUTIVE-'+lang+'.md']=('\n\n'.join(executive)+'\n').encode()
        tech=['# '+t('Technical report','Rapport technique'),*executive[:4],verifytext]
        for group,catalog in [('gates',GATES),('deliverables',DELIVERABLES),('verdicts',VERDICTS),('comparisons',COMPARISONS)]:
            tech.append('## '+{'gates':t('Gates','Exigences'),'deliverables':t('Deliverables','Livrables'),'verdicts':t('Independent verdicts','Décisions distinctes'),'comparisons':t('Comparisons','Comparaisons')}[group]);tech.extend(f"- {k} · {L[lang]} · {STATUS[record[group][k]['status']][lang]} · {record[group][k]['reason'][lang]}" for k,L in catalog.items())
        for k,L in SECTIONS.items():
            tech.append('## '+L[lang]); findings=[(i,r) for i,r in obs.items() if r['section']==k]
            for i,r in findings:
                tech.append(f"- {i} · {r['level']} · {ORIGINS[r['origin']][lang]} · {r['finding'][lang]}")
                tech.extend('  - '+ref['file']+' · '+files[ref['file']]['sha256']+(' · '+ref['pointer']+' = '+json.dumps(ref['value'],ensure_ascii=False) if 'pointer' in ref else '') for ref in r['bindings'])
            if not findings: tech.append(t('Awaiting original evidence.','Preuve originale attendue.'))
        tech.append('## '+t('Costs and balances','Coûts et soldes'))
        for k,r in record['costs'].items():
            tech.append('- '+COSTS[k][lang]+' · '+STATUS[r['status']][lang]+' · '+r['note'][lang]);tech.extend('  - '+str(x['ref']['value'])+' '+x['unit'][lang]+' · '+x['ref']['file']+x['ref']['pointer'] for x in r['values'])
        tech.append('## '+t('Reproduction','Reproduction'));tech.append('```sh\npython3 -I verify.py PACKAGE.zip --sha256 SHA256\n```')
        for r in record['replay']:tech.extend([r['title'][lang],r['prerequisites'][lang],'```sh\n'+r['command']+'\n```'])
        pages['TECHNICAL-'+lang+'.md']=('\n\n'.join(tech)+'\n').encode()
    return pages
