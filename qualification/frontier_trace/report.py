"""Rebuild a bilingual eight-page report from the archived TEST decisions.

From the checkout root, with Python 3.12 and the standard reportlab==4.4.10
wheel including Vera fonts, leave SOURCE_DATE_EPOCH unset for invariant output.

    python3 -B -m qualification.frontier_trace.report NEW.pdf

Page footers identify the original canonical row array with its trailing LF,
or the separate pinned end-of-trace result. This checks arithmetic against the
archived rows. It does not rerun either experiment, establish cost savings or
authorize operations.
"""

from argparse import ArgumentParser, RawDescriptionHelpFormatter
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re

from cryptogenesis.research_storage import read_bounded


HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parents[1] / 'evidence' / 'frontier-trace'
TRANSFER_SHA256 = 'd1a6605c7c395254332ce5f71d835b38f43040df06ea64fc5950a88fa940c83d'
CAD = 3_600_000_000_000
METHODS = {
    'retained': ('Submission order', 'Ordre de dépôt'),
    'shortest': ('Shortest first', 'Tâches courtes'),
    'learned': ('Predicted yield', 'Rendement prévu'),
    'proposal': ('Fixed noon', 'Midi fixe'),
    'locked': ('Locked start', 'Heure imposée'),
    'frontier': ('Flexible start', 'Heure flexible'),
}
SITES = ('belgium', 'homeh')
INK, MUTED, RULE = '#102940', '#405C71', '#C9D9DF'
TEAL, RUST, BLUE = '#036555', '#A93C1F', '#28587F'
MINT, PEACH, FOG = '#DCF3EB', '#FFE9DC', '#EFF4F6'
WHITE = '#FFFFFF'


def _read():
    from .summary import _unique, summarize

    rows = json.loads(read_bounded(EVIDENCE / 'rows.json', 32 * 1024 * 1024), object_pairs_hook=_unique)
    archived = json.loads(read_bounded(EVIDENCE / 'summary.json', 2 * 1024 * 1024), object_pairs_hook=_unique)
    expected = summarize(rows)
    if json.dumps(archived, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError('archived summary differs from recomputed results')
    return expected


def _transfer():
    """Keep the seven later days separate and bind every displayed aggregate."""
    from .summary import _check, _cohort, _unique

    folder = EVIDENCE / 'transfer'
    raw = read_bounded(folder / 'result.json', 2 * 1024 * 1024)
    if sha256(raw).hexdigest() != TRANSFER_SHA256:
        raise ValueError('unexpected end-of-trace result')
    result = json.loads(raw, object_pairs_hook=_unique)
    if sha256(read_bounded(folder / 'seal.json', 2 * 1024 * 1024)).hexdigest() != result['seal_sha256']:
        raise ValueError('end-of-trace decision seal differs')
    days = range(154, 161)
    index = {}
    for row in result['rows']:
        _check(row)
        index[row['d'], row['method']] = row
    if len(index) != len(result['rows']) or set(index) != {(d, m) for d in days for m in METHODS}:
        raise ValueError('incomplete end-of-trace rows')
    group = _cohort(index, days)
    if any(group[key] != result[key] for key in ('methods', 'price_grid')):
        raise ValueError('end-of-trace summary differs from recomputation')
    return result


def _bridge(cohort):
    """Express the net difference in exact units of 1 / CAD dollars."""
    first, second = (cohort['methods'][k] for k in ('frontier', 'locked'))
    a, b = first['totals'], second['totals']
    clean = a['clean'] - b['clean']
    penalty_avoided = clean - (a['accepted'] - b['accepted'])
    work = clean * CAD
    penalty = penalty_avoided * (CAD // 5)
    energy = -(a['job_ws'] - b['job_ws']) * 15 * 10_000
    peak = (second['sum_daily_increments_w'] - first['sum_daily_increments_w']) * 50 * 36_000_000
    compute = second['wall_ns']['total'] - first['wall_ns']['total']
    net = first['after_compute'] - second['after_compute']
    if work + penalty + energy + peak + compute != net:
        raise ValueError('net decomposition does not balance')
    return work, penalty, energy, peak, compute, net


class _Pages:
    def __init__(self, canvas, fonts, color, size, result, french):
        self.canvas, self.fonts, self.color = canvas, fonts, color
        self.width, self.height = size
        self.left, self.right = 36, self.width - 36
        self.span = self.right - self.left
        self.fr = french
        self.result = result
        self.cohorts = [result['cohorts'][site] for site in SITES]
        self.names = [self.tr('Belgium', 'Belgique'), self.tr('Home H', 'Maison H')]

    def tr(self, en, fr):
        return fr if self.fr else en

    def number(self, amount, scale=1, digits=0, signed=False):
        x = Decimal(amount) / Decimal(scale)
        display = x.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
        if signed and amount and not display:
            # Keep a small difference's direction even below the last displayed digit.
            return ('+' if amount > 0 else '−') + '<' + self.number(1, 10 ** digits, digits)
        s = f'{abs(display):,.{digits}f}'
        if self.fr:
            s = s.replace(',', ' ').replace('.', ',')
        sign = '−' if display < 0 else '+' if signed and display > 0 else ''
        return sign + s

    def money(self, units, digits=2):
        return self.number(units, CAD, digits, True)

    def text(self, x, y, s, size=9.4, bold=False, color=INK, align='left', width=None, link=None):
        face = 'TraceBold' if bold else 'TraceRegular'
        s = str(s)
        n = self.fonts.stringWidth(s, face, size)
        if width and n > width:
            size *= width / n
            n = width
        x -= n * {'left': 0, 'center': .5, 'right': 1}[align]
        if size < 7.3 or x < 6 or x + n > self.width - 6:
            raise ValueError(f'label outside layout bounds for {s}')
        self.canvas.setFillColor(self.color(color))
        self.canvas.setFont(face, size)
        self.canvas.drawString(x, self.height - y, s)
        if link:
            self.canvas.linkURL(link, (x, self.height - y - 1, x + n, self.height - y + size), thickness=0)

    def paragraph(self, y, end, body, size=9.35, lead=12.8, inset=0):
        words = re.sub(r'(?<=\d) (?=(?:s|ms|min|W|kWh|CAD|points|jobs|tâches|cas|cases|jours|days)\b)',
                       '\u00a0', body).split(' ')
        row = ''
        for word in words:
            joined = (row + ' ' + word).strip()
            if self.fonts.stringWidth(joined, 'TraceRegular', size) > self.span - 2 * inset:
                self.text(self.left + inset, y, row, size, color=MUTED)
                y += lead
                row = word
            else:
                row = joined
        if y >= end:
            raise ValueError(f'paragraph exceeds region {end}')
        self.text(self.left + inset, y, row, size, color=MUTED)

    def box(self, x, y, width, height, fill):
        self.canvas.setFillColor(self.color(fill))
        self.canvas.rect(x, self.height - y - height, width, height, fill=1, stroke=0)

    def rule(self, y, color=RULE):
        self.box(self.left, y, self.span, .65, color)

    def heading(self, y, text):
        self.text(self.left, y, text, 13.1, True, width=self.span)

    def frame(self, i, topic, title, intro):
        lang = self.tr('EN', 'FR')
        page = i + 4 * self.fr
        ref = f'trace-{page}'
        self.canvas.bookmarkPage(ref)
        self.canvas.addOutlineEntry(f'{lang} · {topic}', ref)
        self.text(self.left, 36, 'FRONTIER Ω', 14, True, TEAL)
        self.text(177, 35, self.tr('JOB REPLAY   /   OFFLINE TEST', 'SIMULATION   /   TEST HORS LIGNE'),
                  8.2, True, MUTED)
        self.text(self.right, 35, topic.upper(), 8.2, True, MUTED, 'right', 175)
        self.rule(48, INK)
        self.text(self.left, 80, title, 23, True, width=self.span)
        self.paragraph(100, 129, intro, 9.9, 13.4)
        self.rule(755)
        self.text(self.left, 770, 'PM100 · Antici et al. (2023) / DOGES-BERT 20a727c', 7.8, color=MUTED,
                  link='https://doi.org/10.5281/zenodo.10127767')
        self.text(self.right, 770, self.tr('Data adapted under CC BY 4.0', 'Données adaptées sous CC BY 4.0'),
                  7.8, color=TEAL, align='right', link='https://creativecommons.org/licenses/by/4.0/')
        if i == 4:
            label = self.tr('Separate test', 'Essai distinct') + ' · WEEK.md / 6bca40a'
            self.text(self.left, 783, label, 7.8, color=MUTED,
                      link='https://github.com/MontrealAI/CRYPTOGENESIS/commit/6bca40ab52aace13f8a3e7ba78a3425cb4d044fa')
            receipt = self.tr('WEEK RESULT', 'RÉSULTAT HEBDO') + '   SHA-256  ' + TRANSFER_SHA256[:18]
        else:
            self.text(self.left, 783, 'UCI Appliances · L. Candanedo (2017)', 7.8, color=MUTED,
                      link='https://doi.org/10.24432/C5VC8G')
            receipt = self.tr('CANONICAL ROWS', 'LIGNES CANONIQUES') + '   SHA-256  ' + self.result['rows_sha256'][:18]
        self.text(self.right, 783, 'UMass Smart* · Home H / 2 · Barker et al. (2012)', 7.8, color=MUTED,
                  align='right', link='https://traces.cs.umass.edu/docs/traces/smartstar/')
        self.text(self.left, 807, 'MONTREAL.AI   /   SOVEREIGN Ω', 8.4, True)
        self.text(218, 807, receipt, 7.8, color=MUTED)
        self.text(self.right, 807, f'{lang}   0{page} / 08', 8.5, True, align='right')

    def table(self, top, headers, rows, first, step=19, selected=(), verdict=False):
        gap = (self.span - first) / (len(headers) - 1)
        for j, row in enumerate([headers, *rows]):
            y = top + j * step
            highlight = j - 1 in selected
            if highlight:
                self.box(self.left, y, self.span, step, FOG)
            self.rule(y + step, INK if j == 0 else RULE)
            for k, value in enumerate(row):
                x = self.left + first + k * gap - 5 if k else self.left + 5
                style = BLUE if highlight else MUTED if not j else INK
                if verdict and k and j == len(rows):
                    passed = self.cohorts[k - 1]['gate']
                    self.box(x - gap + 6, y + 1, gap - 1, step - 1, MINT if passed else PEACH)
                    style = TEAL if passed else RUST
                    highlight = True
                self.text(x, y + step / 2 + 3, value, 8.15 if j == 0 else 9.05,
                          highlight or not j, style, 'right' if k else 'left', (gap if k else first) - 9)

    def overview(self):
        tr, fmt = self.tr, self.number
        passed = self.result['gate']
        title = tr('The flexible plan passed both tests', 'L’horaire flexible satisfait aux deux tests') if passed else tr(
            'No general advantage demonstrated', 'Aucun avantage général démontré')
        if all(c['comparisons']['locked']['excess_s'] > 0 for c in self.cohorts):
            lead = tr('Flexible scheduling increased active time above 2,500 W in both groups. ',
                      'L’horaire flexible a accru le temps en activité au-dessus de 2 500 W dans les deux groupes. ')
        else:
            lead = tr('Can changing the maintenance hour improve a day of computing? ',
                      'Peut-on améliorer une journée de calcul en déplaçant l’entretien ? ')
        self.frame(1, tr('Decision', 'Décision'), title, lead + tr(
            'The 126 simulated shifts pair past supercomputer jobs with separate household meters. Prices are '
            'illustrative. No site ran these plans.',
            'Les 126 simulations combinent des tâches de supercalcul et des relevés résidentiels distincts. '
            'Les prix sont fictifs. Aucun site n’a exécuté ces plans.'
        ))
        half = self.span / 2
        self.box(self.left, 138, self.span, 75, INK)
        self.box(self.left + half, 149, .8, 53, '#466275')
        for i, c in enumerate(self.cohorts):
            x = self.left + half * i + 13
            label = (tr('PRIMARY', 'INITIAL') if not i else tr('TRANSFER', 'TRANSFERT'))
            item = c['comparisons']['locked']
            stop = item['shifted_days']
            self.text(x, 155, f"{label}   /   {self.names[i].upper()}   /   {c['days']} " + tr('DAYS', 'JOURS'),
                      8.5, True, '#94DCCE', width=half - 24)
            self.text(x, 181, self.money(item['after_compute']) + ' CAD', 19, True, WHITE, width=half - 24)
            self.text(x, 199, tr(f'Net difference · stop changed on {stop} days',
                                 f'Écart net · arrêt déplacé sur {stop} jours'),
                      8.75, color=WHITE, width=half - 24)
        self.paragraph(230, 267, tr(
            'The locked plan reselects jobs at the stop chosen by the submission-order rule. The flexible plan also '
            'considers noon and other optimized times. Both can decline all jobs and use 14 historical scenarios. '
            'Amounts above show flexible minus locked after planning costs.',
            'Le plan à heure imposée revoit les tâches à l’heure choisie selon l’ordre de dépôt. Le plan flexible '
            'examine aussi midi et d’autres heures optimisées. Tous deux peuvent tout refuser et évaluent 14 scénarios '
            'historiques. Ci-dessus, le net flexible moins le net à heure imposée, frais de calcul inclus.'
        ), 9.2, 12)
        self.heading(282, tr('Both groups must pass every criterion', 'Tous les critères sont requis dans chaque groupe'))
        conditions = [
            [tr('Net versus locked start > 0 CAD', 'Écart net sur l’heure imposée > 0 CAD')],
            [tr('Net versus best single rule > 0 CAD', 'Écart net sur la meilleure règle > 0 CAD')],
            [tr('Overload vs locked, extra seconds ≤ 0', 'Excès sur l’heure imposée, écart en s ≤ 0')],
            [tr('Weekly sign test vs locked, p < 0.05', 'Test des signes sur l’heure imposée, p < 0,05')],
            [tr('Result for this group', 'Résultat du groupe')],
        ]
        for c in self.cohorts:
            cmp = c['comparisons']['locked']
            weeks = cmp['weeks']
            best = min(c['comparisons'][key]['after_compute'] for key in ('retained', 'shortest', 'learned'))
            conditions[0].append(self.money(cmp['after_compute']))
            conditions[1].append(self.money(best))
            conditions[2].append(fmt(cmp['excess_s'], signed=True) + ' s')
            conditions[3].append(fmt(weeks['tail_numerator'], weeks['tail_denominator'], 4))
            conditions[4].append(tr('PASS', 'RÉUSSI') if c['gate'] else tr('FAIL', 'ÉCHEC'))
        self.table(288, [tr('CRITERION', 'CRITÈRE'), *self.names], conditions, 258, step=17.5, verdict=True)
        self.heading(416, tr('All six choices on the same offers', 'Six choix pour les mêmes demandes'))
        self.text(self.left + 224, 432, self.names[0].upper(), 8.3, True, BLUE, 'center')
        self.text(self.left + 428, 432, self.names[1].upper(), 8.3, True, BLUE, 'center')
        labels = [tr('Clean', 'Conformes'), tr('Over (s)', 'Excès (s)'), 'CAD']
        rows = []
        for method, name in METHODS.items():
            row = [tr(*name)]
            for c in self.cohorts:
                data = c['methods'][method]
                row.extend([fmt(data['totals']['clean']), fmt(data['totals']['excess_s']),
                            fmt(data['after_compute'], CAD, 2)])
            rows.append(row)
        self.table(435, [tr('METHOD', 'MÉTHODE'), *labels, *labels], rows, 119, 17.5, selected=(5,))
        self.paragraph(573, 613, tr(
            'Clean jobs finish successfully without exceeding 2,500 W during execution. Overload counts active seconds '
            'above this cap, including any existing excess. CAD figures use the same model for every method. The '
            'first three rows are single rules. Fixed noon uses the same schedule selection process at 12:00.',
            'Une tâche conforme réussit sans dépasser 2 500 W pendant son exécution. L’excès inclut les secondes '
            'en activité où la demande de fond dépasse déjà le plafond. Le calcul en CAD est commun aux six méthodes. '
            'Les trois premières ont une seule règle. À midi fixe, le même processus choisit les tâches pour un arrêt à 12:00.'
        ), 9.1, 12.2)
        self.heading(634, tr('Exploratory comparison at the same stop time',
                             'Comparaison exploratoire à heure d’arrêt identique'))
        rows = []
        for name, c in zip(self.names, self.cohorts):
            locked, retained = (c['methods'][k] for k in ('locked', 'retained'))
            a, b = locked['totals'], retained['totals']
            rows.append([name, fmt(a['accepted'] - b['accepted'], signed=True),
                         fmt(a['clean'] - b['clean'], signed=True),
                         fmt(a['job_ws'] - b['job_ws'], 3_600_000, 2, True),
                         fmt(a['excess_s'] - b['excess_s'], signed=True),
                         self.money(locked['after_compute'] - retained['after_compute'])])
        self.table(640, [tr('CHANGE', 'ÉCART'), tr('Admitted', 'Retenues'), labels[0],
                         tr('Job kWh', 'kWh tâches'), labels[1], 'Net CAD'], rows, 119, 17)
        self.paragraph(707, 748, tr(
            'Locked minus submission order. Job selection and scheduling can change, with the same stop on every '
            'matched day. A lower energy total may reflect fewer admissions. These figures cannot establish commercial '
            'value or authorize equipment control.',
            'Heure imposée moins ordre de dépôt. Les plans revoient les tâches sans déplacer l’arrêt du jour. '
            'Une baisse d’énergie peut tenir au nombre réduit d’admissions. Ces chiffres ne confèrent ni valeur '
            'commerciale ni autorisation de piloter des équipements.'
        ), 9.1, 12.1)
        self.canvas.showPage()

    def price_map(self, y, cohort, name, pair=('frontier', 'locked')):
        tr = self.tr
        grid = {}
        for r in cohort['price_grid']:
            values = r['after_compute']
            grid[r['value'], r['tariff'], r['kw']] = values[pair[0]] - values[pair[1]]
        wins = sum(x > 0 for x in grid.values())
        self.text(self.left, y, name, 10.4, True)
        self.text(self.right, y, tr(f'Positive in {wins} of 27 price combinations',
                                   f'Écart positif dans {wins} combinaisons sur 27'), 9.2, True, BLUE, 'right')
        self.text(self.left, y + 16, tr('Value', 'Valeur'), 8.3, True, MUTED)
        self.text(self.left, y + 30, '¢/kWh', 8.3, True, MUTED)
        gap = (self.span - 52) / 9
        for i, value in enumerate((25, 100, 300)):
            x = self.left + 52 + 3 * gap * i
            self.box(x, y + 5, 3 * gap - 3, 15, INK)
            self.text(x + 1.5 * gap - 1.5, y + 16, f'{value} ¢', 8.5, True, WHITE, 'center')
            for j, tariff in enumerate((5, 15, 40)):
                start = x + j * gap
                mid = start + gap / 2 - 1.5
                self.text(mid, y + 30, tariff, 8.2, True, MUTED, 'center')
                for k, kw in enumerate((0, 50, 200)):
                    if not (i or j):
                        self.text(self.left, y + 45 + k * 17, f'{kw} ¢/kW', 8, color=MUTED, width=50)
                    net = grid[value, tariff, kw]
                    base = (value, tariff, kw) == (100, 15, 50)
                    fill = INK if base else MINT if net > 0 else PEACH if net < 0 else FOG
                    color = WHITE if base else TEAL if net > 0 else RUST if net < 0 else MUTED
                    self.box(start, y + 34 + k * 17, gap - 3, 16, fill)
                    self.text(mid, y + 45 + k * 17, self.money(net, 2), 8.5, base, color, 'center', gap - 5)

    def economics(self):
        tr = self.tr
        self.frame(2, tr('Sensitivity', 'Sensibilité'), tr('Where the difference comes from', 'D’où vient l’écart ?'),
                   tr('Every figure compares the flexible start with the locked start. Positive amounts favor flexibility. '
                      'The model credits 100 cents per clean job, charges 20 cents per other admission, 15 cents per job '
                      'kWh and 50 cents per kW added to each shift’s background peak.',
                      'Les écarts positifs favorisent l’heure flexible. Le modèle crédite 100 cents par tâche conforme '
                      'et facture 20 cents par autre admission, 15 cents par kWh de calcul et 50 cents par kW ajouté à '
                      'la pointe de fond de chaque quart. La référence est l’heure imposée.'))
        self.heading(150, tr('Modeled net difference in CAD', 'Écart net simulé en CAD'))
        labels = [
            tr('Credit for clean jobs', 'Tâches conformes'),
            tr('Penalties avoided', 'Pénalités évitées'),
            tr('Job energy cost avoided', 'Coût énergétique évité'),
            tr('Peak charges avoided', 'Frais de pointe évités'),
            tr('Planning cost avoided', 'Coût de planification évité'),
            tr('Net difference', 'Écart net'),
        ]
        amounts = [_bridge(c) for c in self.cohorts]
        rows = [[label, *[self.money(col[k], 5 if k == 4 else 2) for col in amounts]] for k, label in enumerate(labels)]
        self.table(158, ['CAD', *self.names], rows, 240, 17.6, selected=(5,))
        self.text(self.left, 298, tr(
            'Planning is priced at C$1 per elapsed hour. Totals use exact values before rounding.',
            'La planification coûte 1 CAD par heure écoulée dans le modèle. Le total précède les arrondis.'
        ), 8.9, color=MUTED, width=self.span)

        self.heading(327, tr('Weekly net difference before planning cost', 'Écart net hebdomadaire hors planification'))
        weeks = [c['comparisons']['locked']['weeks'] for c in self.cohorts]
        scale = max(1, max(abs(n) for w in weeks for n in w['deltas']))
        bar_width = (self.span - 14) / 18
        for i, week in enumerate(weeks):
            x = self.left + i * (12 * bar_width + 14)
            n = len(week['deltas'])
            self.text(x, 348, self.names[i], 9.1, True)
            tally = f"{week['wins']} / {week['ties']} / {week['losses']}"
            self.text(x + n * bar_width, 348, tally, 8.9, True, BLUE, 'right')
            self.box(x, 383, n * bar_width, .7, MUTED)
            for j, value in enumerate(week['deltas']):
                h = 25 * abs(value) / scale
                xx = x + j * bar_width
                sign_color = TEAL if value > 0 else RUST if value < 0 else MUTED
                if value:
                    self.box(xx + 2, 383 - h if value > 0 else 384, bar_width - 4, h, sign_color)
                else:
                    self.box(xx + bar_width / 2 - 1.5, 382, 3, 3, MUTED)
                label = self.money(value * 10_000) if value else '0'
                self.text(xx + bar_width / 2, 420, label, 7.45, color=sign_color,
                          align='center', width=bar_width - 1)
        limit = self.number(scale, CAD // 10_000, 2)
        self.paragraph(439, 471, tr(
            f'Wins / ties / losses by consecutive week. Both scales run from −{limit} to +{limit} CAD. '
            'The exact one-sided sign test excludes tied weeks and planning time. Adjacent weeks share history. '
            'This screen cannot establish independence.',
            f'Gains / égalités / pertes par semaine consécutive. Échelle commune de −{limit} à +{limit} CAD. '
            'Le test exact unilatéral exclut les semaines à égalité et le coût de planification. Des semaines voisines '
            'partagent un historique. Leur indépendance reste incertaine.'
        ), 8.95, 11.4)
        self.heading(490, tr('Repricing the same schedules', 'Les mêmes horaires à différents prix'))
        self.paragraph(507, 532, tr(
            'Each cell is a net difference in CAD after planning. Columns vary credit per clean job and energy price. '
            'Rows vary the peak price. The dark cell is the original case. No plans were reselected.',
            'Chaque case donne l’écart net en CAD après planification. Les colonnes varient le crédit par tâche conforme '
            'et le prix de l’énergie. Les lignes varient le prix de pointe. Cas initial en bleu foncé. Horaires inchangés.'
        ), 8.85, 11.5)
        for i, cohort in enumerate(self.cohorts):
            self.price_map(546 + 105 * i, cohort, self.names[i])
        self.canvas.showPage()

    def operations(self):
        tr, fmt = self.tr, self.number
        self.frame(3, tr('Execution', 'Exécution'), tr('Work completed in the simulation', 'Travail réalisé en simulation'),
                   tr('One serial queue ran from 08:00 to 16:00 in the model. A one-hour stop began between 10:00 and '
                      '14:00. Late predecessors delayed work. Jobs cut off at maintenance or shift end had no retry. '
                      'All running seconds counted toward modeled energy, even on failure.',
                      'La simulation fait passer les tâches une à une de 08:00 à 16:00. Un arrêt d’une heure commence '
                      'entre 10:00 et 14:00. Un retard peut se propager. Aucune reprise après une coupure. Toute seconde '
                      'd’activité compte dans l’énergie simulée, même en cas d’échec.'))
        locked, flexible = tr('Locked', 'Imposée'), tr('Flexible', 'Flexible')
        self.text(296, 146, self.names[0].upper(), 8.7, True, BLUE, 'center')
        self.text(470, 146, self.names[1].upper(), 8.7, True, BLUE, 'center')
        methods = [c['methods'][key] for c in self.cohorts for key in ('locked', 'frontier')]
        rows = []
        for label, key, scale, digits in [
            (tr('Jobs offered', 'Tâches proposées'), 'offered', 1, 0),
            (tr('Admitted', 'Retenues'), 'accepted', 1, 0),
            (tr('Finished successfully', 'Réussies'), 'finished', 1, 0),
            (tr('Clean completions', 'Réussies sous le plafond'), 'clean', 1, 0),
            (tr('Failure status', 'Statut d’échec ou annulation'), 'failed', 1, 0),
            (tr('Cut at maintenance', 'Coupées à l’arrêt'), 'interrupted', 1, 0),
            (tr('Missed shift end', 'Hors délai en fin de quart'), 'late', 1, 0),
            (tr('Total delay (min)', 'Retard cumulé (min)'), 'delayed_s', 60, 1),
            (tr('Completed core-hours', 'Heures-cœur réussies'), 'core_s', 3600, 1),
            (tr('Job energy (kWh)', 'Énergie des tâches (kWh)'), 'job_ws', 3_600_000, 2),
            (tr('Core-h per job kWh', 'H-cœur par kWh de tâche'), 'core_hours_per_job_kwh_milli', 1000, 2),
            (tr('Core-h per capacity kWh', 'H-cœur par kWh disponible'), 'core_hours_per_capacity_kwh_milli', 1000, 2),
            (tr('Peak during work (W)', 'Pointe en activité (W)'), 'active_peak_w', 1, 0),
            (tr('Background over cap (s)', 'Fond au-dessus du seuil (s)'), 'base_over_s', 1, 0),
            (tr('Over cap during work (s)', 'Excès en activité (s)'), 'excess_s', 1, 0),
            (tr('New overload (s)', 'Dépassement ajouté (s)'), 'added_over_s', 1, 0),
        ]:
            values = [m[key] if key in m else m['totals'][key] for m in methods]
            rows.append([label, *[fmt(n, scale, digits) if n is not None else '—' for n in values]])
        self.table(151, [tr('MEASURE', 'MESURE'), locked, flexible, locked, flexible], rows, 174, 14.5, (3,))
        self.paragraph(413, 449, tr(
            'Failures can overlap cutoffs. Core-hours count allocated cores on successful jobs even over capacity. '
            'Capacity uses 20 kWh per shift (2.5 kW × 8 h). New overload counts only seconds when the job took '
            'demand above 2,500 W. Background covers the whole shift.',
            'Un échec peut coïncider avec une coupure. Les heures-cœur comptent les tâches réussies, même en '
            'dépassement. Capacité par quart de 20 kWh (2,5 kW × 8 h). L’excès ajouté ne compte que les secondes '
            'où la tâche fait franchir les 2 500 W. Le fond couvre le quart entier.'
        ), 9, 11.7)
        self.heading(468, tr('Planning time in Node, milliseconds', 'Temps de planification avec Node, en millisecondes'))
        self.text(269, 487, self.names[0].upper(), 8.1, True, BLUE, 'center')
        self.text(463, 487, self.names[1].upper(), 8.1, True, BLUE, 'center')
        labels = [tr('Median', 'Médiane'), 'Max.', tr('CPU med.', 'Méd. CPU')]
        rows = []
        for key, name in METHODS.items():
            row = [tr(*name)]
            for c in self.cohorts:
                m = c['methods'][key]
                row.extend(fmt(ns, 1_000_000, 1) for ns in (
                    m['wall_ns']['median'], m['wall_ns']['max'], m['cpu_ns']['median']))
            rows.append(row)
        self.table(490, [tr('METHOD', 'MÉTHODE'), *labels, *labels], rows, 138, 15.8, selected=(5,))
        self.paragraph(615, 647, tr(
            'Elapsed and CPU times cover input parsing, planning and serialization on one host. They exclude startup, '
            'source extraction and human interaction. The trial did not meter planning electricity or operator costs.',
            'Temps écoulé et processeur sur un seul hôte, du décodage à l’encodage du plan, hors démarrage, '
            'extraction des sources et interaction humaine. Électricité du calcul et coût du travail non mesurés.'
        ), 8.95, 11.8)
        self.box(self.left, 654, self.span, 89, FOG)
        self.text(self.left + 10, 671, tr('How far the result travels', 'Portée des résultats'), 10.3, True)
        self.paragraph(688, 740, tr(
            'Planners saw 509 prior jobs and seven past days of demand, with a forecast reserve of 150 W. '
            'They received no evaluation outcomes. The SWF cites PM100 v3 and has 231,238 rows versus 231,116 jobs '
            'in the catalogue. Original Parquet unverified. Ten-minute averages from two separate homes and mean job '
            'watts hide spikes. No operating costs or outcomes at a working site were established.',
            'Les plans utilisent 509 tâches passées, sept jours de demande et 150 W de réserve, sans accès aux '
            'résultats à évaluer. Le fichier SWF cite PM100 v3 et contient 231 238 lignes contre 231 116 tâches au '
            'catalogue. Fichier Parquet original non vérifié. Les moyennes sur dix minutes de deux logements distincts '
            'et la puissance moyenne par tâche peuvent masquer des pointes. Aucun résultat de terrain établi.'
        ), 8.85, 11.8, 10)
        self.canvas.showPage()

    def appendix(self, result):
        tr, fmt = self.tr, self.number
        a, b = (result['methods'][k] for k in ('locked', 'retained'))
        x, y = a['totals'], b['totals']
        checks = {
            'higher_net': a['after_compute'] > b['after_compute'],
            'no_fewer_clean': x['clean'] >= y['clean'],
            'no_more_energy': x['job_ws'] <= y['job_ws'],
            'no_more_overload': x['excess_s'] <= y['excess_s'],
        }
        if checks != result['checks'] or all(checks.values()) != result['passed']:
            raise ValueError('end-of-trace criteria disagree')
        self.frame(4, tr('Appendix   /   New week', 'Annexe   /   Autre semaine'),
                   tr('No gain in clean completions', 'Aucune tâche conforme de plus'), tr(
                       'After the first study, a separate test compared locked scheduling with submission order at '
                       'the same stop. It paired 130 new PM100 offers with Home H demand from 29 July to 4 August '
                       '2016. All four conditions had to hold for the week.',
                       'Après l’essai initial, un test distinct a comparé les deux méthodes à la même heure d’arrêt. '
                       'Les 130 nouvelles demandes PM100 ont été jumelées aux relevés de la maison H du 29 juillet au '
                       '4 août 2016. Les quatre critères devaient être satisfaits sur la semaine.'
                   ))
        self.box(self.left, 138, self.span, 57, INK)
        column = self.span / 3
        figures = [
            (f'{sum(not passed for passed in checks.values())} / 4', tr('Conditions failed', 'Critères non satisfaits')),
            (f"{x['clean']} = {y['clean']}", tr('Clean jobs', 'Tâches conformes')),
            (fmt(x['excess_s'] - y['excess_s'], signed=True) + ' s',
             tr('Active time over 2,500 W', 'Temps actif au-delà de 2 500 W')),
        ]
        for i, (value, label) in enumerate(figures):
            left = self.left + i * column
            if i:
                self.box(left, 147, .8, 39, '#466275')
            self.text(left + 11, 164, value, 18, True, WHITE, width=column - 21)
            self.text(left + 11, 183, label, 8.8, True, '#94DCCE', width=column - 21)

        labels = [tr('Criterion', 'Critère'), tr('Locked', 'Imposée'), tr('Submission', 'Dépôt'),
                  tr('Change', 'Écart'), tr('Result', 'Résultat')]
        criteria = [
            (tr('Higher net (CAD)', 'Net supérieur (CAD)'), a['after_compute'], b['after_compute'], CAD, 2),
            (tr('No fewer clean jobs', 'Autant de tâches conformes ou plus'), x['clean'], y['clean'], 1, 0),
            (tr('No more job energy (kWh)', 'Énergie sans hausse (kWh)'), x['job_ws'], y['job_ws'], 3_600_000, 2),
            (tr('No more overload (s)', 'Excès sans hausse (s)'), x['excess_s'], y['excess_s'], 1, 0),
        ]
        rows = []
        for label, locked, retained, scale, digits in criteria:
            rows.append([label, fmt(locked, scale, digits), fmt(retained, scale, digits),
                         fmt(locked - retained, scale, digits, True), ''])
        self.table(201, labels, rows, 181, 18)
        for j, passed in enumerate(checks.values()):
            top = 220 + 18 * j
            self.box(self.right - 83, top, 83, 17, MINT if passed else PEACH)
            self.text(self.right - 5, top + 11, tr('PASS', 'RÉUSSI') if passed else tr('FAIL', 'ÉCHEC'),
                      8.8, True, TEAL if passed else RUST, 'right')
        extra = fmt(x['added_over_s'] - y['added_over_s'])
        self.paragraph(307, 347, tr(
            'The locked plan finished one more job overall. Both plans completed 50 within the cap. Time above '
            f'the cap due to job demand rose by {extra} seconds. The rest of the increase reflects work during '
            'existing background overload. Net includes planning time at C$1 per hour.',
            'Le plan à heure imposée a achevé une tâche de plus. Les deux comptent 50 tâches conformes. Le temps '
            f'de dépassement attribuable aux tâches a augmenté de {extra} secondes. Le reste de la hausse tient aux '
            'périodes où le fond excédait déjà le plafond. Le net inclut le calcul à 1 CAD par heure.'
        ), 9, 11.8)

        self.heading(365, tr('All six unchanged methods', 'Les six méthodes inchangées'))
        headers = [tr('Method', 'Méthode'), tr('Admitted', 'Retenues'), tr('Finished', 'Réussies'),
                   tr('Clean', 'Conformes'), 'kWh', tr('Over (s)', 'Excès (s)'), 'CAD']
        rows = []
        for key, name in METHODS.items():
            m = result['methods'][key]
            t = m['totals']
            rows.append([tr(*name), fmt(t['accepted']), fmt(t['finished']), fmt(t['clean']),
                         fmt(t['job_ws'], 3_600_000, 2), fmt(t['excess_s']), fmt(m['after_compute'], CAD, 2)])
        self.table(373, headers, rows, 119, 17, (0, 4))
        self.paragraph(509, 545, tr(
            'Predicted yield had the highest net and most clean jobs. Its overload still exceeded submission order. '
            'The comparison was fixed before scoring. The other methods provide context.',
            'Le rendement prévu arrive en tête pour le net et les tâches conformes. Son temps de dépassement reste '
            'supérieur à celui de l’ordre de dépôt. La comparaison était fixée avant l’évaluation.'
        ), 9.05, 12)
        self.price_map(553, result, tr('Locked minus submission order · CAD', 'Heure imposée moins ordre de dépôt · CAD'),
                       pair=('locked', 'retained'))
        self.paragraph(655, 682, tr(
            'The locked plan led only at 5 ¢/kWh with no peak charge. The credit per clean job cannot change the '
            'difference because both counts are equal. The original prices appear in dark blue.',
            'L’heure imposée ne l’emporte qu’à 5 ¢/kWh sans frais de pointe. Les nombres de tâches conformes étant '
            'égaux, le crédit unitaire ne change pas l’écart. Les prix initiaux figurent en bleu foncé.'
        ), 9, 11.7)
        self.box(self.left, 685, self.span, 57, FOG)
        self.paragraph(702, 741, tr(
            'Each decision used the original 509 training jobs and a rolling seven-day demand history. Software '
            'withheld future outcomes. Raw files were accessible. This week remains separate from the 126 shifts. '
            'Neither test established savings or reliability at a working site.',
            'Les décisions utilisent les mêmes 509 tâches et les sept jours de relevés précédents. Le logiciel exclut '
            'les résultats futurs, mais les fichiers bruts restent accessibles. Cette semaine reste distincte des '
            '126 quarts. Aucun des essais ne démontre une économie ou une fiabilité sur le terrain.'
        ), 8.9, 11.7, 10)
        self.canvas.showPage()


def render(result):
    """Generate deterministic vector pages with the fonts supplied by ReportLab."""
    from reportlab import __file__ as package
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen.canvas import Canvas

    for alias, font in [('TraceRegular', 'Vera.ttf'), ('TraceBold', 'VeraBd.ttf')]:
        pdfmetrics.registerFont(TTFont(alias, str(Path(package).resolve().parent / 'fonts' / font)))
    output = BytesIO()
    canvas = Canvas(output, pagesize=A4, invariant=1, pageCompression=0)
    canvas.setTitle('FRONTIER Ω | TEST · Maintenance and workload decisions / Tâches et entretien')
    canvas.setAuthor('MONTREAL.AI')
    transfer = _transfer()
    for french in (False, True):
        pages = _Pages(canvas, pdfmetrics, HexColor, A4, result, french)
        pages.overview()
        pages.economics()
        pages.operations()
        pages.appendix(transfer)
    canvas.save()
    return output.getvalue()


def main():
    parser = ArgumentParser(description=__doc__, formatter_class=RawDescriptionHelpFormatter)
    parser.add_argument('output', type=Path, help='new PDF in an existing directory')
    args = parser.parse_args()
    try:
        data = render(_read())
        with args.output.open('xb') as stream:
            stream.write(data)
        print(f'{sha256(data).hexdigest()}  {args.output}')
    except (ImportError, OSError, TypeError, KeyError, ValueError, RecursionError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
