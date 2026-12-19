"""Bilingual local snapshots. Never opens a socket, accepts input or embeds secrets."""
import base64
import hashlib
from datetime import datetime, timezone
from html import escape


# The only script can downgrade a snapshot. It cannot fetch, write or mark a check successful.
CLOCK="""const box=document.querySelector('main'),banner=document.querySelector('h1');
function age(){
 const now=Math.floor(Date.now()/1000),d=box.dataset;
 const expired=Number(d.expiry)>0 && now>=Number(d.expiry);
 const old=now<Number(d.at) || now-Number(d.at)>45;
 if(expired || (d.active==='1' && old)){
  banner.textContent=expired?d.stale:d.old;
  banner.className='warn';
 }
}
age();setInterval(age,1000);addEventListener('pageshow',age);document.addEventListener('visibilitychange',age);"""
PIN=base64.b64encode(hashlib.sha256(CLOCK.encode()).digest()).decode()


def render(state,fr):
    def t(en,french):
        return french if fr else en

    def when(epoch):
        return datetime.fromtimestamp(epoch,timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')

    words={
        'syncing':'Synchronisation', 'checking':'Vérification', 'stale':'Attestation expirée',
        'following':'Suivi en cours','stopped':'Arrêté','archive':'Archive locale',
        'starting':'Démarrage','refused':'Vérification impossible',
        'peer unavailable':'Pair indisponible','feed unavailable':'Source indisponible'}
    stage=state['stage']
    title=words[stage] if fr else ('Local archive' if stage=='archive' else stage.capitalize())
    active=int(stage in ('following','syncing','starting','checking'))
    expiry=0 if state.get('archive') or stage=='refused' else state.get('expires',0)
    level='warn' if stage in ('refused','stale','peer unavailable','feed unavailable') else ''
    older=t('Refresh to check status','Actualisez pour vérifier l’état')
    stale=t('Checkpoint expired','Attestation expirée')
    note=t('Read-only · no votes · no public port','Lecture seule · aucun vote · aucun port public')
    if state.get('archive'):
        note=t('Historical replay on one host. No live connection.','Relecture historique sur un seul hôte. Hors ligne.')
    if stage=='syncing':
        note=t('Checking blocks','Vérification des blocs')+f" · {state['current']} / {state['target']}"
    rows=[]
    summary=trail=''
    def row(label,value):
        rows.append('<dt>'+escape(label)+'</dt><dd>'+escape(str(value))+'</dd>')

    if 'height' in state:
        stats=[(t('Verified height','Hauteur vérifiée'),state['height']),
               (t('Epoch','Époque'),state['epoch']),(t('Seats','Sièges'),len(state['eligible']))]
        summary='<section>'+''.join(f'<div>{label}<strong>{v}</strong></div>' for label,v in stats)+'</section>'
        events=[]
        for block in state.get('recent',[]):
            for item in block['items']:
                label=item['kind']
                if label=='transfer':
                    label=f"{item['amount']} TEST · "+t('fee','frais')+f" {item['fee']}"
                if label=='replace_validator':
                    label=f"{item['outgoing']} → {item['incoming']}"
                events.append(f'<details><summary><b>#{block["height"]}</b> {escape(label)}</summary>'
                              f'<code>TX · {escape(item["tx"])}</code></details>')
        if events:
            trail='<h2>'+t('Certified history','Historique certifié')+'</h2>'+''.join(events)
            trail+='<p class="hint">'+t('Up to four entries per block · last six blocks',
                                    'Jusqu’à quatre entrées par bloc · six derniers blocs')+'</p>'
        row(t('Required peers','Pairs requis'),t('At least one matching reply','Au moins une réponse concordante')
            if state.get('peer_required') else t('None','Aucun'))
        row(t('Validators at this height','Validateurs à cette hauteur'),', '.join(state['eligible']))
        row(t('Retired seats','Sièges retirés'),', '.join(state['retired']) or '—')
        if state['watch']:
            row(t('Tracked transfer','Paiement suivi'),('✔ '+t('Included in block ','Inclus au bloc ')+str(state['included']))
                if state['included'] else t('Pending · no inclusion yet','En attente · inclusion non vérifiée'))
            row('Transaction',state['watch'])
        row(t('Checkpoint SHA-256','Point de contrôle SHA-256'),state['checkpoint'])
        row(t('Original expiry','Expiration initiale') if state.get('archive') else
            t('Evidence valid until','Expiration de l’attestation'),when(state['expires']))
        row(t('Peer observation','Observation des pairs'),when(state['last_peer_check']) if
            state['last_peer_check'] else t('No peer measurement','Aucune mesure des pairs'))
        for n,status in state.get('feeds',{}).items():
            row(t('Witness feed ','Source témoin ')+n,status if not fr else
                {'selected':'sélectionnée','unavailable':'indisponible','unverified':'non vérifiée',
                 'expired':'expirée','signed':'signée','behind':'en retard',
                 'limited':'limite atteinte'}.get(status,'état inconnu'))
        for name,health in state['peers'].items():
            row(name,health if not fr else {'matched':'concordance','conflict':'divergence','no response':'sans réponse'}[health])
        for key,en,french in [('chain','Chain','Chaîne'),('block','Block','Bloc'),
                              ('root','State root','Racine de l’état'),('floor','Recovery pin','Empreinte de reprise')]:
            row(t(en,french),state[key])
    lang,other,url=('fr','English','index.html') if fr else ('en','Français','fr.html')
    current='fr.html' if fr else 'index.html'
    alert=t('Snapshot as of','Relevé du')
    anchors='' if not rows else '<details class="pins"><summary>'+t('Checkpoint and roster','Point de contrôle et sièges')+'</summary><dl>'+''.join(rows)+'</dl></details>'
    return f'''<!doctype html><html lang="{lang}"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-{PIN}'; base-uri 'none'; form-action 'none'">
<title>SOVEREIGN Ω NODE · TEST</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:radial-gradient(ellipse at 80% 0,#163456,transparent 52%),#070f1d;color:#e6f0ff;font:17px/1.5 system-ui}}
main{{max-width:52rem;margin:auto;padding:2rem 5vw;overflow-wrap:anywhere}}
header{{display:flex;justify-content:space-between;gap:.5rem;flex-wrap:wrap;letter-spacing:.08em}}
a,dt,small{{color:#89f4d5}}a{{display:inline-block;min-height:44px}}
a:focus-visible,summary:focus-visible{{outline:3px solid #ffcb75}}h1{{font:400 clamp(2rem,6vw,3.8rem)/1.1 Georgia;margin:1rem 0}}
dl{{background:#112337;border:1px solid #344e69;border-radius:1rem;padding:1.3rem}}
dt{{font-size:.9rem}}dd{{margin:.3rem 0 1rem;font:1rem/1.5 monospace}}
time{{color:#ffd48b}}footer{{color:#b7c8df}}
section{{display:grid;grid-template-columns:1.45fr 1fr 1fr;border-block:1px solid #38546e;padding:1rem 0;gap:6px;color:#bfd0e7;font-size:.9rem}}
strong{{display:block;font:2rem/1.35 Georgia;color:#89f4d5}}
h2{{font:1.45rem Georgia;margin:1.6rem 0 .6rem}}summary{{cursor:pointer;min-height:46px;padding:.7rem 0}}
details{{border-top:1px solid #34506d}}summary::marker,b,.pins{{color:#89f4d5}}b{{display:inline-block;min-width:3rem;font:1rem monospace}}
code{{display:block;font-size:.87rem;padding:0 0 .85rem}}.warn{{color:#ffc384}}.hint,footer{{font-size:.9rem;color:#bdcde3}}
footer{{margin-top:1rem}}.stamp{{font-size:.94rem}}.stamp a{{margin-top:.4rem}}
</style><main data-at="{state['updated']}" data-active="{active}" data-expiry="{expiry}" data-old="{older}" data-stale="{stale}"><header>Ω &nbsp; SOVEREIGN NODE <a href="./{url}">{other}</a></header>
<small>v3.3.3 ∞ · TEST · {t('NO MONETARY VALUE','SANS VALEUR MONÉTAIRE')}</small>
<h1 class="{level}" aria-live="polite">{title}</h1><p>{note}</p>
<div class="stamp">{alert} <time>{when(state['updated'])}</time><br>
<a href="./{current}">{t('Refresh snapshot','Actualiser le relevé')} ↻</a></div>
{summary}{trail}{anchors}<footer>{t('Local verification only. Validator admission is separate.',
'Vérification locale uniquement. L’admission des validateurs est distincte.')}</footer></main><script>{CLOCK}</script></html>'''
