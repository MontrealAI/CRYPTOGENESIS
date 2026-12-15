"""Bilingual local snapshots. Never opens a socket, accepts input or embeds secrets."""
from datetime import datetime, timezone
from html import escape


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
    title=words[stage] if fr else stage.capitalize()
    note=t('Read-only · no votes · no public port','Lecture seule · aucun vote · aucun port public')
    if state.get('archive'):
        note=t('Historical replay on one host. No live connection.','Relecture historique sur un seul hôte. Hors ligne.')
    if stage=='syncing':
        note=f"{state['current']} / {state['target']}"
    rows=[]
    def row(label,value):
        rows.append('<dt>'+escape(label)+'</dt><dd>'+escape(str(value))+'</dd>')

    if 'height' in state:
        row(t('Last certified block','Dernier bloc certifié'),state['height'])
        row(t('Validators at this height','Validateurs à cette hauteur'),', '.join(state['eligible']))
        row(t('Retired seats','Sièges retirés'),', '.join(state['retired']) or '—')
        if state['watch']:
            row(t('Tracked transfer','Paiement suivi'),('✔ '+t('Included in block ','Inclus au bloc ')+str(state['included']))
                if state['included'] else t('Pending · no inclusion yet','En attente · inclusion non vérifiée'))
            row('Transaction',state['watch'])
        row(t('Checkpoint SHA-256','Point de contrôle SHA-256'),state['checkpoint'])
        row(t('Evidence valid until','Expiration de l’attestation'),when(state['expires']))
        row(t('Peer observation','Observation des pairs'),when(state['last_peer_check']) if
            state['last_peer_check'] else t('No peer measurement','Aucune mesure des pairs'))
        for name,health in state['peers'].items():
            row(name,health if not fr else ('concordance' if health=='matched' else 'sans réponse'))
        for key,en,french in [('chain','Chain','Chaîne'),('block','Block','Bloc'),
                              ('root','State root','Racine de l’état'),('floor','Recovery pin','Empreinte de reprise')]:
            row(t(en,french),state[key])
    lang,other,url=('fr','English','index.html') if fr else ('en','Français','fr.html')
    alert=t('Snapshot only. Refresh for changes. Check the time before relying on a reading.',
            'Instantané seulement. Actualisez la page et vérifiez l’heure de la dernière lecture.')
    return f'''<!doctype html><html lang="{lang}"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>SOVEREIGN Ω NODE · TEST</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:radial-gradient(ellipse at 80% 0,#163456,transparent 52%),#070f1d;color:#e6f0ff;font:17px/1.5 system-ui}}
main{{max-width:52rem;margin:auto;padding:2rem 5vw;overflow-wrap:anywhere}}
header{{display:flex;justify-content:space-between;gap:.5rem;flex-wrap:wrap;letter-spacing:.08em}}
a,dt,small{{color:#89f4d5}}a{{display:inline-block;min-height:44px}}
a:focus-visible{{outline:3px solid #ffcb75}}h1{{font:400 clamp(2rem,6vw,3.8rem)/1.1 Georgia;margin:1rem 0}}
dl{{background:#112337;border:1px solid #344e69;border-radius:1rem;padding:1.3rem}}
dt{{font-size:.9rem}}dd{{margin:.3rem 0 1rem;font:1rem/1.5 monospace}}dd:first-of-type{{font-size:2rem}}
time{{color:#ffd48b}}footer{{color:#b7c8df}}
</style><main><header>Ω &nbsp; SOVEREIGN NODE <a href="./{url}">{other}</a></header>
<small>v3.3.3 ∞ · TEST · {t('NO MONETARY VALUE','SANS VALEUR MONÉTAIRE')}</small>
<h1>{title}</h1><p>{note}</p><time>{when(state['updated'])}</time><p>{alert}</p>
<dl>{''.join(rows)}</dl><footer>{t('Local verification only. Validator admission is separate.',
'Vérification locale uniquement. L’admission des validateurs est distincte.')}</footer></main></html>'''
