"""Rebuild the archived four-page English and French TEST report, offline.

With Python 3.12 and reportlab==4.4.10, run this in the checkout or kit root.

    python3 -B -m qualification.frontier_resilience.desk.report NEW.pdf

Use a new file in an existing directory. The standard ReportLab wheel contains
both Vera fonts. Leave SOURCE_DATE_EPOCH unset for the reference PDF bytes.
The report verifies receipts and recalculates aggregates, without re-timing the
methods. See trial.py for a fresh measurement and the guide for limitations.
"""

from argparse import ArgumentParser, RawDescriptionHelpFormatter
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
import re
from statistics import median


HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parents[2] / 'evidence' / 'frontier-resilience' / 'desk'
SUMMARY_SHA256 = 'bbd644cdecacaa29370ee04024a6fd6b4e179da609cba7e7a65795f9ae753cec'
PDF_SHA256 = '6248f3392d2a0732af6dd1ce6d45bbe8c257d25abc57b9cfe0435814286ba07d'
FAMILIES = {
    'render': ('Rendering', 'Rendu'), 'train': ('Training', 'Entraînement'),
    'backup': ('Backup', 'Sauvegarde'), 'build': ('Build', 'Compilation'),
    'index': ('Indexing', 'Indexation'), 'inference': ('Inference', 'Inférence'),
}


def _read(path, expected):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f'archived receipt mismatch for {path.name}')
    return data


def _check(row, watts):
    """Check each placement, its points, energy and spare watts in the archived example."""
    request, result, metrics = row['request'], row['result'], row['metrics']
    queue = request['queue']
    cap = queue['import_limit_watts']
    jobs = {j['id']: (j, p) for j, p in zip(queue['jobs'], request['points'], strict=True)}
    for scenario in ('proposed', 'recommended', 'without_maintenance'):
        plan = result[scenario]
        if [j['id'] for j in plan['jobs']] != [j['id'] for j in plan['initial_jobs']]:
            raise ValueError('headroom search changed admissions')
        for phase in ('initial_jobs', 'jobs'):
            pending = iter(jobs)
            end = points = energy = peak = 0
            for rec in plan[phase]:
                job, value = jobs[rec['id']]
                a, b = rec['start'], rec['end']
                if (rec['id'] not in pending or a < max(end, job['ready'])
                        or b > job['deadline'] or b - a != job['duration']
                        or (plan['start'] is not None and a < plan['end'] and b > plan['start'])):
                    raise ValueError('infeasible archived job placement')
                peak = max(peak, max(watts[a:b]) + job['load_watts'])
                points += value
                energy += (b - a) * job['load_watts']
                end = b
            if points != plan['score'] or peak + request['reserve_watts'] > cap:
                raise ValueError('inconsistent priority or reserve')
            if phase == 'jobs':
                if peak != plan['peak_watts']:
                    raise ValueError('peak mismatch')
                if scenario != 'without_maintenance':
                    key = 'energy_wmin' if scenario == 'recommended' else 'proposed_wmin'
                    if energy != metrics[key]:
                        raise ValueError('modeled task energy mismatch')
            if scenario == 'recommended':
                key = 'initial_margin' if phase == 'initial_jobs' else 'final_margin'
                if cap - peak != metrics[key]:
                    raise ValueError('spare capacity mismatch')

    plan = result['recommended']
    curve = result['scores_by_start_from_ready']
    ready = request['window']['ready']
    start = min(range(ready, ready + len(curve)),
                key=lambda t: (-curve[t - ready], abs(t - request['proposed_start']), t))
    delay = max([0] + [b['start'] - a['start']
                       for a, b in zip(plan['initial_jobs'], plan['jobs'], strict=True)])
    if (start != plan['start'] or max(curve) != plan['score'] or delay != metrics['delay_minutes']
            or sum(w > cap for w in watts) != metrics['background_over_cap']):
        raise ValueError('inconsistent selected start or timing')
    comparisons = {
        'proposed_gain': result['proposed']['score'],
        'locked_gain': curve[metrics['nominal_start'] - ready],
        'additional_points': metrics['nominal_exposed'],
    }
    for name, score in comparisons.items():
        if plan['score'] - score != metrics[name] or metrics[name] < 0:
            raise ValueError(f'inconsistent comparison for {name}')


def evidence():
    """Use the specific archived run. A refreshed benchmark has a different identity."""
    summary = json.loads(_read(EVIDENCE / 'summary.json', SUMMARY_SHA256))
    archived = {name: _read(HERE / name, expected) for name, expected in summary['source'].items()}
    sources = json.loads(archived['inputs/sources.json'])
    samples = {}
    for name, source in sources.items():
        raw = _read(HERE / 'inputs' / f'{name}.csv', source['csv_sha256'])
        samples[name] = [int(r['watts']) for r in csv.DictReader(StringIO(raw.decode('ascii')))]
    runs = json.loads(_read(EVIDENCE / 'decisions.json', summary['files']['decisions.json']))
    timings = json.loads(_read(EVIDENCE / 'timings.json', summary['files']['timings.json']))
    if not len(runs) == len(timings) == summary['outcomes'] == 24:
        raise ValueError('expected 24 scenarios')
    for row in runs:
        _check(row, samples[row['source']])
    for name, pair in summary['median_ns'].items():
        values = [v for record in timings for v in record[name]]
        if len(values) != 168 or [int(median(col)) for col in zip(*values, strict=True)] != pair:
            raise ValueError(f'median mismatch for {name}')
    return summary, sources, runs


def _clock(t):
    return f'{t // 60:02}:{t % 60:02}'


def _selection(row):
    m = row['metrics']
    return m['proposed_gain'], m['final_margin'] - m['initial_margin']


def render():
    """Render in memory with fixed metadata and no zlib-dependent streams."""
    from reportlab import __file__ as reportlab_file
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen.canvas import Canvas

    summary, sources, runs = evidence()
    fonts = Path(reportlab_file).resolve().parent / 'fonts'
    for alias, name in [('regular', 'Vera.ttf'), ('bold', 'VeraBd.ttf')]:
        pdfmetrics.registerFont(TTFont(alias, str(fonts / name)))
    stream = BytesIO()
    canvas = Canvas(stream, pagesize=A4, invariant=1, pageCompression=0)
    canvas.setTitle('FRONTIER Ω | Operations TEST · Planification des arrêts')
    canvas.setAuthor('MONTREAL.AI')
    canvas.setSubject('SOVEREIGN Ω | Retrospective analysis of hypothetical queues on two historical household days')

    width, height = A4
    left, right = 37, width - 37
    ink, muted, rule = '#102C40', '#446074', '#CEDAE1'
    teal, blue, rust = '#00685D', '#164F80', '#AD4218'

    def text(x, y, value, size=10, bold=False, color=ink, align='left', limit=None, link=None):
        value = str(value)
        font = 'bold' if bold else 'regular'
        length = pdfmetrics.stringWidth(value, font, size)
        if limit and length > limit:
            size *= limit / length
            length = limit
        x -= length * {'right': 1, 'center': .5, 'left': 0}[align]
        if size < 7.4 or x < 5 or x + length > width - 5:
            raise ValueError(f'label outside layout bounds for {value}')
        canvas.setFillColor(HexColor(color))
        canvas.setFont(font, size)
        canvas.drawString(x, height - y, value)
        if link:
            canvas.linkURL(link, (x, height - y - 2, x + length, height - y + size), thickness=0)

    def line(x, y, x2, y2, color=rule, weight=.7):
        canvas.setStrokeColor(HexColor(color))
        canvas.setLineWidth(weight)
        canvas.line(x, height - y, x2, height - y2)

    def box(x, y, w, h, color):
        canvas.setFillColor(HexColor(color))
        canvas.rect(x, height - y - h, w, h, stroke=0, fill=1)

    def paragraph(y, end, body, size=9.1, lead=12, inset=0):
        words = re.sub(r'(?<=\d) (?=(?:W|kWh|min|s|Mio|MiB|points|jobs|tâches|cas|cases)\b)',
                       '\u00a0', body).split(' ')
        row = ''
        for word in words:
            joined = (row + ' ' + word).strip()
            if pdfmetrics.stringWidth(joined, 'regular', size) > right - left - 2 * inset:
                text(left + inset, y, row, size, color=muted)
                y += lead
                row = word
            else:
                row = joined
        if y >= end:
            raise ValueError(f'paragraph extends beyond page region at {end}')
        text(left + inset, y, row, size, color=muted)

    def tr(english, french):
        return french if fr else english

    def number(n):
        return f'{n:,}'.replace(',', tr(',', ' '))

    def dec(n, places=2):
        return f'{n:.{places}f}'.replace('.', tr('.', ','))

    def header(section):
        lang = tr('EN', 'FR')
        page = section + (2 if fr else 0)
        label = tr('Study results', 'Résultats') if section == 1 else tr('Case detail', 'Cas détaillé')
        canvas.bookmarkPage(f'decision{page}')
        canvas.addOutlineEntry(f'{lang} · {label}', f'decision{page}')
        text(left, 39, 'FRONTIER Ω', 14, True, teal)
        line(151, 27, 151, 41, rule, 1.2)
        text(163, 38, tr('OPERATIONS   /   OFFLINE TEST', 'OPÉRATIONS   /   TEST HORS LIGNE'), 8.6, True, muted)
        text(right, 38, label.upper(), 8.5, True, muted, 'right')
        line(left, 52, right, 52, ink, 1.05)
        line(left, 751, right, 751)
        text(left, 766, tr('Data', 'Sources'), 8.3, True, teal)
        text(left + 47, 766, 'Open Power System Data / CoSSMic · Konstanz · 2016-05-03 · 15 min · CC BY 4.0',
             8.1, color=muted, link=sources['opsd']['source'])
        text(left + 47, 779, 'UK Power Networks / Low Carbon London · 2012-10-13 · 30 min · CC BY',
             8.1, color=muted, link=sources['london']['source'])
        text(left, 802, 'MONTREAL.AI    /    SOVEREIGN Ω', 8.5, True)
        digest = summary['files']['decisions.json']
        text(230, 802, tr('DECISIONS', 'DÉCISIONS') + '    SHA-256  ' + digest[:16], 7.8, color=muted)
        text(right, 802, f'{lang}    0{page} / 04', 8.8, True, muted, 'right')

    def heading(y, value, size=13.3):
        text(left, y, value, size, True, limit=right - left)

    def trio(y, items):
        box(left, y, right - left, 63, '#0A2437')
        gap = (right - left) / 3
        for i, (label, big, small) in enumerate(items):
            x = left + i * gap + 12
            if i:
                line(x - 12, y + 11, x - 12, y + 51, '#476072')
            text(x, y + 15, label, 8.3, True, '#92DCD0', limit=gap - 19)
            text(x, y + 36, big, 16.6, True, '#FFFFFF', limit=gap - 20)
            text(x, y + 52, small, 8.5, color='#DEE9EF', limit=gap - 20)

    def table(headers, rows, xs, widths, top, step, selected=None):
        for i, label in enumerate(headers):
            text(xs[i], top, label, 8, True, muted, 'right' if i else 'left', widths[i])
        line(left, top + 7, right, top + 7, ink)
        for j, row in enumerate(rows):
            active = j == selected
            y = top + 7 + step * j
            if active:
                box(left, y, right - left, step, '#DDF4EE')
            for i, value in enumerate(row):
                text(xs[i], y + step / 2 + 3, value, 9.4, active, teal if active else ink,
                     'right' if i else 'left', widths[i])
            line(left, y + step, right, y + step, rule, .6)

    def overview():
        def hits(key):
            return sum(row['metrics'][key] > 0 for row in runs)

        def total(key):
            return sum(row['metrics'][key] for row in runs)

        header(1)
        wins = hits('proposed_gain')
        score = sum(row['result']['recommended']['score'] for row in runs)
        proposed = score - total('proposed_gain')
        locked = score - total('locked_gain')
        exposed = total('nominal_exposed')
        heading(89, tr(f'A better outage time in {wins} of {len(runs)} cases',
                       f'Un meilleur créneau dans {wins} cas sur {len(runs)}'), 24)
        paragraph(108, 137, tr(
            'The planner moved maintenance while keeping a power reserve. Each synthetic queue shared one '
            'machine. Jobs could be skipped, but their order and deadlines had to be respected.',
            'Le planificateur déplace un arrêt en conservant une réserve de puissance. Pour chaque file fictive '
            'sur une seule machine, il peut écarter des tâches, mais doit respecter leur ordre et leurs échéances.'
        ), 10.2, 13.5)
        trio(149, [
            (tr('PROPOSED TIME', 'HEURE PROPOSÉE'), number(proposed) + ' pts',
             tr('Jobs replanned with reserve', 'Tâches revues avec réserve')),
            (tr('SELECTED TIME', 'HEURE RETENUE'), number(score) + ' pts',
             tr('Same reserve and inputs', 'Même réserve et mêmes données')),
            (tr('PRIORITY GAIN', 'GAIN DE PRIORITÉ'), '+' + number(score - proposed) + ' pts',
             tr('Across all 24 queues', 'Total des 24 files')),
        ])
        heading(238, tr('How much does the choice of baseline matter?', 'Quel gain selon le scénario de référence ?'))
        text(left, 255, tr(
            'Totals are in priority points. The right column shows points gained and cases improved. '
            'Points have no cash value.',
            'À droite, gain total en points de priorité et nombre de cas améliorés. Ces points n’ont aucune valeur monétaire.'
        ), 9.1, color=muted, limit=right - left)
        comparisons = [
            (tr('Fixed jobs under extra load', 'Tâches fixes, charge accrue'), exposed, 'additional_points'),
            (tr('Original start, jobs replanned', 'Heure initiale, tâches revues'), locked, 'locked_gain'),
            (tr('Proposed start, jobs replanned', 'Heure proposée, tâches revues'), proposed, 'proposed_gain'),
            (tr('Start and jobs replanned', 'Heure et tâches revues'), score, None),
        ]
        for i, (label, points, key) in enumerate(comparisons):
            y = 275 + i * 19
            text(left, y, label, 9, not key, ink if key else teal, limit=174)
            box(218, y - 7.5, 185, 7.5, '#EBEFF2')
            box(218, y - 7.5, 185 * points / score, 7.5, blue if key else teal)
            text(450, y, number(points), 9.4, True, ink, 'right')
            gain = tr('Selected', 'Choix retenu')
            if key:
                count = hits(key)
                gain = tr(f'+{score - points} in {count} cases', f'+{score - points} sur {count} cas')
            text(right, y, gain, 8.8, not key, muted if key else teal, 'right', 97)
        paragraph(352, 397, tr(
            'The first two rows start from the best plan without a reserve. Row one adds that reserve as extra demand '
            'and drops any job that no longer fits. Row two keeps only the original outage time. Rows three and four '
            'compare the proposed and optimized times under the same reserve.',
            'Les deux premiers scénarios partent du meilleur horaire sans réserve. Le premier ajoute la réserve à la '
            'demande et écarte toute tâche devenue impossible. Le deuxième fixe uniquement l’heure de cet arrêt. '
            'Les deux derniers comparent la proposition au choix optimisé avec la même réserve.'
        ))
        heading(411, tr('Gain over the proposal, including ties', 'Gain par rapport à la proposition, égalités comprises'))
        fields = [tr('QUEUE', 'FILE'), 'KONSTANZ  1', 'KONSTANZ  2', tr('LONDON  1', 'LONDRES  1'),
                  tr('LONDON  2', 'LONDRES  2'), 'TOTAL (PTS)']
        groups = [(src, k) for src in ('opsd', 'london') for k in dict.fromkeys(r['seed'] for r in runs)]
        gains = {(r['name'], r['source'], r['seed']): r['metrics']['proposed_gain'] for r in runs}
        rows = []
        for name, terms in FAMILIES.items():
            values = [gains[name, src, seed] for src, seed in groups]
            rows.append([tr(*terms), *values, sum(values)])
        table(fields, rows, [left + 5, 207, 290, 372, 458, right - 5], [82, 76, 76, 75, 74, 80], 431, 17.5)
        increases = [_selection(row)[1] for row in runs]
        count = sum(v > 0 for v in increases)
        high = max(increases)
        delay = max(row['metrics']['delay_minutes'] for row in runs)
        before = dec(total('proposed_wmin') / 60000)
        after = dec(total('energy_wmin') / 60000)
        paragraph(560, 597, tr(
            f'1 and 2 mark two queue draws per day. Modeled job energy rose from {before} to {after} kWh in total. '
            f'A final pass kept the jobs and outage fixed. Retiming jobs raised minimum spare power in {count} cases '
            f'by up to {high} W. A job started as much as {delay} min later.',
            f'Les colonnes 1 et 2 indiquent deux tirages par jour. L’énergie simulée des tâches passe de {before} à '
            f'{after} kWh au total. À tâches et arrêt inchangés, un dernier ajustement augmente la marge minimale dans '
            f'{count} cas. Le gain atteint {high} W et le retard au démarrage atteint {delay} min.'
        ))
        heading(611, tr('Time to compute a decision', 'Durée du calcul d’une décision'))
        labels = ['JS / Node', tr('Python · sparse', 'Python · creux'), 'Python · dense',
                  tr('Packed · AI design', 'Compact · IA')]
        rows = []
        for j, label in enumerate([tr('Elapsed time', 'Temps écoulé'), tr('Process CPU', 'Temps processeur')]):
            values = [summary['median_ns'][k][j] for k in ('browser_js', 'sparse', 'dense', 'packed')]
            rows.append([label, *[dec(ns / 1e6) + ' ms' for ns in values]])
        table([tr('MEDIAN', 'MÉDIANE'), *labels], rows, [left + 4, 228, 337, 445, right - 4],
              [99, 88, 96, 97, 93], 632, 17)
        py, node = summary['python'], summary['node']
        machine = summary['platform'] + ' ' + summary['machine']
        wall = dec(summary['wall_cpu_ns'][0] / 1e9, 1)
        node_mem = dec(summary['node_rss_kib'] / 1024, 1)
        py_mem = dec(summary['python_rss_kib'] / 1024, 1)
        paragraph(691, 740, tr(
            f'JavaScript and the three Python methods agreed on all 24 decisions. Each ran 168 times on one {machine} '
            'host. The medians cover parsing, planning and serialization, excluding startup, file access, display and '
            f'independent checks. Node {node} peaked at {node_mem} MiB and Python {py} at {py_mem} MiB. The trial '
            f'took {wall} s. We did not measure electricity or labor costs.',
            'Les 24 décisions concordent entre JavaScript et les trois méthodes Python. Chaque méthode a été exécutée '
            f'168 fois sur le même hôte {machine}. Les médianes incluent le décodage, le calcul et l’encodage, hors '
            f'démarrage, fichiers, affichage et contrôles indépendants. La mémoire résidente a atteint {node_mem} Mio '
            f'avec Node {node} et {py_mem} Mio avec Python {py}. L’essai a duré {wall} s. Coûts d’électricité et de '
            'main-d’œuvre non mesurés.'
        ), 9, 11.5)
        canvas.showPage()

    def chart(request, result):
        scores = result['scores_by_start_from_ready']
        start = request['window']['ready']
        end = start + len(scores) - 1
        low, high = min(scores), max(scores)

        def x(t):
            return 73 + (right - 91) * (t - start) / (end - start)

        def y(score):
            return 352 - 74 * (score - low) / (high - low)

        for tick in sorted({round(low + (high - low) * k / 4) for k in range(5)}):
            line(x(start), y(tick), x(end), y(tick))
            text(64, y(tick) + 2, tick, 8.5, color=muted, align='right')
        for t in [round(start + i * (end - start) / 6) for i in range(7)]:
            line(x(t), 354, x(t), 357, muted)
            text(x(t), 368, _clock(t), 8.1, color=muted, align='center')
        path = canvas.beginPath()
        path.moveTo(x(start), height - y(scores[0]))
        for i, value in enumerate(scores[1:], 1):
            if value != scores[i - 1]:
                path.lineTo(x(start + i), height - y(scores[i - 1]))
                path.lineTo(x(start + i), height - y(value))
        path.lineTo(x(end), height - y(scores[-1]))
        canvas.setStrokeColor(HexColor(blue))
        canvas.setLineWidth(1.7)
        canvas.setLineJoin(1)
        canvas.drawPath(path)
        for name, color in [('proposed', rust), ('recommended', teal)]:
            t = result[name]['start']
            canvas.setDash([2.8, 2], 0)
            line(x(t), 264, x(t), 352, color, 1.05)
            canvas.setDash()
            canvas.setLineWidth(1.4)
            canvas.setStrokeColor(HexColor('#FFFFFF'))
            canvas.setFillColor(HexColor(color))
            canvas.circle(x(t), height - y(result[name]['score']), 4.3, stroke=1, fill=1)
            text(x(t), 260, _clock(t), 8.6, True, color, 'center')

    def detail():
        header(2)
        best = max(runs, key=_selection)
        request, result, m = best['request'], best['result'], best['metrics']
        rec, old = result['recommended'], result['proposed']
        cap = number(request['queue']['import_limit_watts'])
        reserve = request['reserve_watts']
        delta = rec['score'] - old['score']
        name = tr(*FAMILIES[best['name']])
        draw = 1 + list(dict.fromkeys(r['seed'] for r in runs)).index(best['seed'])
        heading(89, tr(f'Konstanz · {delta} points recovered', f'Konstanz · {delta} points récupérés'), 24)
        text(left, 109, tr(
            f'{name} queue, draw {draw}. Largest gain over the proposed time, with ties broken by the '
            'increase in minimum margin.',
            f'{name}, tirage {draw}. Gain maximal sur la proposition. En cas d’égalité, la hausse de la '
            'marge minimale départage les cas.'
        ), 9.5, color=muted, limit=right - left)
        date, count, minutes = request['date'], len(request['points']), request['minutes']
        text(left, 124, tr(
            f'{date}   /   {count} requested jobs   /   {cap} W limit   /   {reserve} W reserve   /   {minutes} min outage',
            f'{date}   /   {count} tâches demandées   /   plafond de {cap} W   /   réserve de {reserve} W   /   '
            f'arrêt de {minutes} min'
        ), 9.5, True, limit=right - left)

        def span(plan):
            return _clock(plan['start']) + ' – ' + _clock(plan['end'])

        def outcome(plan):
            return f"{plan['score']} points, {len(plan['jobs'])} " + tr('jobs', 'tâches')

        trio(140, [
            (tr('PROPOSAL', 'PROPOSITION'), span(old), outcome(old)),
            (tr('SELECTED', 'CHOIX RETENU'), span(rec), outcome(rec)),
            (tr('NO OUTAGE', 'SANS ARRÊT'), str(result['without_maintenance']['score']) + ' pts',
             tr('Same reserve', 'Même réserve')),
        ])
        heading(230, tr('Priority points by outage start', 'Points de priorité selon le début de l’arrêt'))
        text(right, 230, tr('LOCAL TIME', 'HEURE LOCALE'), 8.6, True, muted, 'right')
        chart(request, result)
        heading(399, tr('How a larger reserve changes the choice', 'Effet d’une réserve accrue sur le créneau'))
        rows = [[str(v['reserve_watts']) + ' W', _clock(v['start']), v['score'], v['score_at_selected_start']]
                for v in result['sensitivity']]
        selected = _clock(rec['start'])
        table(tr(['RESERVE', 'BEST START', 'BEST SCORE', f'POINTS AT {selected}'],
                 ['RÉSERVE', 'DÉBUT OPTIMAL', 'MEILLEUR SCORE', f'POINTS À {selected}']),
              rows, [left + 8, 251, 393, right - 7], [87, 102, 117, 130], 420, 19, 1)
        text(left, 502, tr(
            'Every row allows the jobs to be rescheduled. Equal scores favor the closest start to the proposal, '
            'then the earliest.',
            'Chaque ligne permet de réaffecter les tâches. À score égal, on préfère le début le plus proche de la '
            'proposition, puis le plus tôt.'
        ), 9.0, color=muted, limit=right - left)
        heading(531, tr('What the earlier outage makes possible', 'Ce que permet un arrêt plus tôt'))
        previous = {j['id'] for j in old['jobs']}
        added = [j for j in rec['jobs'] if j['id'] not in previous]
        if (best['source'] != 'opsd' or [j['id'] for j in added] != ['inference-20', 'inference-21']
                or len(rec['jobs']) != len(previous) + 2):
            raise ValueError('case narrative no longer applies')
        t1, t2 = [_clock(j['start']) for j in added]
        p1, p2 = request['points'][19:21]
        nominal = _clock(m['nominal_start'])
        locked = rec['score'] - m['locked_gain']
        lead = old['start'] - rec['start']
        before, after = [dec(m[key] / 60000, 3) for key in ('proposed_wmin', 'energy_wmin')]
        final, exposed = m['final_margin'], m['nominal_exposed']
        paragraph(551, 610, tr(
            f'Moving maintenance {lead} min earlier keeps all {len(previous)} jobs and adds job 20 at {t1} '
            f'({p1} points) and job 21 at {t2} ({p2} points). Modeled job energy rises from {before} to {after} kWh. '
            f'Spare power stays at least {final} W during jobs, just {final - reserve} W above the reserve. With that '
            f'reserve, keeping the original {nominal} start yields {locked} points after replanning, or {exposed} '
            'with the original schedule unchanged.',
            f'Avancer l’arrêt de {lead} min conserve les {len(previous)} tâches et ajoute la tâche 20 à {t1} '
            f'({p1} points) et la tâche 21 à {t2} ({p2} points). L’énergie simulée passe de {before} à {after} kWh. '
            f'La marge minimale pendant les tâches est de {final} W, soit {final - reserve} W de plus que la réserve. '
            f'Avec cette réserve et l’arrêt initial à {nominal}, le calcul donne {locked} points après réaffectation '
            f'des tâches et {exposed} sans réaffectation.'
        ), 9.6, 13)
        box(left, 619, right - left, 108, '#F1F5F7')
        text(left + 12, 639, tr('What two days can establish', 'Ce que montrent deux journées'), 10.8, True)
        over = max(r['metrics']['background_over_cap'] for r in runs)
        paragraph(657, 716, tr(
            'The readings cover two households on two dates. Each interval mean is held for 15 or 30 minutes. '
            'This masks shorter peaks. Konstanz measures grid imports and may include filled gaps. The 24 queues '
            f'are synthetic. Background alone exceeded some scenario limits for up to {over} minutes outside jobs. '
            'These results confer no operating authority and establish no forecast, savings or revenue.',
            'Les mesures couvrent deux ménages à deux dates. Chaque moyenne reste fixe pendant 15 ou 30 minutes, '
            'ce qui masque les pointes plus courtes. À Konstanz, les importations du réseau peuvent inclure des '
            'données interpolées. Les 24 files sont fictives. Dans certains cas, la charge seule dépasse le plafond '
            f'jusqu’à {over} minutes hors des tâches. Aucune prévision, autorisation, économie ou recette n’est établie.'
        ), 9.2, 12.5, 12)
        text(left, 740, tr('Frozen study', 'Protocole figé') + '    ' + summary['freeze'], 7.8, color=muted,
             link='https://github.com/MontrealAI/CRYPTOGENESIS/commit/' + summary['freeze'])
        canvas.showPage()

    for fr in (False, True):
        overview()
        detail()
    canvas.save()
    return stream.getvalue()


def main():
    parser = ArgumentParser(description=__doc__, formatter_class=RawDescriptionHelpFormatter)
    parser.add_argument('output', type=Path, help='new PDF file, never overwritten')
    args = parser.parse_args()
    try:
        data = render()
        digest = sha256(data).hexdigest()
        if digest != PDF_SHA256:
            raise ValueError('PDF differs from reference. Check ReportLab, fonts and SOURCE_DATE_EPOCH.')
        with args.output.open('xb') as output:
            output.write(data)
        print(f'{digest}  {args.output}')
    except (ImportError, OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
