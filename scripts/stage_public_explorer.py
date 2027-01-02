"""Build the exact public Explorer tree from its release surfaces and editable research sources."""
import argparse
from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
import posixpath
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit

import test_y_portal
import node_edition
import internet_edition
import portable_test
import constitution_editions
import encyclopedia_editions
import encyclopedia_reconstruction
import encyclopedia_edition10
import film_editions
import governance_companion
import millennium_milestone
import committee_milestone
import millennium_fast
import public_edition
import public_gateway
from verify_explorer_snapshot import FILES as ROOT_FILES, Page, verify as verify_snapshot

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from docs.continuity.source import mirror
DOCS = 'docs/stellar-genesis/'
LAB = 'qualification/stellar_genesis/'
STATIC = ('model-en.html', 'model-fr.html', 'model-theme.css', 'model-ui.js', 'capacity-en.png',
          'capacity-fr.png', 'scenario-results.json', 'scenario-results.csv', 'model-verification.json')
MODELS = {name: DOCS + name for name in STATIC}
MODELS.update({'scenarios.json': LAB + 'scenarios.json', 'criteria-en.md': LAB + 'PROSPECTIVE-PLAN.md',
               'criteria-fr.md': LAB + 'PROSPECTIVE-PLAN-FR.md'})
PORTALS = {'index.html': 'en', 'docs.html': 'en', 'worldwide.html': 'en',
           'fr.html': 'fr', 'docs-fr.html': 'fr', 'worldwide-fr.html': 'fr'}
FUNDED = ('mechanisms-en.html', 'mechanisms-fr.html', 'decision.pdf', 'study.pdf', 'mechanisms.sha256')
CONTINUITY_STUDY = (
    'Tokenogenesis-Atlas-EN-FR-Q03.pdf',
    'Tokenogenesis-Executive-EN-Q03.pdf',
    'Tokenogenesis-Executive-FR-Q03.pdf',
    'Tokenogenesis-Register-Q03.csv',
    'Tokenogenesis-Study-EN-Q03.pdf',
    'Tokenogenesis-Study-FR-Q03.pdf',
    'continuity-en.html',
    'continuity-fr.html',
    'continuity.sha256',
    'observatory-en.html',
    'observatory-fr.html',
    'paired.csv',
    'last-promise.png',
    'Tokenogenesis-Public-Research.zip',
    'observatory.sha256',
)
ECONOMIC = FUNDED + CONTINUITY_STUDY + ('index.html', 'fr.html', 'studio-en.html', 'studio-fr.html', 'foundry-en.html', 'foundry-fr.html', 'construction.json')
VALIDATION = ('index.html', 'fr.html', 'studio.css', 'studio.mjs', 'escrow.mjs')
VALIDATION_SOURCE = 'qualification/validation_intelligence/studio/'
DISCOVERY = ('index.html', 'fr.html', 'studio.css', 'studio.mjs', 'reserve.mjs')
DISCOVERY_SOURCE = 'qualification/discovery_transcendence/studio/'
CONTINUITY_SOURCE = 'docs/continuity/'
CONTINUITY = ('552b04f-h41-en.html', '552b04f-h41-fr.html', '552b04f-h41.bin',
              'replay-552b04f.py', 'verify-552b04f.js', 'chapter-1.css', 'card-552b04f.png',
              'wallet-node-r2-h7-en.html', 'wallet-node-r2-h7-fr.html', 'journey-h7.js',
              'journey-h7.css', 'check-h7.js', 'notices-h7.txt', portable_test.ARCHIVE,
              portable_test.VERIFIER, portable_test.CHECKPOINT, 'replay-h7-v1.py')
NODE_R2 = 'SOVEREIGN-OMEGA-NODE-v3.3.3-TEST-r2-linux-x86_64.zip'
NODE_R7 = 'SOVEREIGN-OMEGA-NODE-v3.3.3-TEST-r7-linux-x86_64.zip'
CONTINUITY_HOME = {'index.html': 'wallet-node-r2-h7-en.html', 'fr.html': 'wallet-node-r2-h7-fr.html'}
GENESIS = ('index.html', 'fr.html', 'theme.css', 'home.css', 'manifesto-en.txt', 'release.json',
           'genesis-dawn-720.webp', 'genesis-dawn-1024.webp', 'genesis-dawn.webp',
           '02_Manifesto.pdf', '02_Manifesto.docx', 'Strategic_Vision.pdf',
           'Founding_Overview.md', 'Founding_Overview.pdf',
           'Architecture_of_Possibility_EN.md', 'Architecture_of_Possibility_FR.md',
           'SOVEREIGN_OMEGA_Public_Vision_Kit.zip')
GENESIS_SOURCE = 'docs/genesis-premier/'
DEVELOPERS = ('index.html', 'fr.html', 'developer.css')
SECTIONS = {'test-y': test_y_portal.FILES, 'developers': DEVELOPERS, 'stellar': MODELS, 'tokenogenesis': ECONOMIC, 'validation': VALIDATION, 'discovery': DISCOVERY, 'genesis': GENESIS, 'ecosystem': public_gateway.FILES, 'constitution': constitution_editions.STATIC, 'encyclopedia': encyclopedia_edition10.roster(), 'film': film_editions.STATIC, 'governance': governance_companion.STATIC}
SECTIONS[millennium_fast.ROUTE] = millennium_fast.STATIC
CENTURY_SOURCE = 'research/century_fast/v1/'
CENTURY_PINS = {
    'Century-Fast-Verification-v1.zip': 'c00625e77bc12135ad2f056fd16274bbc57f9be2cc172a23920ec8fa75a5dc4b',
    'Century-Fast.html': '2e472e6b0e540bf169e2fd5a528321d3fc1bb633223fde488cc0b3a9b4b8e571',
    'Century-Fast-EN.pdf': 'f50a8617bd95bd3fef0efad78cb128fac2c462cfae31d2f7ad1aebbba705d1c2',
    'Century-Fast-FR.pdf': 'f1fc374919bdc092aa749d5ac92eb3dfc1a7c67a259c93ec2fee097658ffa1c1',
    'Century-Fast-v1.zip': '564fbb89c4fa154a76d9c56b7a6dac8a1fb8565c6ef8a16dab283951143e28a4',
    'SHA256SUMS.txt': '8ae69c292958049b7ffa3229e693c95acdf00ab64f369b46d5a9096e9584996a',
}
LIVING_SOURCE = 'research/century_fast/living/'
LIVING_SUMS = '4dcfc3cbdfddb4860f14c0b4671400ec307b8b9bba4496da4f2149b3c8a7bc0c'
LIVING_ZIP = '76507bd2a6eb9644f2256d5fd03cb26381375979a8262878fdf51fe834bbc5b7'
FRAMING_SOURCE = 'research/century_fast/framing/'
FRAMING_SUMS = 'e2d9c72587e023c078f0ea8ab68eba8ffa327f6213e0dbc822796d11020e8a0d'
CENTURY_COLLECTION = '2b470686495ab96fb4b54f1258e22b2ddbf54aa0361def29f134b97343390971'
SECTIONS['century'] = ('index.html', 'fr.html', *CENTURY_PINS, 'Living-Frontier.html',
                       'Observatory-EN-FR.pdf', 'Living-Frontier-v1.zip', 'Frontier-Observatory.html',
                       'Framing-EN-FR.pdf', 'Collection.sha256', 'Century-Millennium-1.1.zip')
SECTIONS['node'] = node_edition.FILES
SECTIONS['node-internet'] = internet_edition.FILES
SECTIONS['necessity'] = ('index.html', 'fr.html', 'style.css', 'lab.js', 'en.webp', 'fr.webp',
                         'The-Necessity-Principle.pdf', 'Le-Principe-de-Necessite.pdf')
SECTIONS['foundation'] = ('index.html', 'fr.html', 'light.css', 'verify.js', 'dawn.webp', 'return.webp')
STATIC_PUBLIC_FILES = ROOT_FILES | {f'{section}/{name}' for section, names in SECTIONS.items() for name in names}
SECTIONS['continuity'] = (*CONTINUITY, *CONTINUITY_HOME, NODE_R2, NODE_R7, portable_test.PROOF, mirror.CAR)
STATIC_PUBLIC_FILES.update('continuity/' + name for name in SECTIONS['continuity'])
SECTIONS['productive-economy'] = ('index.html', 'fr.html', 'Restore-H15.html', 'Productive-Economy-EN.pdf', 'Productive-Economy-FR.pdf', 'Evidence.zip', 'SHA256SUMS')
STATIC_PUBLIC_FILES.update('productive-economy/' + name for name in SECTIONS['productive-economy'])
SECTIONS['productive-economy-2'] = (
    'index.html', 'fr.html', 'cover.jpg', 'hero.jpg', 'new.jpg', 'proof.jpg',
    'Economy-II-EN.pdf', 'Economy-II-FR.pdf', 'Proof-56.part0', 'Proof-56.part1', 'SHA256SUMS',
)
STATIC_PUBLIC_FILES.update('productive-economy-2/' + name for name in SECTIONS['productive-economy-2'])
R1_ARTIFACT = 'https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47607369882/artifacts/15969514390'
R2_ARTIFACT = 'https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47609577847/artifacts/15969869207'
ECONOMIC_COPY = {
    'en': {'home': 'index.html', 'switch': 'Français', 'other': 'fr.html', 'back': 'Economic research',
           'title': 'Explore TOKENOGENESIS Ω', 'return': 'SOVEREIGN Ω home',
           'intro': 'Compare ways to compensate validators and fund shared construction. Use the scenarios to see which obligations are covered and which plans should be declined.',
           'scope': 'The Studio models valueless credits. The Foundry models hypothetical USD and links to a separate certified TEST experiment.',
           'studio': 'Open the validator compensation Studio', 'foundry': 'Check construction funding in the Foundry',
           'evidence': 'Qualification evidence', 'native': 'Attested native TEST archive'},
    'fr': {'home': 'fr.html', 'switch': 'English', 'other': 'index.html', 'back': 'Recherche économique',
           'title': 'Explorez TOKENOGENESIS Ω', 'return': 'Accueil SOVEREIGN Ω',
           'intro': 'Comparez des mécanismes de rémunération des validateurs et de financement collectif. Vérifiez quelles obligations sont couvertes et quels projets doivent être écartés.',
           'scope': 'Le Studio modélise des crédits sans valeur. La Forge utilise des dollars américains hypothétiques et donne accès à une expérience TEST certifiée distincte.',
           'studio': 'Ouvrir le Studio de rémunération des validateurs', 'foundry': 'Vérifier le financement dans la Forge',
           'evidence': 'Preuves de qualification', 'native': 'Archive TEST native attestée'},
}


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def read_file(root, relative):
    path = root / relative
    check(path.is_file() and path.resolve() == root.resolve() / relative,
          f'public input is missing or is a symbolic link: {relative}')
    return path.read_bytes()


def insert_nav(page, link):
    headers = list(re.finditer(r'<header\b[^>]*>.*?</header>', page, re.S))
    check(len(headers) == 1 and headers[0].group().count('</nav>') == 1, 'expected one header navigation')
    header = headers[0]
    return page[:header.start()] + header.group().replace('</nav>', ' ' + link + '</nav>') + page[header.end():]


def replace_link(page, old, new):
    target = f'href="{old}"'
    check(page.count(target) == 1, f'expected one explicit model source: {old}')
    return page.replace(target, f'href="{new}"', 1)


def absolute_alternate(page, directory=''):
    return re.sub(r'(<link rel="alternate" hreflang="(?:en|fr)" href=")([^:/"]+\.html")',
                  lambda match: match[1] + public_gateway.SITE + directory + match[2], page)


def economic_pages(root):
    from cryptogenesis.codec import canonical
    from qualification.tokenogenesis import productive_cli, productive_study, studio, study

    evidence = 'docs/evidence/tokenogenesis/'
    availability = study.qualification(json.loads(read_file(root, evidence + 'availability-r1/freeze.json')))
    construction = productive_study.confirm(json.loads(read_file(root, evidence + 'productive-r2/freeze.json')))
    files = {'construction.json': canonical(construction) + b'\n'}
    for name in FUNDED + CONTINUITY_STUDY:
        files[name] = read_file(root, evidence + 'mechanisms/' + name)
    for lang, copy in ECONOMIC_COPY.items():
        label = 'Durée du financement et droits acquis' if lang == 'fr' else 'Funding duration and earned rights'
        other = 'en' if lang == 'fr' else 'fr'
        home, artifact = copy['home'], copy['evidence']
        files[home] = f'''<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{copy['title']}</title><link rel="stylesheet" href="../style.css"></head>
<body><header class="mast"><div class="wrap"><nav aria-label="SOVEREIGN Ω"><a href="../{home}">{copy['return']}</a>
<a href="{copy['other']}" lang="{other}">{copy['switch']}</a></nav></div></header>
<main class="wrap"><section class="vision-section"><h1>{copy['title']}</h1><p>{copy['intro']}</p><p>{copy['scope']}</p>
<div class="vision-engines"><article class="vision-card"><h2>TOKENOGENESIS Ω · 03</h2>
<p><a class="button" href="observatory-{lang}.html">{"Observatoire économique" if lang == "fr" else "Economic Observatory"}</a></p>
<p><a href="continuity-{lang}.html">{"Qui paie le dernier engagement?" if lang == "fr" else "Who pays for the last promise?"}</a></p>
<a href="Tokenogenesis-Executive-{lang.upper()}-Q03.pdf">{"Note au fondateur" if lang == "fr" else "Founder’s brief"}</a> ·
<a href="Tokenogenesis-Study-{lang.upper()}-Q03.pdf">{"Étude" if lang == "fr" else "Study"}</a> ·
<a href="Tokenogenesis-Atlas-EN-FR-Q03.pdf">Atlas</a> · <a href="Tokenogenesis-Register-Q03.csv">CSV</a> ·
<a href="continuity.sha256">SHA-256</a></article>
<article class="vision-card"><h2>TOKENOGENESIS Ω · 2026-12-31</h2>
<p><a href="mechanisms-{lang}.html">{label}</a></p><a href="decision.pdf">PDF · EN / FR</a>
<a href="study.pdf">{"Étude" if lang == "fr" else "Research"}</a> · <a href="mechanisms.sha256">SHA-256</a></article>
<article class="vision-card"><h2>TOKENOGENESIS Ω Studio</h2>
<p><a href="studio-{lang}.html">{copy['studio']}</a></p><a href="{R1_ARTIFACT}">{artifact} R1</a></article>
<article class="vision-card"><h2>Foundry Ω</h2><p><a href="foundry-{lang}.html">{copy['foundry']}</a></p>
<a href="{R2_ARTIFACT}">{artifact} R2</a></article></div></section></main></body></html>'''.encode()
        page = studio.render(availability, lang)
        navigation = (f'<p><a href="{home}">{copy["back"]}</a> · '
                      f'<a href="studio-{other}.html" lang="{other}">{copy["switch"]}</a></p>')
        files[f'studio-{lang}.html'] = page.replace('<main>', '<main>' + navigation, 1).encode()
        page = productive_cli.render(construction, lang)
        page, count = re.subn(r'href="data:application/json;base64,[A-Za-z0-9+/=]+"', 'href="construction.json"', page)
        check(count == 1, 'expected one construction evidence export')
        page, count = re.subn(r'<a href="native/jobs.json">[^<]+</a><a href="receipts/keyless-recovery.json">[^<]+</a>',
                              f'<a href="{R2_ARTIFACT}">{copy["native"]}</a>', page)
        check(count == 1, 'expected the native archive evidence links')
        page = page.replace('<header>', f'<header><a href="{home}">{copy["back"]}</a> ', 1)
        files[f'foundry-{lang}.html'] = page.encode()
    return files


def criteria(raw, lang):
    """The registered plain Markdown has titles, paragraphs and two lists."""
    sections = []
    for block in raw.decode('utf-8').strip().split('\n\n'):
        lines = block.splitlines()
        if block.startswith('# '):
            sections.append('<h2>' + escape(block[2:]) + '</h2>')
        elif block.startswith('## '):
            sections.append('<h3>' + escape(block[3:]) + '</h3>')
        elif block.startswith('1. '):
            rows = []
            for index, line in enumerate(lines, 1):
                prefix = f'{index}. '
                check(line.startswith(prefix), 'criteria must preserve registered numbering')
                rows.append('<li>' + escape(line[len(prefix):]) + '</li>')
            sections.append('<ol>' + ''.join(rows) + '</ol>')
        elif block.startswith('- '):
            check(all(line.startswith('- ') for line in lines), 'invalid criteria list')
            sections.append('<ul>' + ''.join('<li>' + re.sub(r'\*([^*]+)\*', r'<em>\1</em>', escape(line[2:])) + '</li>' for line in lines) + '</ul>')
        else:
            sections.append('<p>' + escape(block) + '</p>')
    label = 'Registered criteria (Markdown)' if lang == 'en' else 'Critères de qualification (Markdown)'
    en = '' if lang == 'en' else ' · <a href="criteria-en.md" lang="en">Texte original anglais</a>'
    return (f'<section id="prospective-criteria">' + ''.join(sections)
            + f'<p><a href="criteria-{lang}.md" download>{label}</a>{en}</p></section>')


def founding_navigation(page, home, lang, release, stable=False):
    """Group existing navigation destinations inside a native disclosure on the public home."""
    other, other_lang = ('fr.html', 'fr') if lang == 'en' else ('index.html', 'en')
    software = ('Download GENESIS ∞' if lang == 'en' else 'Télécharger GENESIS ∞') if stable else ('Download TEST software' if lang == 'en' else 'Télécharger le logiciel TEST')
    edition = 'v1.0.0' if stable else 'TEST'
    lang_label = 'Français' if lang == 'en' else 'English'
    match = re.search(r'(<nav aria-label="[^"]+">)(.*?)</nav>', page, re.S)
    check(match is not None, 'expected root navigation')
    original = match.group(2)
    other_link = f'<a href="{other}" hreflang="{other_lang}" lang="{other_lang}">{lang_label}</a>'
    genesis_link = f'<a href="genesis/{home}">GENESIS · Premier</a>'
    check(other_link in original and genesis_link in original, 'expected both publication and language routes')
    vision_kit = 'Archived Vision Kit (ZIP)' if lang == 'en' else 'Trousse de vision archivée (ZIP)'
    secondary = original.replace(other_link, '').replace(genesis_link, '').strip()
    secondary += f' <a href="genesis/SOVEREIGN_OMEGA_Public_Vision_Kit.zip" download>{vision_kit}</a>'
    nav = (f'{match.group(1)}<a class="home-genesis" href="genesis/{home}">Genesis</a>'
           f'<a href="{release}" aria-label="{edition} · {software}">{edition}</a>'
           f'<a href="{other}" hreflang="{other_lang}" lang="{other_lang}" aria-label="{other_lang.upper()} · {lang_label}">{other_lang.upper()}</a>'
           f'<details class="home-menu"><summary>Menu</summary><div>{secondary}</div></details></nav>')
    return page[:match.start()] + nav + page[match.end():]


def describe_page(page, description):
    """Keep the live summary and social preview in sync without changing the archived input."""
    return re.sub(r'(<meta (?:name="description"|property="og:description") content=")[^"]*',
                  lambda match: match[1] + escape(description), page)


def test_room(lang):
    """Permanent entry point for an explicitly identified, retired TEST history."""
    en = lang == 'en'
    room = 'de26b7c66b902a963454ce3c52a9e0f5dfd4debaa57a2829bc28e322209221a8'
    root = 'bafkreihbr2knjdmplkm4pp75wv7jmjweci4hshs5pob4ds66faejsgieai'
    tx = 'e05659c9eb12283feaf7d7e07f50d73a1016c581c62ecf67898114329e0d864c'
    base = f'https://sovereign-room.montrealai.chatgpt.site/?{lang}#'
    status = 'Browser TESTnet · Read only' if en else 'Réseau TEST dans le navigateur · Lecture seule'
    title = 'SOVEREIGN Ω · Community TESTnet' if en else 'SOVEREIGN Ω · Réseau TEST communautaire'
    subtitle = 'Follow a payment from start to finish' if en else 'Suivez un paiement de bout en bout'
    opening = ('Live participation is paused. The original room and its receipts remain available.'
               if en else 'La participation en direct est suspendue. La salle initiale et ses reçus restent accessibles.')
    labels = (('TEST received', 'Payment + fee', 'TEST remaining') if en else
              ('TEST reçus', 'Paiement + frais', 'TEST restants'))
    figures = ''.join(f'<div><dt>{label}</dt><dd>{amount}</dd></div>'
                      for label, amount in zip(labels, (100, '7 + 9', 84)))
    copy = ('A wallet received 100 TEST, sent 7 to Bob and paid a fee of 9. The remaining balance was 84 TEST. '
            'Check all three validator signatures in your browser. No account or download required.'
            if en else
            'Un portefeuille a reçu 100 TEST, puis a envoyé 7 TEST à Bob et payé 9 TEST de frais. Solde final de 84 TEST. '
            'Vérifiez les trois signatures de validation dans votre navigateur, sans compte ni installation.')
    warning = ('This single-host room stopped at block 5. Joining and payments are closed. TEST has no monetary value.'
               if en else
               'Cette salle sur un seul hôte s’est arrêtée au bloc 5. Les inscriptions et les paiements sont fermés. Les TEST n’ont aucune valeur monétaire.')
    verify = 'Verify block 5' if en else 'Vérifier le bloc 5'
    history = 'Explore all five blocks' if en else 'Explorer les cinq blocs'
    return (f'<section id="test-room" class="vision-card" aria-labelledby="test-room-title">'
            f'<p class="eyebrow">{status}</p><h2 id="test-room-title">{title}</h2>'
            f'<p>{opening}</p><h3>{subtitle}</h3>'
            f'<dl class="vision-release-metrics" aria-label="TEST">{figures}</dl>'
            f'<p>{copy}</p><div class="actions">'
            f'<a class="button primary" rel="noreferrer" href="{base}receipt/{room}/{root}/{tx}">{verify}</a>'
            f'<a class="button secondary" rel="noreferrer" href="{base}room/{room}">{history}</a>'
            f'</div><p>{warning}</p></section>')


def testnet_language(lang, anchor):
    other, code, label = ('fr.html', 'fr', 'Français') if lang == 'en' else ('index.html', 'en', 'English')
    return f'<a class="button secondary" href="{other}#{anchor}" lang="{code}" hreflang="{code}">{label}</a>'


def light_testnet_preview(lang):
    """Keep Community TEST 00001 distinct from the retired single-host room."""
    en = lang == 'en'
    status = 'Public participation on hold' if en else 'Participation publique suspendue'
    description = (
        'Community TEST 00001 has its own history and 10,000 TEST with no monetary value. '
        'The archived room belongs to a different network. Its receipts cannot confirm a LIGHT payment.'
        if en else
        'Community TEST 00001 possède son propre historique et 10 000 TEST sans valeur monétaire. '
        'La salle archivée appartient à un autre réseau. Ses reçus ne confirment aucun paiement LIGHT.')
    pending = (
        'Waiting for a grant or payment? Keep the original request ID and your wallet data. '
        'Do not submit again. Never share your recovery code.'
        if en else
        'Vous attendez un versement ou un paiement ? Conservez l’identifiant de la demande initiale et les données '
        'du portefeuille. Ne répétez pas la demande. Ne communiquez jamais votre code de récupération.')
    evidence = 'Follow qualification' if en else 'Suivre la qualification'
    return (f'<section id="light-testnet" class="vision-card" aria-labelledby="light-testnet-title">'
            f'<p class="eyebrow">{status}</p><h2 id="light-testnet-title">SOVEREIGN Ω · LIGHT TESTNET</h2>'
            f'<p>{description}</p><p>{pending}</p><div class="actions">'
            f'<a class="button secondary" href="https://github.com/MontrealAI/CRYPTOGENESIS/issues/188">{evidence}</a>'
            + testnet_language(lang, 'light-testnet') + '</div></section>')


def constitutional_testnet_preview(lang):
    """Display the final TESTnet's approved name without a live-network action."""
    en = lang == 'en'
    status = 'Private TEST-Y · Public participation closed' if en else 'TEST-Y privé · Participation publique fermée'
    title = '🌌♾️ SOVEREIGN Ω v8.8.8 — CONSTITUTIONAL TESTNET'
    description = (
        'TEST-Y reached block 15 after a cold restart on one private host. Verify its signed history '
        'in your browser. The four validators share administration. No public enrollment or payments. '
        'One billion TEST have no monetary value. The v3.3.3 qualification, Community TEST 00001 and real SOV remain separate.'
        if en else
        'TEST-Y a atteint le bloc 15 après le redémarrage à froid d’un hôte privé. Vérifiez son historique signé '
        'dans votre navigateur. Les quatre validateurs relèvent d’une même administration. Les inscriptions et paiements '
        'publics sont fermés. Le milliard de TEST est sans valeur monétaire. La qualification v3.3.3, Community TEST 00001 '
        'et le SOV réel restent distincts.')
    route = 'test-y/' + ('index.html' if en else 'fr.html')
    visit = 'Verify the 15 blocks' if en else 'Vérifier les 15 blocs'
    evidence = 'Follow qualification' if en else 'Suivre la qualification'
    standard = ('Qualification is non-negotiable.' if en else 'La qualification est non négociable.')
    requirements = (
        'Demonstrated constitutional integrity, cryptographic resilience, operational continuity and full '
        'qualification of SOVEREIGN Ω NODE ∞ and SOVEREIGN Ω WALLET ∞.'
        if en else
        'Intégrité constitutionnelle, résilience cryptographique, continuité opérationnelle et qualification '
        'complète de SOVEREIGN Ω NODE ∞ et de SOVEREIGN Ω WALLET ∞, démontrées par des preuves.')
    vision = (
        'Beyond Quantum Resistance. Toward Superintelligent Cryptographic Resilience.'
        if en else
        'Au-delà de la résistance quantique. Vers une résilience cryptographique superintelligente.')
    motto = 'One Genesis. Infinite Evolution.' if en else 'Une Genèse. Une évolution infinie.'
    return (f'<section id="constitutional-testnet" class="vision-card" aria-labelledby="constitutional-testnet-title">'
            f'<p class="eyebrow">{status}</p><h2 id="constitutional-testnet-title">{title}</h2>'
            f'<p>{description}</p><p><strong>{standard}</strong> {requirements}</p>'
            f'<p>{vision}</p><p>{motto}</p><div class="actions">'
            f'<a class="button secondary" href="{route}">{visit}</a>'
            f'<a class="button secondary" href="https://github.com/MontrealAI/CRYPTOGENESIS/issues/188">{evidence}</a>'
            f'<a class="button secondary" href="constitution/{constitution_editions.route(lang)}">{constitution_editions.label(lang)}</a>'
            + testnet_language(lang, 'constitutional-testnet') + '</div></section>')


def founding_edition_hero(page, home, lang, old_release, stable_release=None):
    """Apply the current publication to the live hero while retaining the archived release page."""
    try_test = 'Try the valueless testnet' if lang == 'en' else 'Essayer le réseau d’essai sans valeur'
    explore = 'Explore the vision' if lang == 'en' else 'Découvrir la vision'
    read = 'Read the founding vision' if lang == 'en' else 'Lire la vision fondatrice'
    download = 'Download the vision kit (ZIP)' if lang == 'en' else 'Télécharger la trousse (ZIP)'
    old_actions = (f'<a class="button primary" href="{old_release}">{try_test}</a>'
                   f'<a class="button secondary" href="#frontier-title">{explore}</a>')
    new_actions = (f'<a class="button primary" href="genesis/{home}">{read}</a>'
                   f'<a class="button secondary" href="genesis/SOVEREIGN_OMEGA_Public_Vision_Kit.zip" download>{download}</a>')
    if stable_release:
        label = 'Download GENESIS ∞' if lang == 'en' else 'Télécharger GENESIS ∞'
        new_actions = (f'<a class="button primary" href="{stable_release}">{label}</a>'
                       f'<a class="button secondary" href="genesis/{home}">{read}</a>')
    visit = 'Explore TEST-Y · 15 blocks' if lang == 'en' else 'Explorer TEST-Y · 15 blocs'
    new_actions = f'<a class="button primary" href="test-y/{home}">{visit}</a>' + new_actions.replace(
        'class="button primary"', 'class="button secondary"')
    verify = 'Verify SOVEREIGN yourself' if lang == 'en' else 'Vérifiez SOVEREIGN vous-même'
    new_actions += f'<a class="button secondary" href="continuity/{home}">{verify}</a>'
    new_actions += f'<a class="button secondary" href="constitution/{constitution_editions.route(lang)}">{constitution_editions.label(lang)}</a>'
    new_actions += f'<a class="button secondary" href="encyclopedia/{encyclopedia_editions.route(lang)}">{encyclopedia_editions.label(lang)}</a>'
    new_actions += f'<a class="button secondary" href="film/{film_editions.route(lang)}">{film_editions.label(lang)}</a>'
    new_actions += f'<a class="button secondary" href="governance/{governance_companion.route(lang)}">{governance_companion.label(lang)}</a>'
    new_actions += f'<a class="button secondary" href="governance/{millennium_milestone.route(lang)}">MILLENNIUM Ω</a>'
    new_actions += f'<a class="button secondary" href="governance/{committee_milestone.route(lang)}">COMMITTEE Ω</a>'
    net_label = 'NODE ∞ · Internet edition' if lang == 'en' else 'NODE ∞ · Édition Internet'
    new_actions += f'<a class="button secondary" href="node-internet/{home}">{net_label}</a>'
    node_label = 'NODE ∞ · Check a receipt' if lang == 'en' else 'NODE ∞ · Vérifier un reçu'
    new_actions += f'<a class="button secondary" href="node/{home}">{node_label}</a>'
    new_actions += f'<a class="button secondary" href="century/{governance_companion.route(lang)}">CENTURY Ω × FAST TAKEOFF Ω</a>'
    new_actions += '<a class="button secondary" href="#light-testnet">LIGHT TESTNET</a>'
    constitutional_label = 'Constitutional TESTnet' if lang == 'en' else 'TESTnet constitutionnel'
    new_actions += f'<a class="button secondary" href="#constitutional-testnet">{constitutional_label}</a>'
    room_label = 'Archived TEST room' if lang == 'en' else 'Salle TEST archivée'
    new_actions += f'<a class="button secondary" href="#test-room">{room_label}</a>'
    check(page.count(old_actions) == 1, 'expected the opening vision actions')
    page = page.replace(old_actions, new_actions, 1)
    archived_title = ('SOVEREIGN Ω Blockchain — A Civilization of Possibility' if lang == 'en'
                      else 'Blockchain SOVEREIGN Ω — Une civilisation de possibilités')
    edition_title = ('SOVEREIGN Ω — The Birth of a Sovereign Economy' if lang == 'en'
                     else 'SOVEREIGN Ω — La naissance d’une économie souveraine')
    page = page.replace(archived_title, edition_title)
    art = 'genesis/genesis-dawn.webp'
    alt = ('A golden sunrise lights a terraced city of observatories, gardens and bridges under a violet sky.'
           if lang == 'en' else
           'Sous un ciel violet, le soleil levant éclaire une cité en terrasses, ses observatoires, ses jardins et ses ponts.')
    image = (f'<img src="{art}" width="1550" height="872" alt="{alt}" '
             'srcset="genesis/genesis-dawn-720.webp 720w, genesis/genesis-dawn-1024.webp 1024w, '
             f'{art} 1550w" sizes="(min-width: 76rem) 42rem, 90vw" fetchpriority="high">')
    # Keep the title, artwork and reading paths together before the supporting copy on small screens.
    hero = re.compile(r'<div class="vision-hero-grid"><div class="vision-copy">'
                      r'(?P<heading>.*?<p class="vision-subtitle">.*?</p>)'
                      r'(?P<tagline><p class="vision-tagline">.*?</p>)'
                      r'(?P<support>.*?)<div class="actions">(?P<actions>.*?)</div></div>'
                      r'<figure class="vision-art"><img src="sovereign-civilization\.webp"[^>]+></figure></div>', re.S)
    release_line = (('GENESIS ∞ v1.0.0 · Native SOV' if lang == 'en' else 'GENESIS ∞ v1.0.0 · SOV natif')
                    if stable_release else '')
    if stable_release:
        words = public_gateway.COPY[lang]
        page = describe_page(page, f'{release_line}. {words["sov"]} {words["sov_access"]}')
    match = hero.search(page)
    check(match is not None, 'expected the archived hero composition')
    edition = f'<p class="home-edition">{release_line}</p>' if release_line else ''
    replacement = (f'<div class="home-feature"><div class="home-heading">{match["heading"]}{edition}</div>'
                   f'<figure class="vision-art">{image}</figure><div class="home-reading">'
                   f'{match["tagline"]}<div class="actions">{match["actions"]}</div></div>'
                   f'<div class="home-support">{match["support"]}</div></div>')
    replacement += light_testnet_preview(lang) + constitutional_testnet_preview(lang) + test_room(lang)
    page = page[:match.start()] + replacement + page[match.end():]
    page = page.replace('<link rel="stylesheet" href="style.css">',
                        '<link rel="stylesheet" href="style.css"><link rel="stylesheet" href="genesis/home.css">', 1)
    page = page.replace('https://montrealai.github.io/CRYPTOGENESIS/sovereign-civilization.webp',
                        f'https://montrealai.github.io/CRYPTOGENESIS/{art}')
    page = page.replace('property="og:image:width" content="1672"', 'property="og:image:width" content="1550"')
    page = page.replace('<meta property="og:image:height" content="941">',
                        f'<meta property="og:image:height" content="872">\n<meta property="og:image:alt" content="{alt}">')
    return page


def current_payment_example(page, lang, previous, downloads):
    """Lead with the published exercise and retain reproducible RC.13 instructions."""
    en = lang == 'en'
    marker = f'<div class="actions"><a class="button primary" href="{previous}">'
    check(page.count(marker) == 1, 'expected a single RC.13 build action')
    start = page.index(marker)
    end = page.index('</div>', start) + len('</div>')
    sample = page.index('id="build-path-1"', end)
    first, last = page.index('<p>', sample), page.index('</article>', sample)
    historical = page[page.index('</p>', first) + 4:last]
    archive = 'RC.13 · Reproduce the earlier TEST exercise' if en else 'RC.13 · Reproduire l’exercice TEST historique'
    practice = 'Try a local payment' if en else 'Effectuer un paiement local'
    description = ('Send TEST units between two disposable accounts on Linux. Verify the receipt on your own machine.'
                   if en else 'Transférez des unités TEST entre deux comptes temporaires sous Linux. Vérifiez le reçu sur votre appareil.')
    current = public_gateway.link(public_gateway.participation_guide(lang, '#first-test'), practice, 'vision-entry-link')
    actions = (f'<div class="actions"><a class="button primary" href="{downloads}#verification">'
               + ('Verify GENESIS ∞' if en else 'Vérifier GENESIS ∞') + '</a></div>')
    return (page[:start] + actions + f'<details class="gateway-history"><summary>{archive}</summary>'
            + page[start:end] + historical + '</details>' + page[end:first]
            + f'<p>{description}</p>' + current + page[last:])


def current_documentation(page, lang, links):
    """Update the entry points without modifying the historical documentation bundle."""
    en = lang == 'en'
    alternate, other, label = ('docs-fr.html', 'fr', 'Français') if en else ('docs.html', 'en', 'English')
    nav = (f'<a href="{alternate}" hreflang="{other}" lang="{other}" aria-label="{label}">{other.upper()}</a>'
           f'<details class="guide-menu"><summary>Menu</summary><div>{links}</div></details>')
    page, count = re.subn(r'(<nav\b[^>]*>).*?</nav>', lambda match: match[1] + nav + '</nav>',
                          page, count=1, flags=re.S)
    check(count == 1, 'expected the documentation menu')
    topics = (
        ('start', '#sov', 'Start here', 'Commencer',
         'What is SOV and when can I use it?', 'Qu’est-ce que le SOV et quand pourrai-je l’utiliser ?'),
        ('quick-start', '#first-test', 'Try a local payment', 'Effectuer un paiement local',
         'Send TEST units and verify the receipt.', 'Envoyez des unités TEST et vérifiez le reçu.'),
        ('install', '#native', 'Install a desktop wallet', 'Installer le portefeuille sur ordinateur',
         'Check requirements for Linux, macOS or Windows.', 'Consultez les prérequis pour Linux, macOS ou Windows.'),
        ('wallet', '#browser', 'Use the browser wallet', 'Utiliser le portefeuille dans le navigateur',
         'Sign locally and use the relay for public requests.', 'Signez sur votre appareil et utilisez le relais pour les requêtes publiques.'),
        ('verify', '#verify', 'Verify your download', 'Vérifier un téléchargement',
         'Check the publisher, checksums and files.', 'Vérifiez l’éditeur, les empreintes et les fichiers.'),
        ('release', '#native', 'Platform requirements', 'Configuration requise',
         'Check dependencies and first launch on your device.', 'Vérifiez les dépendances et la première ouverture.'),
        ('money', '#sov', 'Native SOV', 'SOV natif',
         'Read the proposed monetary rules and check network status.', 'Consultez les règles monétaires proposées et l’état du réseau.'),
    )
    for topic, fragment, title, title_fr, description, description_fr in topics:
        target = public_gateway.participation_guide(lang, fragment)
        entry = (f'<li data-topic="{topic}"><a href="{target}"><strong>{title if en else title_fr}</strong>'
                 f'<span>{description if en else description_fr}</span></a></li>')
        page, count = re.subn(f'<li data-topic="{topic}">.*?</li>', entry, page)
        check(count == 1, f'expected one documentation entry for {topic}')
    return page


def current_build_links(page, lang):
    """Use maintained instructions for new applications. Preserve the pinned examples for replay."""
    en = lang == 'en'
    archived = []
    for topic, label in (('developers', 'Developers' if en else 'Développement'),
                         ('agents', 'Agents')):
        path = f'docs/BUILD-AND-AGENTS-{lang.upper()}.md'
        target = f'{path}#{topic}'
        pattern = rf'href="([^"]+/blob/[0-9a-f]{{40}}/{re.escape(target)})"(?: data-repo-source="{re.escape(path)}")?'
        original = re.findall(pattern, page)
        check(len(original) == 1, f'expected a pinned {topic} guide')
        archived.append(public_gateway.link(original[0], label))
        page = re.sub(pattern, f'href="{public_gateway.REPO}/blob/main/{target}"', page, count=1)
    marker = '<details class="gateway-history"><summary>'
    check(marker in page, 'expected an archive for the original development guides')
    end = page.index('</summary>', page.index(marker)) + len('</summary>')
    return page[:end] + '<p>RC.13 · ' + ' · '.join(archived) + '</p>' + page[end:]


def deployment_center(page, lang, links, software):
    """Present the current distribution before the preserved operator reference."""
    en = lang == 'en'
    words, routes = public_gateway.COPY[lang], public_gateway.ROUTES[lang]
    download = 'ecosystem/' + routes['downloads']
    alternate, other, label = ('worldwide-fr.html', 'fr', 'Français') if en else ('worldwide.html', 'en', 'English')
    docs = 'docs.html' if en else 'docs-fr.html'
    top = (f'<a class="wordmark" href="{words["home"]}"><span aria-hidden="true">Ω</span> SOVEREIGN</a>'
           f'<nav aria-label="{words["nav"]}"><a href="{alternate}" lang="{other}" hreflang="{other}" '
           f'aria-label="{label}">{other.upper()}</a><details class="guide-menu"><summary>Menu</summary>'
           f'<div><a href="{docs}">Documentation</a> {links}</div></details></nav>')
    page, found = re.subn(r'<span class="wordmark">.*?</nav>', lambda m: top, page, count=1)
    check(found == 1, 'expected the worldwide navigation')
    intro = ('Choose the GENESIS ∞ wallet or validator, verify the software and check network access.'
             if en else 'Choisissez le portefeuille ou le validateur GENESIS ∞, vérifiez le logiciel et consultez les conditions d’accès au réseau.')
    page = page.replace('</head><body>', f'<meta name="description" content="{intro}">'
                        '<link rel="stylesheet" href="ecosystem/gateway.css"></head><body class="docs deployment">', 1)
    wallet = 'Get a wallet' if en else 'Obtenir un portefeuille'
    validator = 'Get the Linux validator' if en else 'Obtenir le validateur Linux'
    verification = 'Verify the release' if en else 'Vérifier la version'
    scope = ('Running a validator requires an authorized role and a verified network profile. Public enrollment is closed.'
             if en else 'Pour exploiter un validateur, il faut un rôle autorisé et un profil réseau vérifié. Les inscriptions publiques sont fermées.')
    archive = 'TEST operator archive' if en else 'Archives des exploitants TEST'
    instructions = ('Use RC.13 only for the controlled TEST network assigned by your operator. The guides and offline kit below cover earlier TEST releases.'
                    if en else 'Utilisez la RC.13 uniquement pour le réseau TEST contrôlé désigné par votre exploitant. Les guides et la trousse hors ligne ci-dessous concernent les anciennes versions TEST.')
    pdf = 'TEST field guide (PDF)' if en else 'Guide de terrain TEST (PDF)'
    kit = 'Offline TEST kit (ZIP)' if en else 'Trousse TEST hors ligne (ZIP)'
    current = (f'<section class="stable-release" aria-labelledby="stable-release">'
               f'<h2 id="stable-release">{escape(software["title"])}</h2>'
               f'<p><strong>{words["sov"]}</strong> {words["sov_access"]}</p>'
               f'<p class="stable-actions"><a class="stable-primary" href="{download}#wallets">{wallet}</a>'
               f'<a class="stable-secondary" href="{download}#validator">{validator}</a></p>'
               f'<p>{scope}</p><p><a href="{download}#verification">{verification}</a> · '
               f'<a href="ecosystem/{routes["status"]}#genesis">{words["sov_status"]}</a></p></section>'
               f'<h2 id="test-archive">{archive}</h2><p>{instructions}</p>'
               f'<p><a href="worldwide-operator-field-guide.pdf">{pdf}</a> · '
               f'<a href="worldwide-operator-kit.zip" download>{kit}</a></p>')
    # Keep the original Ubuntu guide, kit and receipts together, without a blanket RC.13 recommendation.
    start = page.index('</h1>') + len('</h1>')
    first = page.index('<a href=', start)
    check('RC.13' in page[start:first] and '</p>' not in page[start:first], 'unexpected operator introduction')
    return page[:start] + current + '<p>' + page[first:]


def observer_kit(original, delta):
    # Reproduce the uncommissioned #198 build from 858c6a7. Keep r2 intact.
    # Only the changed entries are stored again. No extraction or execution.
    from io import BytesIO
    from zipfile import ZipFile, ZipInfo
    if (sha256(original).hexdigest() != '66c3e1a8b9f2cd1fc60f50048a9d88232040be845309c55e627e682ed3b423f0'
            or sha256(delta).hexdigest() != '85a0c8660bae73fccbcc08ec9746d4cb9c85ab58c683ae081f16bea701924ba4'):
        raise ValueError('continuity digest mismatch for NODE inputs')
    out = BytesIO()
    with ZipFile(BytesIO(original)) as old, ZipFile(BytesIO(delta)) as updated, ZipFile(out, 'w') as kit:
        for name in sorted(set(old.namelist()) | set(updated.namelist())):
            item = ZipInfo(name)
            item.create_system = 3
            item.external_attr = 0o100600 << 16
            kit.writestr(item, (updated if name in updated.NameToInfo else old).read(name))
    return out.getvalue()


def continuity_pages(root):
    # Keep chapter URLs and verifier bytes stable. Only the homepage aliases advance.
    files = {name: read_file(root, CONTINUITY_SOURCE + name) for name in CONTINUITY}
    portable = portable_test.export(files[portable_test.ARCHIVE])
    files[portable_test.PROOF] = portable[portable_test.PROOF]
    proof_cid, files[mirror.CAR] = mirror.export({mirror.PROOF:files[portable_test.PROOF]})
    if proof_cid != 'bafybeihprdjdsgj22ygveqou3wcwcs74gx3wbeqb542j2q4spr3lbi27ym':
        raise ValueError('continuity digest mismatch for proof CID')
    files[NODE_R2] = b''.join(read_file(root, CONTINUITY_SOURCE + f'node-r2/part-{i:02d}') for i in range(6))
    files[NODE_R7] = observer_kit(files[NODE_R2], read_file(root, CONTINUITY_SOURCE + 'source/node-r7-delta.zip'))
    pins = {
        NODE_R7: '5b67a87ac725fa5f40ba2fdde3d37d629cc8c2943517ce9a917f9d1085d01bbb',
        portable_test.PROOF: '464c929f59d206f8088e0bb8ecc79d603b9618734180b1e9d860c4bbc5775e14',
        mirror.CAR: '0a9914b0f145da8c57edabec7b444ba24620d113af6f3e3b59f4ef6e92a2b47c',
        portable_test.CHECKPOINT: portable_test.FIRST,
        portable_test.VERIFIER: '9d4bf9a8ccd81961c83a00fc9c5219fda54b2b8e2433842678c8e1b4f28e461c',
        'replay-h7-v1.py': '85000236626ff3a6181c4458ee624227778026ecf807d4a5bb2e92f118d22624',
        NODE_R2: '66c3e1a8b9f2cd1fc60f50048a9d88232040be845309c55e627e682ed3b423f0',
        'SOVEREIGN-WALLET-NODE-r2-h7-TEST.zip': '78ed3156dccd6386db92c3797131355d38e241d548aa7cbc1fb49fa9bbc5f151',
        'check-h7.js': '650dfa07876702f4161fa080f3803b0da25880b0a4a888826759e6d737621788',
    }
    for name, pin in pins.items():
        if sha256(files[name]).hexdigest() != pin:
            raise ValueError(f'continuity digest mismatch for {name}')
    for home, chapter in CONTINUITY_HOME.items():
        files[home] = files[chapter]
    return {'continuity/' + name: raw for name, raw in files.items()}


def expected(root=ROOT):
    files = _without_millennium_fast(root)
    millennium_fast.publish(Path(root), read_file, files)
    return files


def _without_millennium_fast(root=ROOT):
    root = Path(root)
    files = {name: read_file(root, 'explorer/' + name) for name in ROOT_FILES}
    state, release, atlas = public_gateway.load(root, read_file)
    edition, edition_files = public_edition.load(root, read_file, state['founding_software'])
    current = release['release_url']
    stable_published = state['founding_software']['status'] == 'published'
    short_release = release['release'].split('-')[-1].upper()
    files.update({'constitution/'+name: raw for name, raw in constitution_editions.publish(root, read_file).items()})
    files.update({'encyclopedia/'+name: raw for name, raw in encyclopedia_reconstruction.preserve_audited(encyclopedia_editions.publish(root, read_file)).items()})
    files.update({'encyclopedia/'+name: raw for name, raw in encyclopedia_edition10.historical(
        encyclopedia_reconstruction.publish(root, read_file)).items()})
    files.update({'encyclopedia/'+name: raw for name, raw in encyclopedia_edition10.publish(root, read_file).items()})
    files.update({'film/'+name: raw for name, raw in film_editions.publish(root, read_file).items()})
    files.update({'governance/'+name: raw for name, raw in governance_companion.publish(root, read_file).items()})
    for lang in ('en', 'fr'):
        key = 'constitution/' + constitution_editions.route(lang)
        marker = b'<section class="collection-section" aria-labelledby="collection-heading">'
        check(files[key].count(marker) == 1, 'expected collection feature')
        files[key] = files[key].replace(marker, (film_editions.notice(lang, '../') + governance_companion.notice(lang, '../')).encode() + marker, 1)
    files.update({'node-internet/'+name: raw for name, raw in internet_edition.publish(root, read_file).items()})
    files.update({'node/'+name: raw for name, raw in node_edition.publish(root, read_file).items()})
    files.update({'test-y/'+name: raw for name, raw in test_y_portal.publish(root, read_file).items()})
    files.update({'necessity/'+name: read_file(root, 'docs/necessity/'+name) for name in SECTIONS['necessity']})
    files.update({'foundation/'+name: read_file(root, 'docs/foundation/'+name) for name in SECTIONS['foundation']})
    files.update({'developers/'+name: read_file(root, 'docs/developer/'+name) for name in DEVELOPERS})
    for name, lang in PORTALS.items():
        routes = public_gateway.ROUTES[lang]
        words = public_gateway.COPY[lang]
        primary_release = 'ecosystem/' + routes['downloads'] if stable_published else current
        gateway_links = ' '.join(f'<a href="ecosystem/{url}">{words[key]}</a>' for key, url in routes.items())
        label = 'Capacity model' if lang == 'en' else 'Modèle de capacité'
        verify_label = 'Validation Studio' if lang == 'en' else 'Studio de validation'
        discover_label = 'Discovery Studio' if lang == 'en' else 'Studio de découverte'
        lab = ECONOMIC_COPY[lang]
        developer_label = 'Developer quickstart' if lang == 'en' else 'Guide de développement'
        links = (f'<a href="test-y/{lab["home"]}">TEST-Y</a> '
                 f'<a href="developers/{lab["home"]}">{developer_label}</a> '
                 f'<a href="stellar/model-{lang}.html">{label}</a> '
                 f'<a href="tokenogenesis/{lab["home"]}">{lab["back"]}</a> '
                 f'<a href="validation/{lab["home"]}">{verify_label}</a> '
                 f'<a href="discovery/{lab["home"]}">{discover_label}</a> '
                 f'<a href="genesis/{lab["home"]}">GENESIS · Premier</a> {gateway_links} '
                 f'<a href="constitution/{constitution_editions.route(lang)}">{constitution_editions.label(lang)}</a> '
                 f'<a href="encyclopedia/{encyclopedia_editions.route(lang)}">{encyclopedia_editions.label(lang)}</a> '
                 f'<a href="film/{film_editions.route(lang)}">{film_editions.label(lang)}</a> '
                 f'<a href="governance/{governance_companion.route(lang)}">{governance_companion.label(lang)}</a> '
                 f'<a href="governance/{millennium_milestone.route(lang)}">MILLENNIUM Ω</a> '
                 f'<a href="governance/{committee_milestone.route(lang)}">COMMITTEE Ω</a>')
        entry, title = ('index.html', 'Verify a receipt') if lang == 'en' else ('fr.html', 'Vérifier un reçu')
        links += f' <a href="foundation/{entry}">{title}</a>'
        principle = 'The Necessity Principle Ω' if lang == 'en' else 'Le Principe de nécessité Ω'
        links += f' <a href="necessity/{entry}">{principle}</a>'
        economy = 'Productive economy' if lang == 'en' else 'Économie productive'
        links += f' <a href="productive-economy/{lab["home"]}">{economy}</a>'
        links += f' <a href="productive-economy-2/{lab["home"]}">{economy} II</a>'
        page = insert_nav(files[name].decode(), links)
        edition_link = public_gateway.link(f'ecosystem/{routes["library"]}#edition', edition['title'][lang])
        if name in (lab['home'], 'docs.html', 'docs-fr.html'):
            page = page.replace('<link rel="stylesheet" href="style.css">', '<link rel="stylesheet" href="style.css"><link rel="stylesheet" href="ecosystem/gateway.css">', 1)
        if name == lab['home']:
            # Keep the three founding engines; TOKENOGENESIS is complementary economic research.
            boundary = page.index('</div></section>', page.index('id="engines-title"')) + len('</div></section>')
            role = ('Complementary economic research: TOKENOGENESIS Ω — incentives, funding and value capture.' if lang == 'en' else
                    'Recherche économique complémentaire : TOKENOGENESIS Ω — incitations, financement et captation de valeur.')
            page = page[:boundary] + (f'<section class="vision-section"><p>{role}</p><a href="tokenogenesis/{lab["home"]}">{lab["back"]}</a></section>') + page[boundary:]
            # Preserve the reviewed RC.13 wallet, recovery and historical verification links.
            # Current downloads are separate from the pinned commissioning archive.
            boundary_notice = public_gateway.commissioning_notice(state, release, lang)
            get = f'Download {short_release}' if lang == 'en' else f'Télécharger la {short_release}'
            archived = 'Archived RC.13 verification journey' if lang == 'en' else 'Parcours de vérification historique RC.13'
            page = page.replace('Verified release · December 7, 2026' if lang == 'en' else 'Version vérifiée · 7 décembre 2026', archived)
            page = page.replace('A Civilization of Possibility</p>' if lang == 'en' else 'Une civilisation de possibilités</p>',
                                'The Birth of a Sovereign Economy</p>' if lang == 'en' else 'La naissance d’une économie souveraine</p>', 1)
            old_release = 'https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.13'
            page = founding_edition_hero(page, lab["home"], lang, old_release, primary_release if stable_published else None)
            page = founding_navigation(page, lab["home"], lang, primary_release, stable_published)
            # Keep the founding edition link outside both TEST status cards.
            support = '<div class="home-support">'
            check(page.count(support) == 1, 'expected one founding support panel')
            page = page.replace(support, support + f'<p class="edition-entry">{edition_link}</p>'
                                + f'<p class="edition-entry"><a href="constitution/{constitution_editions.route(lang)}">{constitution_editions.label(lang)} · {constitution_editions.CURRENT_REVISION}</a></p>', 1)
            marker = '<aside class="vision-status"'
            check(page.count(marker) == 1, 'expected one historical release panel')
            stable = public_gateway.founding_download_section(state, lang, prefix='ecosystem/')
            archive_start = (f'<details class="gateway-history"><summary>{words["historical_test"]}</summary>'
                             f'<p>{public_gateway.link(current, f"RC.14 · TEST")} · '
                             f'{public_gateway.link("ecosystem/" + routes["status"] + "#test", words["more"])}</p>{boundary_notice}')
            start = page.index(marker)
            end = page.index('</aside>', start) + len('</aside>')
            page = page[:start] + stable + archive_start + page[start:end] + '</details>' + page[end:]
            # The closing download promotes the current release. RC.13 installation guides remain pinned.
            previous = 'Download RC.13' if lang == 'en' else 'Télécharger la RC.13'
            old_download = f'<a class="button primary" href="{old_release}">{previous}</a>'
            check(page.count(old_download) == 1, 'expected the closing release download')
            page = page.replace(old_download, f'<a class="button primary" href="{primary_release}">{words["get_founding"] if stable_published else get}</a>', 1)
            if stable_published:
                entry = f'<a class="vision-entry-link" href="{old_release}">{previous}'
                check(page.count(entry) == 1, 'expected one wallet installation card')
                page = page.replace(entry, f'<a class="vision-entry-link" href="{primary_release}">{words["get_founding"]}', 1)
                previous_scope = ('The available paths below use released, valueless software or documented local research profiles.'
                                  if lang == 'en' else 'Les parcours disponibles ci-dessous utilisent un logiciel d’essai publié sans valeur financière ou des profils de recherche locaux documentés.')
                example_scope = ('These examples use TEST units or local research profiles. They transfer no SOV.'
                                 if lang == 'en' else 'Ces exemples utilisent des unités TEST ou des profils de recherche locaux. Aucun SOV n’est transféré.')
                page = page.replace(previous_scope, example_scope, 1)
                # Keep the original RC.13 reproduction links together, clearly identified as TEST.
                previous_label = 'Verify and download RC.13' if lang == 'en' else 'Vérifier et télécharger la RC.13'
                archive_label = 'Verify RC.13 · Historical TEST' if lang == 'en' else 'Vérifier la RC.13 · TEST historique'
                page = page.replace(previous_label, archive_label, 1)
                page = current_payment_example(page, lang, old_release, primary_release)
                verification_card = page.index('id="build-path-7"')
                verification_end = page.index('</article>', verification_card)
                card = page[verification_card:verification_end]
                old_action = 'Verify RC.13' if lang == 'en' else 'Vérifier la RC.13'
                history_action = ('RC.13 · Historical TEST evidence' if lang == 'en'
                                  else 'RC.13 · Preuves du TEST historique')
                marker = f'>{old_action} <span aria-hidden="true">→</span></a>'
                check(card.count(marker) == 1, 'expected one historical verification action')
                verify = 'Verify GENESIS ∞' if lang == 'en' else 'Vérifier GENESIS ∞'
                card = card.replace(marker, f'>{history_action}</a>', 1)
                first_link = card.index('<a class="vision-entry-link"')
                guide = public_gateway.link(primary_release + '#verification', verify, 'vision-entry-link')
                page = (page[:verification_card] + card[:first_link] + guide + card[first_link:]
                        + page[verification_end:])
        elif name in ('docs.html', 'docs-fr.html'):
            label = f'{words["test"]} · {short_release}'
            archive = 'RC.13 archived installation journey' if lang == 'en' else 'Parcours d’installation historique RC.13'
            historical = 'Download RC.13' if lang == 'en' else 'Télécharger la RC.13'
            old_primary = f'<a class="button primary" href="{release["previous_installation_reference"]}">{historical}</a>'
            check(page.count(old_primary) == 1, 'expected archived documentation download')
            page = page.replace(old_primary, f'<a class="button primary" href="{primary_release}">{words["get_founding"] if stable_published else label}</a>', 1)
            if stable_published:
                old_title = 'Testnet documentation' if lang == 'en' else 'Documentation du réseau d’essai'
                current_title = 'SOVEREIGN Ω documentation' if lang == 'en' else 'Documentation SOVEREIGN Ω'
                page = page.replace(old_title, current_title)
                new_lead = ('Learn how native SOV payments work, verify a GENESIS ∞ wallet and practice on a local TEST network.'
                            if lang == 'en' else 'Découvrez les paiements en SOV natif, vérifiez un portefeuille GENESIS ∞ et exercez-vous sur un réseau TEST local.')
                page = describe_page(page, new_lead)
                page = re.sub(r'<p class="lead">.*?</p>', f'<p class="lead">{new_lead}</p>', page, count=1)
                page = re.sub(r'<a class="button secondary" href="[^"]+#quick-start"[^>]*>.*?</a>',
                              f'<a class="button secondary" href="{public_gateway.participation_guide(lang)}">{words["participation"]}</a>',
                              page, count=1)
                page = current_documentation(page, lang, links)
            status_marker = '<p class="edition" id="current-release">'
            archived_link = f'<a href="{release["previous_installation_reference"]}">{archive}</a> · '
            page = page.replace(status_marker, status_marker + archived_link, 1)
            boundary_notice = public_gateway.commissioning_notice(state, release, lang)
            start = page.index(status_marker)
            end = page.index('</p>', start) + len('</p>')
            if stable_published:
                # Keep older deployment and verification references with their dated evidence.
                previous = re.match(r'\s*<p class="edition"><a href="worldwide[^"]*">.*?</p>', page[end:])
                check(previous is not None, 'expected deployment archives')
                end += previous.end()
            history = (f'<details class="gateway-history"><summary>{words["historical_test"]}</summary>'
                       f'<p class="edition"><a href="{current}">{label}</a> · <a href="genesis/{lab["home"]}">GENESIS · Premier</a></p>'
                       f'{boundary_notice}{page[start:end]}</details>')
            page = page[:start] + history + page[end:]
            directory = '<div class="wrap directory">'
            check(page.count(directory) == 1, 'expected one documentation directory')
            stable = public_gateway.founding_download_section(state, lang, prefix='ecosystem/')
            stable += f'<p class="edition-entry">{edition_link}</p>'
            stable += constitution_editions.notice(lang) + encyclopedia_edition10.notice(lang) + film_editions.notice(lang) + governance_companion.notice(lang)
            title = 'Find a guide' if lang == 'en' else 'Trouver un guide'
            archive_title = 'Reference guides and TEST examples' if lang == 'en' else 'Guides de référence et exemples TEST'
            page = page.replace(title, archive_title)
            page = page.replace(directory, '<div class="wrap">' + stable + '</div>' + directory, 1)
        elif stable_published and name in ('worldwide.html', 'worldwide-fr.html'):
            page = deployment_center(page, lang, links, state['founding_software'])
        if stable_published and name in (lab['home'], 'docs.html', 'docs-fr.html'):
            page = current_build_links(page, lang)
        files[name] = absolute_alternate(page).encode()
    model = {name: read_file(root, source) for name, source in MODELS.items()}
    data = json.loads(model['scenario-results.json'])
    report = json.loads(model['model-verification.json'])
    check(sha256(model['scenarios.json']).hexdigest() == data['assumptions_sha256'] == report['assumptions_sha256']
          and sha256(model['scenario-results.json']).hexdigest() == report['result_sha256'], 'model input or output digest differs')
    for lang in ('en','fr'):
        name = f'model-{lang}.html'
        page = model[name].decode()
        case_json = re.findall(r'<script id="cases" type="application/json">(.*?)</script>', page, re.S)
        check(len(case_json) == 1 and json.loads(case_json[0]) == data['workloads'], 'interactive presets differ from published numbers')
        page = replace_link(page, '../../qualification/stellar_genesis/scenarios.json', 'scenarios.json')
        page = replace_link(page, '../../qualification/stellar_genesis/PROSPECTIVE-PLAN.md', '#prospective-criteria')
        check(page.count('</main>') == 1, 'unexpected model content boundary')
        page = page.replace('</main>', criteria(model[f'criteria-{lang}.md'], lang) + '</main>')
        home = 'index.html' if lang == 'en' else 'fr.html'
        label = 'Public Explorer' if lang == 'en' else 'Explorateur public'
        model[name] = insert_nav(page, f'<a href="../{home}">{label}</a>').encode()
    files.update({'stellar/' + name: raw for name, raw in model.items()})
    files.update({'tokenogenesis/' + name: raw for name, raw in economic_pages(root).items()})
    files.update({'validation/' + name: read_file(root, VALIDATION_SOURCE + name) for name in VALIDATION})
    files.update({'discovery/' + name: read_file(root, DISCOVERY_SOURCE + name) for name in DISCOVERY})
    files.update({'genesis/' + name: read_file(root, GENESIS_SOURCE + name) for name in GENESIS})
    files.update(continuity_pages(root))
    for name in SECTIONS['productive-economy']:
        files['productive-economy/' + name] = read_file(root, 'docs/productive-economy/' + name)
    manifest = files['productive-economy/SHA256SUMS']
    check(sha256(manifest).hexdigest() == '416620c2d2e1bdce450d7a6b31ed8b671a362dd6ad1a9ecde754006cc125a561', 'changed productive economy inventory')
    for entry in manifest.decode('ascii').splitlines():
        digest, name = entry.split('  ')
        check(sha256(files['productive-economy/' + name]).hexdigest() == digest, f'changed productive economy file {name}')
    for name in SECTIONS['productive-economy-2']:
        files['productive-economy-2/' + name] = read_file(root, 'docs/productive-economy-2/' + name)
    inventory = files['productive-economy-2/SHA256SUMS']
    check(sha256(inventory).hexdigest() == '84c8ef46e2019a0658e0aa86d98b5f5cf6d7bf383bf01bfe3b9ccdccb6e96c1a', 'changed productive economy II inventory')
    rows = [entry.split('  ') for entry in inventory.decode('ascii').splitlines()]
    check(sorted(name for _, name in rows) == sorted(SECTIONS['productive-economy-2'][:-1]),
          'unexpected productive economy II coverage')
    for digest, name in rows:
        check(sha256(files['productive-economy-2/' + name]).hexdigest() == digest,
              f'changed productive economy II file {name}')
    for lang, words in public_gateway.COPY.items():
        name = f'genesis/{words["home"]}'
        routes = public_gateway.ROUTES[lang]
        reader = insert_nav(files[name].decode(),
                            f'<a href="../ecosystem/{routes["library"]}">{words["library"]}</a>')
        reader = reader.replace(f'<a href="#downloads">{words["downloads"]}</a>',
                                f'<a href="../ecosystem/{routes["downloads"]}">{words["get_founding"]}</a>', 1)
        reader = re.sub(r'<a class="primary" href="#manifesto">(.*?)</a>',
                        lambda match: f'<a class="primary" href="../ecosystem/{routes["downloads"]}">{words["get_founding"]}</a>'
                                      f'<a class="secondary" href="#manifesto">{match[1]}</a>', reader, count=1)
        if stable_published:
            # Historical release notes remain accessible in their original disclosure.
            reader = reader.replace('href="#release"', f'href="../ecosystem/{routes["status"]}#genesis"', 1)
            reader = reader.replace('href="#release"', f'href="../ecosystem/{routes["downloads"]}#verification"', 1)
            reader = reader.replace('Use released valueless software and documented local examples.',
                                    'Try local examples with TEST units before building your own application.')
            reader = reader.replace('Utiliser les logiciels sans valeur financière et les exemples locaux documentés.',
                                    'Essayez les exemples locaux en unités TEST avant de créer votre application.')
        marker = '<section id="release">'
        check(reader.count(marker) == 1, 'expected one historical release section')
        historical_notice = public_gateway.hosted_consumer_notice(state['hosted_test_consumer'], lang)
        reader = reader.replace('<link rel="stylesheet" href="theme.css">', '<link rel="stylesheet" href="theme.css"><link rel="stylesheet" href="../ecosystem/gateway.css">', 1)
        stable_marker = '<section class="release-call"'
        check(reader.count(stable_marker) == 1, 'expected one historical TEST release call')
        edition_link = public_gateway.link('../ecosystem/' + routes['library'] + '#edition', edition['title'][lang])
        reader = reader.replace(stable_marker, f'<p class="edition-entry">{edition_link}</p>'
                                + public_gateway.founding_download_section(state, lang, prefix='../ecosystem/')
                                + stable_marker, 1)
        reader = reader.replace(marker, marker + historical_notice, 1)
        for historical_marker in (stable_marker, marker):
            start = reader.index(historical_marker)
            end = reader.index('</section>', start) + len('</section>')
            archived = f'<details class="gateway-history"><summary>{words["historical_test"]}</summary>{reader[start:end]}</details>'
            reader = reader[:start] + archived + reader[end:]
        files[name] = absolute_alternate(reader, 'genesis/').encode()
    for name, lang in (('validators.html', 'en'), ('validators-fr.html', 'fr')):
        routes, words = public_gateway.ROUTES[lang], public_gateway.COPY[lang]
        page = insert_nav(files[name].decode(), f'<a href="ecosystem/{routes["downloads"]}">{words["get_founding"]}</a>')
        status = public_gateway.link('ecosystem/' + routes['status'] + '#genesis', words['sov_status'])
        if stable_published:
            en = lang == 'en'
            download = 'ecosystem/' + routes['downloads']
            validator = 'Download the Linux validator' if en else 'Télécharger le validateur Linux'
            install = 'Requirements and verification' if en else 'Prérequis et vérification'
            heading = 'Controlled TEST participation' if en else 'Participation au réseau TEST contrôlé'
            steps = 'TEST · Install · Join · Validate' if en else 'TEST · Installer · Rejoindre · Valider'
            intro = ('GENESIS ∞ v1.0.0 includes the Linux x86-64 validator for native SOV. Installation does not enroll your machine. Public enrollment is closed.'
                     if en else 'GENESIS ∞ v1.0.0 comprend le validateur Linux x86-64 pour le SOV natif. L’installation ne vaut pas inscription. Les inscriptions publiques sont fermées.')
            entry = (f'<p>{intro} {status}</p><div class="actions">'
                     f'<a class="button primary" href="{download}#validator">{validator}</a>'
                     f'<a class="button secondary" href="{public_gateway.participation_guide(lang, "#native")}">{install}</a></div>')
            page = re.sub(r'<h2 id="availability">.*?</h2>', f'<h2 id="availability">{heading}</h2>', page, count=1)
            page = re.sub(r'<h2 id="steps">.*?</h2>', f'<h2 id="steps">{steps}</h2>', page, count=1)
            marker = '<aside class="vision-research-panel"'
            check(page.count(marker) == 1, 'expected one validator enrollment panel')
            page = page.replace(marker, entry + marker, 1)
        files[name] = page.encode()
    css = read_file(root, public_gateway.INPUTS[2])
    files.update({'ecosystem/' + name: raw for name, raw in public_gateway.publish(state, release, atlas, css, edition, edition_files).items()})
    for lang, routes in public_gateway.ROUTES.items():
        key = 'ecosystem/' + routes['library']
        page = files[key].decode()
        marker = '</div>\n'
        start = page.index(marker, page.index('<div class="gateway-intro">')) + len(marker)
        page = page[:start] + constitution_editions.notice(lang, '../') + encyclopedia_edition10.notice(lang, '../') + film_editions.notice(lang, '../') + governance_companion.notice(lang, '../') + page[start:]
        files[key] = page.encode()
    files['ecosystem/rc14-download-readback.json'] = read_file(root, public_gateway.READBACK)
    files.update({'ecosystem/' + name: raw for name, raw in
                  public_gateway.consumer_archives(root, read_file, state['founding_software']).items()})
    public_gateway.validate_readback(release, files['ecosystem/rc14-download-readback.json'])
    for name, digest in CENTURY_PINS.items():
        if name == 'Century-Fast-v1.zip':
            raw = b''.join(read_file(root, CENTURY_SOURCE + 'download/' + name + f'.{part:02d}')
                           for part in range(1, 5))
        else:
            raw = read_file(root, CENTURY_SOURCE + name)
        check(sha256(raw).hexdigest() == digest, 'Century study bytes differ: ' + name)
        files['century/' + name] = raw
    # Rebuild the supplement without Git LFS or a second copy of the datasets.
    from io import BytesIO
    from zipfile import ZipFile, ZipInfo
    sums = read_file(root, LIVING_SOURCE + 'SHA256SUMS.txt')
    check(sha256(sums).hexdigest() == LIVING_SUMS, 'unexpected calibration inventory')
    manifest = {'SHA256SUMS.txt': LIVING_SUMS}
    for line in sums.decode('ascii').splitlines():
        pin, entry = line.split('  ', 1)
        check(re.fullmatch(r'[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*', entry)
              and not set(entry.split('/')) & {'.', '..'} and entry not in manifest,
              'unsafe or duplicate evidence path')
        manifest[entry] = pin
    data = BytesIO()
    with ZipFile(data, 'w') as archive:
        for entry, pin in sorted(manifest.items()):
            raw = read_file(root, LIVING_SOURCE + entry)
            check(sha256(raw).hexdigest() == pin, 'calibration evidence changed: ' + entry)
            part = ZipInfo(entry, (2026, 12, 31, 12, 0, 0))
            part.create_system = 3
            part.external_attr = 0o100644 << 16
            archive.writestr(part, raw)
            if entry in ('Living-Frontier.html', 'Observatory-EN-FR.pdf'):
                files['century/' + entry] = raw
    check(sha256(data.getvalue()).hexdigest() == LIVING_ZIP, 'calibration ZIP mismatch')
    files['century/Living-Frontier-v1.zip'] = data.getvalue()
    # Assemble one portable collection, keeping the immutable study packages byte-identical.
    bundle = {p.removeprefix('century/'): b for p, b in files.items() if p.startswith('century/')}
    pins = read_file(root, FRAMING_SOURCE + 'SHA256SUMS.txt')
    check(sha256(pins).hexdigest() == FRAMING_SUMS, 'unexpected update inventory')
    bundle['framing/SHA256SUMS.txt'] = pins
    for line in pins.decode('ascii').splitlines():
        pin, entry = line.split('  ', 1)
        check(re.fullmatch(r'[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*', entry)
              and not set(entry.split('/')) & {'.', '..'} and 'framing/' + entry not in bundle,
              'unsafe or duplicate study file')
        raw = read_file(root, FRAMING_SOURCE + entry)
        check(sha256(raw).hexdigest() == pin, 'framing study bytes differ: ' + entry)
        bundle['framing/' + entry] = raw
        if entry in ('Frontier-Observatory.html', 'Framing-EN-FR.pdf'):
            files['century/' + entry] = raw
            bundle[entry] = raw
        if entry == 'START.md':
            # Local manuals live in sibling folders in Git and beside the reader after extraction.
            guide = raw
            for source, target in (
                    (b'../v1/Century-Fast-EN.pdf', b'Century-Fast-EN.pdf'),
                    (b'../v1/Century-Fast-FR.pdf', b'Century-Fast-FR.pdf'),
                    (b'../living/Observatory-EN-FR.pdf', b'Observatory-EN-FR.pdf'),
                    (b'README.md', b'framing/README.md'),
                    (b'https://montrealai.github.io/CRYPTOGENESIS/century/Collection.sha256', b'Collection.sha256')):
                link = b'](' + source + b')'
                check(guide.count(link) == 1, 'missing study guide link')
                guide = guide.replace(link, b'](' + target + b')')
            bundle[entry] = bundle['framing/' + entry] = guide
            bundle['framing/SHA256SUMS.txt'] = pins.replace(pin.encode('ascii'), sha256(guide).hexdigest().encode('ascii'))
    for link in re.findall(r'\]\(([^ )\n]+)\)', bundle['START.md'].decode('utf-8')):
        check(urlsplit(link).path in set(bundle) | {'Collection.sha256'}, 'missing collection link ' + link)
    listing = ''.join(sha256(bundle[k]).hexdigest() + '  ' + k + chr(10) for k in sorted(bundle))
    bundle['Collection.sha256'] = files['century/Collection.sha256'] = listing.encode('ascii')
    combined = BytesIO()
    with ZipFile(combined, 'w') as archive:
        for entry, raw in sorted(bundle.items()):
            part = ZipInfo(entry, (2026, 12, 31, 12, 0, 0))
            part.create_system = 3
            part.external_attr = 0o100644 << 16
            archive.writestr(part, raw)
    check(sha256(combined.getvalue()).hexdigest() == CENTURY_COLLECTION, 'complete collection mismatch')
    files['century/Century-Millennium-1.1.zip'] = combined.getvalue()
    reader = files['century/Frontier-Observatory.html']
    check(reader.count(b'<html lang="en">') == 1, 'unexpected Century language marker')
    for lang in ('en', 'fr'):
        home = governance_companion.route(lang)
        files['century/' + home] = reader if lang == 'en' else reader.replace(
            b'<html lang="en">', b'<html lang="fr-CA">', 1)
        caption = 'Living Frontier Observatory · 100 / 1,000 years' if lang == 'en' else 'Observatoire vivant · 100 / 1 000 ans'
        link = f'<a class="button secondary" href="../century/{home}">CENTURY Ω × FAST TAKEOFF Ω · {caption}</a>'
        for route in (home, millennium_milestone.route(lang), committee_milestone.route(lang)):
            key = 'governance/' + route
            check(b'</main>' in files[key], 'missing research journey ' + key)
            files[key] = files[key].replace(b'</main>', ('<div class="actions">' + link + '</div></main>').encode(), 1)
    return files


def verify_links(files):
    pages = {}
    for name, raw in files.items():
        if name.endswith('.html'):
            parser = Page()
            parser.feed(raw.decode())
            pages[name] = parser
    for name, page in pages.items():
        for value in page.links | page.resources:
            if not value:  # An embedded JSON script has no src.
                continue
            if name in {'constitution/' + item for item in constitution_editions.STANDALONE_HTML} and value in page.resources and value.startswith(('data:image/webp;base64,', 'data:image/jpeg;base64,', 'data:image/png;base64,')):
                continue
            url = urlsplit(value)
            if url.scheme:
                check(url.scheme == 'https' and url.hostname, f'unexpected external target in {name}: {value[:160]}')
                continue
            check(not url.netloc and not url.path.startswith('/') and not url.query,
                  f'non-portable local route in {name}: {value}')
            target = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(url.path))) if url.path else name
            check(target in files, f'missing public target in {name}: {value}')
            if target in pages and url.fragment:
                # The byte-exact standalone R3.18 reader navigates between the two
                # language home routes through its own hash router, not DOM IDs.
                if target == 'constitution/' + constitution_editions.COLLECTION_READER and url.fragment in {'en/home', 'fr/home'}:
                    check(sha256(files[target]).hexdigest() == constitution_editions.COLLECTION_PIN,
                          'unexpected interactive Constitution reader bytes')
                elif target == 'encyclopedia/' + encyclopedia_editions.READER and url.fragment in {'en/home', 'fr/home'}:
                    check(sha256(files[target]).hexdigest() == encyclopedia_editions.READER_PIN,
                          'unexpected interactive Encyclopedia reader bytes')
                elif target == 'encyclopedia/' + encyclopedia_reconstruction.READER and url.fragment in {'en/home', 'fr/home'}:
                    check(sha256(files[target]).hexdigest() == encyclopedia_reconstruction.READER_PIN,
                          'unexpected interactive reconstruction reader bytes')
                elif target == 'encyclopedia/' + encyclopedia_edition10.READER and url.fragment in encyclopedia_edition10.ROUTES:
                    check(sha256(files[target]).hexdigest() == encyclopedia_edition10.READER_PIN,
                          'unexpected interactive Edition 10 reader bytes')
                else:
                    check(unquote(url.fragment) in pages[target].ids, f'missing public fragment in {name}: {value}')
    for name, lang in PORTALS.items():
        check(f'stellar/model-{lang}.html' in pages[name].links, f'missing matching model in {name}')
        check(f'tokenogenesis/{ECONOMIC_COPY[lang]["home"]}' in pages[name].links, f'missing economic tools in {name}')
        check(f'productive-economy-2/{ECONOMIC_COPY[lang]["home"]}' in pages[name].links,
              f'missing productive economy II in {name}')
        check(f'validation/{ECONOMIC_COPY[lang]["home"]}' in pages[name].links, f'missing validation tools in {name}')
        check(f'discovery/{ECONOMIC_COPY[lang]["home"]}' in pages[name].links, f'missing discovery tools in {name}')
        check(f'genesis/{ECONOMIC_COPY[lang]["home"]}' in pages[name].links, f'missing Genesis library in {name}')
        check(f'constitution/{constitution_editions.route(lang)}' in pages[name].links, f'missing Constitution library in {name}')
        check(f'encyclopedia/{encyclopedia_editions.route(lang)}' in pages[name].links, f'missing Encyclopedia library in {name}')
        check(f'film/{film_editions.route(lang)}' in pages[name].links, f'missing Film library in {name}')
        check(f'governance/{governance_companion.route(lang)}' in pages[name].links, f'missing Art of Governance in {name}')
        check(f'governance/{millennium_milestone.route(lang)}' in pages[name].links, f'missing MILLENNIUM milestone in {name}')
        check(f'governance/{committee_milestone.route(lang)}' in pages[name].links, f'missing COMMITTEE milestone in {name}')


def verify_tree(output, files):
    check(output.is_dir() and not output.is_symlink(), 'choose a regular staged public directory')
    check({p.name for p in output.iterdir()} == ROOT_FILES | set(SECTIONS), 'unexpected or absent root entry')
    for section in SECTIONS:
        sub = output / section
        names = {name.split('/', 1)[1] for name in files if name.startswith(section + '/')}
        check(sub.is_dir() and not sub.is_symlink() and {p.name for p in sub.iterdir()} == set(names),
              f'unexpected or absent {section} publication entry')
    for name, data in files.items():
        check(read_file(output, name) == data, f'staged public bytes differ: {name}')
    verify_links(files)


def stage(output, files):
    check(not output.exists() and not output.is_symlink(), 'choose a new public output directory')
    with TemporaryDirectory(dir=output.parent) as temp:
        directory = Path(temp) / 'site'
        for section in SECTIONS:
            (directory / section).mkdir(parents=True)
        for name, raw in files.items():
            (directory / name).write_bytes(raw)
        verify_tree(directory, files)
        os.rename(directory, output)


def current_inputs(root, previous, candidate):
    paths = [internet_edition.SOURCE, 'scripts/internet_edition.py',
             node_edition.SOURCE, 'scripts/node_edition.py',
             'docs/productive-economy', 'docs/productive-economy-2', FRAMING_SOURCE, LIVING_SOURCE, CENTURY_SOURCE, test_y_portal.SOURCE, 'scripts/test_y_portal.py', 'scripts/test_y_pages.py', 'scripts/test_y_wallet.py',
             'explorer', 'docs/developer', 'docs/foundation', 'docs/necessity', constitution_editions.SOURCE, constitution_editions.CURRENT_SOURCE, 'scripts/constitution_editions.py', encyclopedia_editions.SOURCE, 'scripts/encyclopedia_editions.py', encyclopedia_reconstruction.SOURCE, 'scripts/encyclopedia_reconstruction.py',
             encyclopedia_edition10.SOURCE, 'scripts/encyclopedia_edition10.py', film_editions.SOURCE, 'scripts/film_editions.py', governance_companion.SOURCE, 'scripts/governance_companion.py', 'scripts/millennium_milestone.py', 'scripts/committee_milestone.py', CONTINUITY_SOURCE, 'scripts/portable_test.py', 'scripts/stage_public_explorer.py', 'scripts/verify_explorer_snapshot.py',
             'qualification/tokenogenesis', 'docs/evidence/tokenogenesis', VALIDATION_SOURCE, DISCOVERY_SOURCE, GENESIS_SOURCE,
             *public_gateway.INPUTS, public_gateway.READBACK, *sorted(set(MODELS.values()))]
    paths += [millennium_fast.SOURCE, 'scripts/millennium_fast.py']
    return subprocess.run(['git','-C',str(root),'diff','--quiet',previous,candidate,'--',*paths], check=False).returncode


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--output', type=Path, help='Create a new offline or publishable directory')
    group.add_argument('--check', type=Path, help='Check every byte and directory of a staged site')
    group.add_argument('--same-inputs', nargs=2, metavar=('PREVIOUS','CANDIDATE'), help='Exit 1 when publication inputs changed')
    args = parser.parse_args()
    if args.same_inputs:
        sys.exit(current_inputs(ROOT,*args.same_inputs))
    verify_snapshot(ROOT / 'explorer')
    files = expected()
    if args.output:
        stage(args.output, files)
    else:
        verify_tree(args.check, files)
    print(f'Checked {len(files)} public files, matched bilingual navigation, exact model inputs and frozen operator evidence.')
