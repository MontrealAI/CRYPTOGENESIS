"""Build the eight-page English and French offline TEST decision report.

Use Python 3.12, the ReportLab 4.4.10 wheel with Vera fonts and an unset
SOURCE_DATE_EPOCH. Choose an unused PDF path in an existing directory.

    python3 -B -m qualification.frontier_uncertain.report NEW.pdf

Recompute accounting and forecast metrics from archived decisions, compare
the published evidence and check the separate minute-resolution audit. No
new planning, timing measurements, browser, network or site access.
"""

from argparse import ArgumentParser, RawDescriptionHelpFormatter
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from qualification.frontier_trace.report import (
    _Pages, INK, MUTED, RULE, TEAL, BLUE, RUST, MINT, PEACH, FOG, WHITE,
)
from . import data, envelope, windows, experiment as study
from .experiment import CAD, digest, encode, read, require


LABELS = {
    'retained': ('Submission order', 'Ordre de dépôt'),
    'shortest': ('Shortest first', 'Tâches courtes'),
    'learned': ('Predicted yield', 'Rendement prévu'),
    'proposal': ('Fixed noon', 'Midi fixe'),
    'locked': ('Locked start', 'Heure imposée'),
    'frontier': ('Flexible start', 'Heure flexible'),
    'direct': ('Direct', 'Directe'),
    'neighbor': ('Neighbors', 'Voisins'),
    'cautious': ('Cautious', 'Prudente'),
    'guard': ('Guard', 'Guard'),
    'idle': ('Idle', 'Inactivité'),
    'simple': ('Simple', 'Simple'),
    'series': ('Series', 'Série'),
    'calibrated': ('Calibrated', 'Calibrée'),
}


def _read():
    """Use Python accounting only. Retain all frozen costs, including idle."""
    folder = study.FOLDER
    records = study.sealed(folder)
    source = data.load()
    rows, targets, caps = [], {}, {}
    for packet in records:
        d = packet['d']
        q = data.request(source, d)
        require(digest(encode(q)) == packet['request_sha256'], 'planning input differs')
        actual, meter = data.outcome(source, d)
        require([j[0] for j in packet['jobs']] == list(actual), 'forecast keys differ')
        targets[d] = packet, actual, meter
        caps[d] = q['cap']
        plans = {p['method']: p for p in packet['results']}
        require(set(plans) == set(study.METHODS) and len(packet['results']) == len(plans))
        plans['idle'] = dict(method='idle', kind='idle', jobs=[], stop=720, wall_ns=0, cpu_ns=0)
        for name in study.ALL:
            p = plans[name]
            metrics = study.account(p, actual, meter, caps[d])
            meta = {k: p[k] for k in ('method', 'kind', 'stop', 'wall_ns', 'cpu_ns')}
            rows.append(dict(d=d, offered=len(actual), **meta, **metrics))
    require(encode(rows) == encode(read(folder / 'rows.json')), 'schedule accounting differs')
    cohorts = {k: study.cohort([r for r in rows if r['d'] in days], caps[days.start],
                               [targets[d] for d in days]) for k, days in study.GROUPS.items()}
    summary = dict(cohorts=cohorts, gate=all(c['gate'] for c in cohorts.values()),
                   seal_sha256=digest((folder / 'seal.json').read_bytes()),
                   rows_sha256=digest(encode(rows) + b'\n'))
    require(encode(summary) == encode(read(folder / 'summary.json')), 'study summary differs')
    envelope.verify()
    import json
    audit = (envelope.DATA / 'result.json').read_bytes()
    require(digest(audit) == envelope.RESULT)
    return summary, dict(json.loads(audit), transfer=windows.verify())


class Pages(_Pages):
    """Share the original trace report's typography, drawing and number formats."""

    def __init__(self, canvas, fonts, color, size, result, audit, french):
        self.canvas, self.fonts, self.color = canvas, fonts, color
        self.width, self.height = size
        self.left, self.right = 36, self.width - 36
        self.span = self.right - self.left
        self.fr = french
        self.result, self.audit = result, audit
        self.cohorts = [result['cohorts'][k] for k in ('A', 'B')]

    def label(self, key):
        return self.tr(*LABELS[key])

    def money(self, amount, digits=2):
        return self.number(amount, CAD, digits, True)

    def frame(self, i, topic, title, intro):
        tr = self.tr
        lang, page = tr('EN', 'FR'), i + 4 * self.fr
        ref = f'decision-{page}'
        self.canvas.bookmarkPage(ref)
        self.canvas.addOutlineEntry(f'{lang} · {topic}', ref)
        self.text(self.left, 36, 'FRONTIER Ω', 14, True, TEAL)
        self.text(182, 35, tr('UNCERTAINTY   /   OFFLINE TEST', 'INCERTITUDE   /   TEST HORS LIGNE'), 8.1, True, MUTED)
        self.text(self.right, 35, topic.upper(), 8.2, True, MUTED, 'right', 170)
        self.rule(48, INK)
        self.text(self.left, 80, title, 23, True, width=self.span)
        self.paragraph(100, 129, intro, 9.75, 13.2)
        self.rule(755)
        self.text(self.left, 770, 'UMass Smart* · Home H / 2 · Barker et al. (2012)', 7.8, color=MUTED,
                  link='https://traces.cs.umass.edu/docs/traces/smartstar/')
        self.text(self.right, 770, tr('Data adapted under CC BY 4.0', 'Données adaptées sous CC BY 4.0'),
                  7.8, color=TEAL, align='right', link='https://creativecommons.org/licenses/by/4.0/')
        if i < 4:
            self.text(self.left, 783, 'PM100 · Antici et al. (2023) / DOGES-BERT 20a727c', 7.8, color=MUTED,
                      link='https://doi.org/10.5281/zenodo.10127767')
            receipt = tr('STUDY ROWS', 'OBSERVATIONS') + '   SHA-256  ' + self.result['rows_sha256'][:18]
        else:
            self.text(self.left, 783, 'Home H · Nov–Dec 2016 · 1 min', 7.8, color=MUTED,
                      link=self.audit['archive'])
            receipt = tr('METER AUDIT', 'AUDIT DU COMPTEUR') + '   SHA-256  ' + envelope.RESULT[:18]
        self.text(self.right, 783, tr('Protocol', 'Protocole') + ' 3ec7bdf   /   TEST 4fb6e6b', 7.8, color=MUTED,
                  align='right', link='https://github.com/MontrealAI/CRYPTOGENESIS/commit/' + study.REGISTRATION)
        self.text(self.left, 807, 'MONTREAL.AI   /   SOVEREIGN Ω', 8.4, True)
        self.text(218, 807, receipt, 7.8, color=MUTED)
        self.text(self.right, 807, f'{lang}   0{page} / 08', 8.5, True, align='right')

    def banner(self, values):
        self.box(self.left, 138, self.span, 68, INK)
        width = self.span / len(values)
        for i, (title, big, note) in enumerate(values):
            x = self.left + width * i
            if i:
                self.box(x, 147, .8, 50, '#466275')
            self.text(x+11, 154, title, 8.2, True, '#94DCCE', width=width-20)
            self.text(x+11, 177, big, 18.5, True, WHITE, width=width-20)
            self.text(x+11, 194, note, 8.65, color=WHITE, width=width-20)

    def decision(self):
        tr, fmt = self.tr, self.number
        passed = self.result['gate']
        title = tr('Guard passed both simulations', 'Guard réussit les deux simulations') if passed else tr(
            'Guard did not qualify for adoption', 'Guard ne satisfait pas aux critères')
        self.frame(1, tr('Decision', 'Décision'), title, tr(
            'Guard scored 12 plans per day on 14 historical scenarios. We replayed 2,967 previously unused '
            'supercomputer job requests against separate household demand. The amounts below are modeled net '
            'differences from the highest-net alternative in each group.',
            'Guard a évalué 12 plans par jour sur 14 scénarios historiques. La simulation associe 2 967 nouvelles '
            'demandes de supercalcul à des relevés résidentiels distincts. Les écarts nets simulés ci-dessous '
            'comparent Guard à la meilleure solution de chaque groupe selon le net.'
        ))
        dates = [tr('12 AUG – 22 SEP 2016', '12 AOÛT – 22 SEPT. 2016'),
                 tr('23 SEP – 3 NOV 2016', '23 SEPT. – 3 NOV. 2016')]
        self.banner([(f"{k}   /   {dates[i]}   /   {fmt(c['cap'])} W", self.money(c['delta']['after_compute']) + ' CAD',
                      tr('Guard minus ', 'Guard moins ') + self.label(c['best']))
                     for i, (k, c) in enumerate(zip('AB', self.cohorts))])
        self.heading(231, tr('Every criterion must pass in both groups', 'Tous les critères sont requis dans les deux groupes'))
        criteria = [
            ('higher_net', 'after_compute', tr('Higher net after planning (CAD)', 'Net supérieur après calcul (CAD)')),
            ('clean', 'clean', tr('At least as many clean jobs', 'Autant de tâches conformes ou plus')),
            ('active_seconds', 'excess_s', tr('No more active overload (s)', 'Aucune hausse de l’excès en activité (s)')),
            ('added_seconds', 'added_over_s', tr('No more new overload (s)', 'Aucune hausse de l’excès ajouté (s)')),
            ('active_days', 'active_over_days', tr('No more shifts with active overload', 'Pas plus de quarts avec excès en activité')),
            ('peak', 'peak', tr('No higher peak, including background (W)', 'Pointe sans hausse, fond inclus (W)')),
            ('weekly', None, tr('Weekly sign test, one-sided p < 0.05', 'Test des signes par semaine, p < 0,05')),
        ]
        first, step = 238, 16
        gap = (self.span - first) / 2
        for i, (check, key, label) in enumerate(criteria):
            top = 240 + step * i
            self.text(self.left + 4, top+11, label, 8.65, width=first-7)
            self.rule(top+step)
            for j, c in enumerate(self.cohorts):
                yes = c['checks'][check]
                left = self.left + first + j*gap
                if not yes:
                    self.box(left+1, top+1, gap-1, step-1, PEACH)
                if key is None:
                    w = c['weeks']
                    value = fmt(w['tail_numerator'], w['tail_denominator'], 4)
                else:
                    value = self.money(c['delta'][key]) if key == 'after_compute' else fmt(c['delta'][key], signed=True)
                self.text(left+6, top+11, 'AB'[j] + '     ' + value, 8.65)
                self.text(left+gap-5, top+11, tr('PASS', 'RÉUSSI') if yes else tr('FAIL', 'ÉCHEC'),
                          8.1, True, TEAL if yes else RUST, 'right')
        self.paragraph(368, 397, tr(
            'Each comparison covers six consecutive weeks. The sign test excludes tied weeks and planning charges. '
            'The competing rule is chosen on these same data. Shared histories limit statistical interpretation.',
            'Chaque groupe couvre six semaines consécutives. Le test unilatéral exclut les égalités et les frais de '
            'calcul. Le choix du concurrent sur ces données et les historiques communs limitent l’interprétation.'
        ), 8.8, 11.4)
        self.heading(415, tr('Same requests, eleven choices', 'Mêmes demandes, onze choix'))
        headers = [tr('Clean', 'Conformes'), tr('Over (s)', 'Excès (s)'), 'CAD']
        rows = []
        for name in study.ALL:
            row = [self.label(name)]
            for c in self.cohorts:
                t = c['totals'][name]
                row.extend([fmt(t['clean']), fmt(t['excess_s']), fmt(t['after_compute'], CAD, 2)])
            rows.append(row)
        self.table(421, [tr('Method', 'Méthode'), *['A · ' + k for k in headers], *['B · ' + k for k in headers]],
                   rows, 111, 16.4, (study.ALL.index('guard'),))
        self.paragraph(634, 676, tr(
            'Clean jobs finish successfully without exceeding the cap. Active overload counts seconds above the cap '
            'during work. New overload counts only crossings caused by the job. All prices are illustrative. Idle '
            'has no planning overhead. Each group contains 42 shifts, including empty queues.',
            'Une tâche conforme réussit sans dépasser le seuil. L’excès en activité compte les secondes au-dessus du '
            'seuil pendant le travail. L’excès ajouté se limite aux dépassements causés par la tâche. Prix fictifs. '
            'L’inactivité ne coûte rien en calcul. Chaque groupe inclut 42 quarts, même les files vides.'
        ), 8.95, 11.8)
        if passed:
            action = tr('Keep Guard for additional offline tests under the same assumptions. ',
                        'Conserver Guard pour des tests hors ligne sous les mêmes hypothèses. ')
        else:
            action = tr('Keep Guard as a comparison only. Retain the independent meter audit for historical checks. ',
                        'Garder Guard comme témoin seulement. Conserver l’audit distinct des mesures historiques. ')
        self.box(self.left, 685, self.span, 56, FOG)
        self.paragraph(702, 740, action + tr(
            'Earlier scheduling tests remain unsuccessful. No site ran these plans. The study establishes no savings, '
            'financial rights or authority to direct equipment.',
            'Les échecs antérieurs restent consignés. Aucun site n’a exécuté ces plans. L’étude ne démontre aucune '
            'économie et ne confère ni droit financier ni autorisation de piloter des équipements.'
        ), 8.9, 11.7, 10)
        self.canvas.showPage()

    def costs(self):
        tr, fmt = self.tr, self.number
        self.frame(2, tr('Costs and work', 'Coûts et tâches'), tr(
            'What changes the result?', 'D’où vient l’écart ?'), tr(
            'Each clean job earns 100¢. Each other admission costs 20¢. The model charges 15¢ per job kWh, '
            '50¢ per kW added to the shift peak and 5¢ to move maintenance. The last two charges apply once per shift.',
            'Chaque tâche conforme rapporte 100 ¢. Toute autre admission coûte 20 ¢. On compte 15 ¢ par kWh de '
            'calcul, 50 ¢ par kW ajouté à la pointe du quart et 5 ¢ par déplacement de l’arrêt.'
        ))
        cases = [[r['delta'] for r in c['prices'] if r['move'] == 5] for c in self.cohorts]
        require(all(len(values) == 27 for values in cases))
        self.banner([
            (k + tr('   /   PRICE SCENARIOS', '   /   SCÉNARIOS DE PRIX'),
             str(sum(v > 0 for v in values)) + ' / 27',
             tr('Scenarios where Guard leads on net', 'Cas où Guard arrive en tête pour le net'))
            for k, values in zip('AB', cases)
        ])
        self.heading(231, tr('Where the money goes · CAD', 'Détail du solde simulé · CAD'))
        names, columns, operations = [], [], []
        for k, group in zip('AB', self.cohorts):
            for method in ('guard', group['best']):
                m = group['totals'][method]
                names.append(k + ' · ' + self.label(method))
                amounts = [
                    m['clean'] * CAD, -(m['accepted'] - m['clean']) * (CAD // 5),
                    -m['job_ws'] * 15 * 10_000_000,
                    -m['incremental_peak_sum'] * 50 * 36_000_000_000,
                    -m['moved'] * (CAD // 20), -m['wall_ns'] * 1015
                ]
                require(sum(amounts) == m['after_compute'], 'unbalanced cost attribution')
                columns.append([fmt(x, CAD, 5 if i == 5 else 2) for i, x in enumerate(amounts + [sum(amounts)])])
                operations.append([
                    fmt(m['offered']), fmt(m['accepted']), fmt(m['finished']), fmt(m['clean']),
                    fmt(m['job_ws'], 3_600_000, 2), fmt(m['delayed_s'], 60, 1),
                    fmt(m['interrupted']), fmt(m['late']), fmt(m['moved']),
                    fmt(m['wall_ns'], 10**9, 3), fmt(m['cpu_ns'], 10**9, 3)
                ])

        def table(top, labels, values, selected):
            rows = [[tr(*label), *cells] for label, cells in zip(labels, zip(*values), strict=True)]
            self.table(top, [tr('Component', 'Poste'), *names], rows, 139, 16, selected)

        table(238, [
            ('Clean work', 'Tâches conformes'), ('Other admissions', 'Autres admissions'),
            ('Job electricity', 'Énergie des tâches'), ('Added peak', 'Hausse de pointe'),
            ('Changed stop', 'Arrêt déplacé'), ('Planning incl. power', 'Calcul avec énergie'),
            ('Modeled net', 'Solde simulé')
        ], columns, (6,))
        self.paragraph(381, 418, tr(
            'For each decision we time input parsing through the serialized plan at 1 CAD/hour plus 100 W at the '
            'scenario rate. Timing resumed after week seven. Hardware, staffing, development, downtime and site fees are '
            'outside the model. All job attempts consume energy, even if they fail.',
            'Le calcul couvre la lecture des entrées jusqu’au plan sérialisé à 1 CAD/h plus 100 W au tarif du '
            'scénario. Reprise après sept semaines. Matériel, personnel, développement, indisponibilité et frais fixes sont '
            'exclus. L’énergie consommée par les tâches en échec est comptée.'
        ), 8.85, 11.3)
        self.heading(437, tr('Work, delays and planning time', 'Tâches, retards et temps de planification'))
        table(444, [
            ('Offered', 'Demandes'), ('Admitted', 'Admissions'), ('Finished', 'Réussites'),
            ('Clean', 'Conformes'), ('Job energy (kWh)', 'Énergie (kWh)'),
            ('Start slip (min)', 'Retards cumulés (min)'), ('Cut by stop', 'Interrompues par l’arrêt'),
            ('Cut at deadline', 'Coupées à 16 h'), ('Stops moved', 'Arrêts déplacés'),
            ('Elapsed (s)', 'Temps écoulé (s)'), ('CPU (s)', 'Processeur (s)')
        ], operations, (3, 4))
        self.paragraph(651, 682, tr(
            'Start slip counts time after the booked start caused by earlier work running long. Finishing successfully '
            'can still mean exceeding capacity. Each job runs at its recorded mean power in this simulation.',
            'Le retard est le décalage du début prévu causé par les tâches précédentes. Une réussite peut dépasser '
            'la capacité. La simulation attribue à chaque tâche sa puissance moyenne enregistrée.'
        ), 8.8, 11.6)
        self.box(self.left, 685, self.span, 57, FOG)
        self.paragraph(701, 740, tr(
            'For each price combination we reprice the same schedules and compare Guard with the highest-net '
            'alternative at those prices. Credits span 25, 100 and 300¢, energy 5, 15 and 40¢/kWh, and peak demand '
            '0, 50 and 200¢/kW. Price wins alone do not qualify a policy.',
            'À chaque combinaison de prix, les mêmes horaires sont facturés à nouveau et Guard est comparé au '
            'meilleur témoin. Crédits de 25, 100 ou 300 ¢, tarifs de 5, 15 ou 40 ¢/kWh et pointes de 0, 50 ou '
            '200 ¢/kW. Un solde plus élevé ne suffit pas pour qualifier une règle.'
        ), 8.8, 11.6, 10)
        self.canvas.showPage()

    def forecasts(self):
        tr, fmt = self.tr, self.number
        self.frame(3, tr('Forecasts', 'Prévisions'), tr(
            'How reliable are the upper bounds?', 'Les bornes sont-elles fiables ?'), tr(
            'We compare four forecasts made before dispatch. Each upper bound aims to cover 90% of observations '
            'for one variable. Falling below 90% means the bound was too low too often in this sample.',
            'Nous comparons quatre prévisions établies avant la décision. Chaque borne vise à couvrir '
            '90 % des observations d’une variable. Une couverture inférieure signale trop de sous-estimations.'
        ))
        self.banner([
            (k + tr('   /   REQUESTS', '   /   DEMANDES'), fmt(c['totals']['guard']['offered']),
             fmt(c['predictions']['simple']['demand']['n']) + tr(' background intervals', ' intervalles de demande'))
            for k, c in zip('AB', self.cohorts)
        ])
        self.heading(231, tr('Absolute error, coverage and upper-tail loss', 'Erreur absolue, couverture et perte quantile'))
        top, step = 257, 20
        first = 111
        gap = (self.span - first) / 9
        for j, title in enumerate([tr('Runtime (s)', 'Durée (s)'), tr('Job power (W)', 'Puissance (W)'),
                                   tr('Background (W)', 'Demande (W)')]):
            left = self.left + first + j * 3 * gap
            self.box(left + 1, 238, 3 * gap - 1, 19, FOG)
            self.text(left + 1.5 * gap, 251, title, 8.8, True, BLUE, 'center')
        cols = [tr('MAE', 'EAM'), '%', tr('Loss', 'Perte')]
        rows, warnings = [], []
        for k, c in zip('AB', self.cohorts):
            for name in study.MODELS:
                model = c['predictions'][name]
                row = [k + ' · ' + self.label(name)]
                for i, field in enumerate(('runtime', 'power', 'demand')):
                    m = model[field]
                    n = m['n']
                    if m['covered'] * 10 < 9 * n:
                        warnings.append((len(rows), i))
                    row += [fmt(m['absolute'], n, 1), fmt(m['covered'] * 100, n, 1),
                            fmt(m['pinball10'], n * 10, 1)]
                rows.append(row)
        for index, i in warnings:
            self.box(self.left + first + (i * 3 + 1) * gap, top + (index + 1) * step, gap, step, PEACH)
        self.table(top, [tr('Forecast', 'Prévision'), *cols * 3], rows, first, step)
        self.paragraph(452, 487, tr(
            'Shaded cells fall below target before rounding. MAE measures mean absolute error of the median. '
            'Loss weights each unit above the bound nine times as heavily as one below it. Smaller errors and '
            'losses are better. Demand uses 10-minute means from 08:00 to 16:00.',
            'Les cases teintées sont sous la cible avant arrondi. L’EAM est l’erreur absolue moyenne de la '
            'médiane. La perte pénalise neuf fois plus chaque unité au-dessus de la borne. Une faible valeur '
            'est préférable. La demande utilise les moyennes de dix minutes entre 8 h et 16 h.'
        ), 8.9, 11.4)
        self.heading(507, tr('Probability of recorded success · Brier score', 'Probabilité de réussite enregistrée · score de Brier'))
        brier = []
        for k, c in zip('AB', self.cohorts):
            row = [tr('Group ', 'Groupe ') + k]
            for name in study.MODELS:
                model = c['predictions'][name]
                row.append(fmt(model['brier_millionths_sum'], 1_000_000 * model['runtime']['n'], 4))
            brier.append(row)
        self.table(514, [tr('Sample', 'Échantillon'), *map(self.label, study.MODELS)], brier, first, 18)
        self.paragraph(583, 616, tr(
            'This is the mean squared difference between predicted probability and the historical completion flag. '
            'Zero is perfect. The flag alone says nothing about a new schedule’s deadline or capacity.',
            'Il s’agit de l’écart quadratique moyen entre la probabilité prévue et l’indicateur de réussite '
            'historique. Zéro est idéal. Cet indicateur ne garantit ni le respect du délai ni celui de la capacité.'
        ), 8.85, 11.6)
        self.heading(634, tr('Which information was available?', 'Quelles données étaient disponibles ?'))
        self.paragraph(652, 684, tr(
            'All models use a fixed history of 3,600 earlier jobs and the preceding seven meter days. Series '
            'uses recent matches. Calibration fits earlier records and adjusts bounds on a later training subset.',
            'Les modèles utilisent 3 600 tâches antérieures et les sept jours de relevés précédents. Série privilégie '
            'les cas récents. La calibration ajuste les bornes sur la fin de l’historique d’apprentissage.'
        ), 8.85, 11.6)
        self.box(self.left, 685, self.span, 57, FOG)
        self.paragraph(701, 740, tr(
            'The data come from the same historical sources as the earlier study. Job IDs and meter dates are '
            'new, but submission periods overlap. Software separates inputs and outcomes. These dependent '
            'observations cannot certify future reliability or instantaneous peaks.',
            'Les sources sont les mêmes que dans l’étude antérieure. Les identifiants et dates de mesure sont '
            'nouveaux, mais les périodes de dépôt se chevauchent. Le logiciel sépare les entrées des résultats. '
            'Ces observations liées ne garantissent ni fiabilité future ni respect des pointes instantanées.'
        ), 8.8, 11.6, 10)
        self.canvas.showPage()

    def demand(self):
        tr, fmt = self.tr, self.number
        full, tail = self.audit['complete'], self.audit['partial']
        names = [fmt(c) + ' W' for c in envelope.CAPS]
        series = [full['caps_w'][str(c)] for c in envelope.CAPS]
        self.frame(4, tr('Separate audit', 'Audit distinct'), tr(
            'Which overloads did averages hide?', 'Quels excès les moyennes masquent-elles ?'), tr(
            'On 38 complete days from 7 November to 14 December 2016, we compared each ten-minute average '
            'with the ten recorded one-minute means. A block counts if at least one minute exceeds the limit.',
            'Sur 38 jours complets du 7 novembre au 14 décembre 2016, chaque moyenne de dix minutes est comparée '
            'aux dix moyennes par minute. Un bloc compte dès qu’une minute dépasse le seuil.'
        ))
        self.banner([
            (name + tr('   /   MISSED BY MEAN', '   /   MANQUÉS PAR LA MOYENNE'),
             fmt(100 * m['mean']['missed_blocks'], m['full']['blocks'], 1) + ' %',
             fmt(m['mean']['missed_blocks']) + ' / ' + fmt(m['full']['blocks']) + tr(' affected blocks', ' blocs touchés'))
            for name, m in zip(names, series)
        ])
        self.heading(231, tr('What a ten-minute block can tell us', 'Ce que révèle un bloc de dix minutes'))
        for i, (name, m) in enumerate(zip(names, series)):
            detected, missed = m['mean']['blocks'], m['mean']['missed_blocks']
            require(m['mean']['false_blocks'] == 0 and detected + missed == m['full']['blocks'])
            top, start = 244 + 31*i, self.left + 72
            part = (self.span - 72) * detected / (detected + missed)
            self.text(self.left, top + 15, name, 9.5, True)
            self.box(start, top, part, 22, TEAL)
            self.box(start + part, top, self.span - 72 - part, 22, RUST)
            self.text(start + 9, top + 15, fmt(detected) + tr(' detected', ' détectés'), 9, True, WHITE)
            self.text(start + part + 9, top + 15, fmt(missed) + tr(' missed', ' manqués'), 9, True, WHITE)
        self.paragraph(316, 351, tr(
            'A single maximum per block detected every affected block. To recover duration and excess as well, '
            'keep the count above each chosen limit and the sum of the excesses. The compact file also stores the '
            'mean and maximum. It matched the one-minute totals for both limits.',
            'Le maximum suffit à repérer tous les blocs touchés. Pour conserver aussi la durée et l’excédent, '
            'ajoutez le nombre de minutes au-dessus de chaque seuil et la somme des excédents. Le fichier '
            'compact inclut moyenne et maximum. Il restitue les totaux aux deux seuils.'
        ), 8.8, 11.4)
        self.heading(373, tr('Minute counts and excess energy', 'Durée et énergie excédentaire'))
        rows = []
        for name, m in zip(names, series):
            require(m['full'] == m['envelope'] and m['max_only']['missed_blocks'] == 0
                    and m['max_only']['false_blocks'] == 0)
            rows.append([name, fmt(m['full']['minutes']), fmt(m['mean']['missed_minutes']),
                         fmt(m['mean']['false_minutes']), fmt(Decimal(m['full']['excess_wmin']), 60000, 2),
                         fmt(Decimal(m['mean']['excess_wmin']), 60000, 2)])
        self.table(380, [tr('Limit', 'Seuil'), tr('Over (min)', 'Excès (min)'), tr('Missed (min)', 'Oubli (min)'),
                         tr('False (min)', 'Faux (min)'), tr('Actual kWh', 'Réels (kWh)'),
                         tr('Mean kWh', 'Moy. (kWh)')], rows, 87, 18)
        self.paragraph(451, 484, tr(
            'Missed and false minutes result from applying the block average to all ten minutes. Energy counts '
            'only the portion above the limit. The last column uses block averages.',
            'Les minutes manquées ou signalées à tort résultent de l’application de la moyenne aux dix minutes. '
            'Seule l’énergie au-delà du seuil compte. La dernière colonne utilise les moyennes.'
        ), 8.85, 11.5)
        self.heading(502, tr('Uncompressed storage · bytes', 'Stockage sans compression · octets'))
        storage = full['storage']
        methods = [('full', tr('Every minute', 'Chaque minute')), ('max_only', tr('Maximum', 'Maximum')),
                   ('envelope', tr('Compact, both limits', 'Compact, deux seuils'))]
        rows = [[name, fmt(storage[key]['csv_bytes']), fmt(storage[key]['values_bytes'])] for key, name in methods]
        self.table(510, [tr('Format', 'Format'), tr('CSV with timestamps', 'CSV horodaté'),
                         tr('Values only', 'Valeurs seules')], rows, 184, 17, (2,))
        reduction = fmt((storage['full']['csv_bytes']-storage['envelope']['csv_bytes'])*100,
                        storage['full']['csv_bytes'], 2)
        self.paragraph(595, 628, tr(
            f'The compact CSV uses {reduction}% less space. Keep the originals for new thresholds or the exact '
            'order of readings. No summary establishes subminute peaks or future capacity.',
            f'Le CSV compact réduit le volume de {reduction} %. Gardez les originaux pour changer les seuils ou '
            'retrouver l’ordre des relevés. Ce résumé ne valide ni les pointes brèves ni la capacité future.'
        ), 8.8, 11.5)
        check = self.audit['transfer']
        require(check['passed'])
        cases = list(check['summary'].values())
        n = fmt(sum(r['queries'] for r in cases))
        missed = fmt(sum(r['mean']['false_clear'] for r in cases))
        self.heading(632, tr('Separate test on 4–5 November', 'Essai distinct des 4 et 5 novembre'))
        self.box(self.left, 643, self.span, 51, FOG)
        self.paragraph(658, 692, tr(
            f'In {n} overlapping checks of 30, 60 and 120 minutes, block averages falsely cleared {missed} '
            'windows with modeled extra loads of 0 to 1,000 W. Block maxima matched every one-minute '
            'classification. This checks the archive only.',
            f'Sur {n} vérifications de 30, 60 et 120 minutes qui se chevauchent, les moyennes ont accepté à tort '
            f'{missed} fenêtres avec ajout de 0 à 1 000 W. Les maximums reproduisent tous les verdicts des '
            'relevés à la minute. Ce contrôle ne vaut que pour les archives.'
        ), 8.8, 11.4, 10)
        missing, available = fmt(self.audit['missing_minutes']), fmt(tail['minutes'])
        self.paragraph(710, 744, tr(
            f'We audited {available} minutes on 15 December separately. We left {missing} missing minutes '
            'through 18 December unfilled. The initial meter audit ran before scheduling finished. The '
            'separate window check followed scoring. Neither affects the decision.',
            f'Le 15 décembre, {available} minutes ont été vérifiées à part. Les {missing} minutes manquantes '
            'jusqu’au 18 décembre restent absentes. L’audit initial a précédé la fin de la simulation. '
            'L’essai distinct a suivi l’évaluation. Aucun des deux ne change la décision.'
        ), 8.6, 11.3)
        self.canvas.showPage()


def render(result, audit):
    """Build both language editions from the same verified figures."""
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
    canvas.setTitle('FRONTIER Ω | TEST · Workload decisions / Planification sous incertitude')
    canvas.setAuthor('MONTREAL.AI')
    for french in (False, True):
        pages = Pages(canvas, pdfmetrics, HexColor, A4, result, audit, french)
        pages.decision()
        pages.costs()
        pages.forecasts()
        pages.demand()
    canvas.save()
    return output.getvalue()


def main():
    parser = ArgumentParser(description=__doc__, formatter_class=RawDescriptionHelpFormatter)
    parser.add_argument('output', type=Path, help='new PDF in an existing directory')
    args = parser.parse_args()
    try:
        pdf = render(*_read())
        with args.output.open('xb') as stream:
            stream.write(pdf)
        print(f'{sha256(pdf).hexdigest()}  {args.output}')
    except (ImportError, OSError, TypeError, KeyError, ValueError, RecursionError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
