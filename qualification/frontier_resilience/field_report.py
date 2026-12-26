"""Standalone bilingual rendering for a checked field.plan result."""

from html import escape

from .field import clock


_PUBLIC_CSV = '3b1f382c0c24784c7f1c53b56696145b6838674997bbf786bbad84f4c582fe4c'
_DEMO_REQUEST = '3a615692bf68f57758729f7b1b302b85c06ecdeb4aa633ec8c8e51c9a574bfcc'
_STYLE = """
*{box-sizing:border-box}
body{margin:0;background:#e9eff1;color:#132f40;font:16px/1.42 system-ui,sans-serif;font-variant-numeric:tabular-nums}
nav,article{max-width:980px;margin:auto}
nav{display:flex;justify-content:flex-end;gap:1.4rem;padding:14px 20px}
a{color:#005d59;text-underline-offset:4px}
article{padding:38px 48px;background:white;margin-bottom:28px;border-top:6px solid #00786f}
header,.hero,.pair,.readings{display:flex;gap:12px;align-items:center;justify-content:space-between}
header{font-size:.86em;letter-spacing:.08em;color:#486171}
header b{color:#006761;letter-spacing:.14em}
.hero{margin:24px 0 16px}
h1,h2,p,figure{margin:0}
h1{font-size:1.28em;font-weight:550}
h1 strong{font-size:2.1em;display:block;letter-spacing:-.04em;line-height:1.22}
h2{font-size:1.05em;line-height:1.2;margin:22px 0 8px}
.gain{text-align:right;color:#00675f;font-size:.91em}
.gain b{display:block;font-size:2.35em;line-height:1.1;white-space:nowrap}
.pair>div{flex:1;border-left:4px solid #00786f;padding:7px 12px;background:#eff8f6}
.pair>div:first-child{border-color:#a54414;background:#fdf4ec}
.pair span{display:block;font-size:.9em}
.small,footer,summary{font-size:.83em;color:#435c6a}
.small{margin:7px 0}
svg{width:100%;height:auto;display:block}
svg text{font:14px system-ui,sans-serif;fill:#395666}
summary{cursor:pointer}
details[open]{margin:8px 0}
details>div{max-height:240px;overflow:auto}
table{width:100%;border-collapse:collapse;table-layout:fixed;text-align:right;font-size:.9em}
th,td{border-bottom:1px solid #d9e2e5;padding:6px 5px;overflow-wrap:anywhere}
th:first-child{text-align:left}
thead th{font-size:.9em;color:#415b6c}
tbody th{font-weight:550}
tbody td:last-child{font-weight:650}
.up{color:#00675f}.down{color:#a54414}
.missed{font-style:italic;color:#5b6970;font-size:.91em}
.readings{border-block:1px solid #cad7dc;padding:10px 0;margin:17px 0 10px;font-size:.86em}
.readings span{flex:1}.readings b{display:block;font-size:1.3em}
footer{margin-top:15px;border-top:1px solid #cad7dc;padding-top:9px}
code{font-size:.9em;overflow-wrap:anywhere}
footer div{display:grid;grid-template-columns:7em 1fr;gap:8px;margin:3px 0}
@media(max-width:650px){
 body{font-size:14px}article{padding:22px 14px}.hero{align-items:flex-start;flex-direction:column}
 .gain{text-align:left}.gain b{display:inline;font-size:1.35em;margin-right:7px}
 .pair,.readings{align-items:stretch;gap:7px}.pair>div{padding:6px}
 header{letter-spacing:0}h1 strong{font-size:1.7em}
 th,td{font-size:.94em;padding:6px 2px}svg text{font-size:21px}svg{min-width:540px}
 figure{overflow-x:auto}footer div{display:block}code{display:block}
}
@page{size:A4;margin:12mm 13mm}
@media print{
 body{font:10pt/1.28 Arial,sans-serif;background:white;print-color-adjust:exact}
 nav,details{display:none}article{padding:10px 0 0;margin:0;border-width:4px}
 article+article{break-before:page}.hero{margin:14px 0 10px}
 .pair>div{padding:6px 9px}h2{margin:14px 0 6px;break-after:avoid}
 th,td{padding:4px}tr,figure,footer,.readings,.pair{break-inside:avoid}
 .readings{padding:8px 0;margin:12px 0 8px}footer{margin-top:10px}
 footer div{margin:2px 0}code{font-size:8pt}
}
"""


def _number(value):
    if type(value) is not int or not 0 <= value <= 100000:
        raise ValueError('invalid numeric report field')
    return value


def _span(item):
    return clock(_number(item['start'])) + '–' + clock(_number(item['end']))


def _check(r):
    if r['schema'] != 'sovereign.frontier-resilience.field.v1':
        raise ValueError('expected a checked field plan')
    a, b = (_number(r['window'][key]) for key in ('ready', 'deadline'))
    m = _number(r['minutes'])
    values = [_number(v) for v in r['scores_by_start_from_ready']]
    base = _number(r['without_maintenance']['score'])
    if not (0 < m <= b - a <= b <= 1440 and len(values) == b - a - m + 1
            and len(values) == r['valid_start_count'] and max(values) <= base):
        raise ValueError('inconsistent maintenance bounds or scores')
    for plan in (r['proposed'], r['recommended']):
        start = _number(plan['start'])
        if (not a <= start <= b - m or _number(plan['end']) != start + m
                or _number(plan['score']) != values[start - a] or _number(plan['loss']) != base - plan['score']):
            raise ValueError('schedule does not match its score curve')
    t = r['proposed']['start']
    best = min(range(a, b - m + 1), key=lambda k: (-values[k - a], abs(k - t), k))
    if best != r['recommended']['start'] or _number(r['points_recovered']) != max(values) - values[t - a]:
        raise ValueError('recommendation differs from the curve')
    return [base - v for v in values]


def _chart(r, losses, fr):
    """Exact step path, with an accessible table of loss runs for each local minute."""
    a = r['window']['ready']
    last = len(losses) - 1
    top = max(1, max(losses))
    title = ('Points perdus selon le début de l’entretien' if fr else 'Points lost by maintenance start')
    x = lambda i: 445 if not last else round(58 + i * 774 / last, 3)
    y = lambda v: round(139 - 115 * v / top, 3)
    svg = [f'<figure><svg role="img" aria-label="{title}" viewBox="0 0 890 178"><title>{title}</title>']
    for v in sorted({0, top // 2, top}):
        svg.append(f'<path d="M58 {y(v)}H832" stroke="#bacbd1" fill="none"/>'
                   f'<text x="48" y="{y(v)+5}" text-anchor="end">{v}</text>')
    for i in sorted({round(last * j / 5) for j in range(6)}):
        svg.append(f'<text x="{x(i)}" y="166" text-anchor="middle">{clock(a + i)}</text>')
    changes = [0] + [i for i in range(1, last + 1) if losses[i] != losses[i - 1]]
    path = f'M{x(0)} {y(losses[0])}' + ''.join(f'H{x(i)}V{y(losses[i])}' for i in changes[1:]) + f'H{x(last)}'
    svg.append(f'<path d="{path}V139H{x(0)}Z" fill="#e6eff7"/>'
               f'<path d="{path}" stroke="#245581" stroke-width="2.6" fill="none"/>')
    for key, color, radius in [('proposed', '#a54414', 8), ('recommended', '#00786f', 5)]:
        i = r[key]['start'] - a
        svg.append(f'<path d="M{x(i)} 12V139" stroke="{color}" stroke-dasharray="4 4"/>'
                   f'<circle cx="{x(i)}" cy="{y(losses[i])}" r="{radius}" fill="{color}" stroke="white"/>')
    summary = 'Voir les valeurs exactes par plage de départ' if fr else 'Inspect exact values by start time'
    header = ('Première minute', 'Dernière minute', 'Perte (pts)') if fr else ('First minute', 'Last minute', 'Loss (pts)')
    svg.append(f'</svg></figure><details><summary>{summary}</summary><div><table><thead><tr>'
               + ''.join(f'<th>{h}</th>' for h in header) + '</tr></thead><tbody>')
    for i, j in zip(changes, changes[1:] + [last + 1], strict=True):
        svg.append(f'<tr><th>{clock(a + i)}</th><td>{clock(a + j - 1)}</td><td>{losses[i]}</td></tr>')
    return f'<h2>{title}</h2>' + ''.join(svg) + '</tbody></table></div></details>'


def _table(r, fr):
    old, new = r['proposed'], r['recommended']
    before, after = ({j['id']: j for j in p['jobs']} for p in (old, new))
    missing = '<span class="missed">' + ('Écartée' if fr else 'Declined') + '</span>'
    headings = (('Tâche', 'Proposition', 'Choix retenu', 'Marge min.', 'Écart (pts)') if fr
                else ('Job', 'Proposed', 'Recommended', 'Min. margin', 'Change (pts)'))
    rows = []
    for key in [*after, *new['declined']]:
        prior, selected = before.get(key), after.get(key)
        delta = _number((selected or {}).get('points', 0)) - _number((prior or {}).get('points', 0))
        tone = 'up' if delta > 0 else 'down' if delta < 0 else ''
        margin = str(_number(selected['min_margin_watts'])) + ' W' if selected else '—'
        rows.append(f'<tr><th scope="row">{escape(key)}</th><td>{_span(prior) if prior else missing}</td>'
                    f'<td>{_span(selected) if selected else missing}</td><td>{margin}</td>'
                    f'<td class="{tone}">{delta:+d}</td></tr>')
    return ('<table><thead><tr>' + ''.join(f'<th scope="col">{h}</th>' for h in headings)
            + '</tr></thead><tbody>' + ''.join(rows) + '</tbody></table>')


def _page(r, losses, fr):
    def tr(en, french):
        return french if fr else en

    language = tr('en', 'fr')
    old, new = r['proposed'], r['recommended']
    base = r['without_maintenance']['score']
    gain = r['points_recovered']
    action = tr('Move maintenance to', 'Décaler l’entretien à') if gain else tr('Keep maintenance at', 'Maintenir l’entretien à')
    if not base:
        action = tr('No job fits, proposal unchanged', 'Aucune tâche admissible, proposition inchangée')
    boxes = []
    for name, plan in ((tr('Proposed', 'Proposition'), old), (tr('Recommended', 'Choix retenu'), new)):
        boxes.append(f'<div><b>{name} · {_span(plan)}</b><span>{plan["score"]} / {base} pts · '
                     f'{tr("Loss", "Perte")} {plan["loss"]} pts</span></div>')
    source = tr('Local CSV. Measurement provenance is unverified.', 'CSV local. Provenance des mesures non vérifiée.')
    if r['csv_sha256'] == _PUBLIC_CSV:
        source = 'UCI · Georges Hebrail &amp; Alice Berard · DOI 10.24432/C58K54 · CC BY 4.0 · kW → W.'
    if r['request_sha256'] == _DEMO_REQUEST:
        source += tr(' Illustrative jobs, weights and cap.', ' Tâches, pondérations et plafond fictifs.')
    receipts = ''.join(f'<div><span>{label}</span><code>{escape(r[key + "_sha256"])}</code></div>'
                       for key, label in [('csv', 'CSV'), ('request', tr('Request', 'Demande')), ('index', 'Index')])
    return f"""
<article id="{language}" lang="{language}">
<header><b>FRONTIER Ω</b><span>{tr('OFFLINE TEST', 'TEST HORS LIGNE')} · {escape(r['date'])}</span></header>
<div class="hero"><h1>{action}<strong>{_span(new)}</strong></h1>
<div class="gain"><b>+{gain} pts</b>{tr('over the proposal', 'par rapport à la proposition')}</div></div>
<div class="pair">{''.join(boxes)}</div>
<p class="small">{r['minutes']} min · {len(losses)} {tr('possible starts, local time', 'débuts possibles, heure locale')} ·
{base} {tr('priority points attainable without maintenance', 'points de priorité possibles sans entretien')}.</p>
{_chart(r, losses, fr)}
<h2>{tr('Job schedules', 'Horaires des tâches')}</h2>
{_table(r, fr)}
<p class="small">{tr('The margin is the smallest spare capacity during each recommended job. Ties favor the closest start to the proposal, then the earliest.',
'La marge est la puissance minimale restante pendant chaque tâche retenue. En cas d’égalité, le début le plus proche de la proposition est retenu, puis le plus tôt.')}</p>
<div class="readings">
<span><b>{_number(r['import_limit_watts'])} W</b>{tr('Modeled import cap', 'Plafond simulé')}</span>
<span><b>{_number(r['observed_minutes_over_limit'])} min</b>{tr('Over cap before jobs', 'Déjà au-dessus du plafond')}</span>
<span><b>{_number(r['unknown_minutes'])} min</b>{tr('Unknown readings', 'Mesures manquantes')}</span></div>
<p class="small">{tr('Jobs are rescheduled in queue order for each start. Missing readings block work. These historical scores give no forecast, operating authority or financial valuation.',
'Pour chaque début, le calcul conserve l’ordre des tâches et exclut les minutes sans mesure. Ces scores historiques ne constituent ni prévision, ni autorisation d’exploitation, ni évaluation financière.')}</p>
<footer>{source}<br><b>{tr('Input fingerprints', 'Empreintes des entrées')} · SHA-256</b>{receipts}</footer>
</article>"""


def render(result):
    """Return a static UTF-8 document. Escape every input-derived label."""
    losses = _check(result)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FRONTIER Ω · Maintenance / Entretien</title><style>{_STYLE}</style></head>
<body><nav><a href="#en">English</a><a lang="fr" href="#fr">Français</a></nav><main>
{_page(result, losses, False)}{_page(result, losses, True)}
</main></body></html>"""
