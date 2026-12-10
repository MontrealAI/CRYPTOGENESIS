"""Verify the dated editorial archive and project its bilingual reading editions."""
from datetime import date, datetime
from hashlib import sha256
from html import escape
from io import BytesIO
from itertools import groupby
import json
from pathlib import PurePosixPath
import re
import stat
from urllib.parse import urlsplit
from zipfile import ZipFile
from zoneinfo import ZoneInfo

DIRECTORY = 'docs/publications/'
REGISTRY = 'genesis-public-edition.json'
READERS = {'en': 'genesis-2026-en.html', 'fr': 'genesis-2026-fr.html'}
COPY = {
    'en': {
        'date': '9 December 2026 · Montréal',
        'intro': 'The founding vision, the architecture of productive intelligence and a practical guide to participating in GENESIS ∞.',
        'scope': 'This dated editorial edition preserves the evidence available at publication. See the network status for current results and protected founding decisions.',
        'read': 'Read the complete edition',
        'pdf': 'Download complete PDF',
        'zip': 'Download the bilingual archive',
        'volumes': 'Read by volume',
        'editable': 'Editable manuscripts',
        'verify': 'Verify the original archive',
        'catalogue': 'Back to the founding library',
        'pages': 'pages',
        'historical': 'Publication evidence for this edition',
        'records': 'Machine-readable edition record',
        'download': 'Download',
        'volume_read': 'HTML · {title}',
        'volume_pdf': 'Download PDF · {title}',
        'offline': 'Extract the archive and open START_HERE.html for the offline library, illustrations and original evidence.',
    },
    'fr': {
        'date': '9 décembre 2026 · Montréal',
        'intro': 'La vision fondatrice, l’architecture de l’intelligence productive et un guide pratique pour participer à GENESIS ∞.',
        'scope': 'Cette édition datée conserve les preuves disponibles lors de sa publication. Consultez l’état du réseau pour les résultats actuels et les décisions de fondation protégées.',
        'read': 'Lire l’édition intégrale',
        'pdf': 'Télécharger le PDF intégral',
        'zip': 'Télécharger l’archive bilingue',
        'volumes': 'Lire par volume',
        'editable': 'Manuscrits modifiables',
        'verify': 'Vérifier l’archive originale',
        'catalogue': 'Retour à la bibliothèque fondatrice',
        'pages': 'pages',
        'historical': 'Preuves de publication de cette édition',
        'records': 'Fiche de l’édition en format machine',
        'download': 'Télécharger',
        'volume_read': 'HTML · {title}',
        'volume_pdf': 'Télécharger PDF · {title}',
        'offline': 'Décompressez l’archive et ouvrez START_HERE.html pour consulter la bibliothèque, les illustrations et les preuves originales hors ligne.',
    },
}
SOFTWARE_KEYS = {'tag', 'release_id', 'source', 'tree', 'manifest_sha256'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def filename(path):
    return PurePosixPath(path).name


def assets(record):
    return {record['archive']['name']: None, REGISTRY: None, filename(record['artwork']): record['artwork']} | {
        filename(path): path
        for language in record['languages'].values()
        for path in [language['complete'], language['markdown'], language['word'],
                     *(volume['path'] for volume in language['volumes'])]
    }


def load(root, read_file, current_software):
    metadata = read_file(root, DIRECTORY + REGISTRY)
    record = json.loads(metadata)
    require(record['schema'] == 'sovereign.public-editorial-edition.v1'
            and record['distribution'] == 'editorial-companion', 'invalid editorial edition scope')
    require(set(record['languages']) == set(record['title']) == set(COPY), 'incomplete editorial language mapping')
    require(record['edition'] == 'genesis-public-edition-' + record['edition_date']
            and date.fromisoformat(record['edition_date']).isoformat() == record['edition_date']
            and record['edition_timezone'] == 'America/Toronto', 'invalid editorial edition identity')
    archive = record['archive']
    require(re.fullmatch(r'[A-Za-z0-9_]+\.zip', archive['name']), 'invalid editorial archive path')
    raw = read_file(root, DIRECTORY + archive['name'])
    require(len(raw) == archive['bytes'] and sha256(raw).hexdigest() == archive['sha256'],
            'editorial archive does not match its registered size and digest')
    with ZipFile(BytesIO(raw)) as bundle:
        members = bundle.infolist()
        require(len(members) == archive['members'] and len(bundle.NameToInfo) == len(members)
                and sum(member.file_size for member in members) < 64_000_000, 'invalid editorial member inventory')
        for member in members:
            path = PurePosixPath(member.filename)
            require(not path.is_absolute() and '..' not in path.parts and str(path) == member.filename
                    and not member.is_dir() and not stat.S_ISLNK(member.external_attr >> 16),
                    'unsafe editorial member path')
        checksums = {}
        for line in bundle.read('SHA256SUMS.txt').decode().splitlines():
            digest, name = line.split('  ', 1)
            require(name not in checksums and re.fullmatch('[a-f0-9]{64}', digest), 'invalid editorial checksum row')
            checksums[name] = digest
        require(set(checksums) == set(bundle.namelist()) - {'SHA256SUMS.txt'}, 'editorial checksums are incomplete')
        for name, expected in checksums.items():
            require(sha256(bundle.read(name)).hexdigest() == expected, f'editorial digest differs for {name}')
        reference = record['software_reference']
        inventory = json.loads(bundle.read('Evidence/release_inventory.json'))
        require(inventory['scope'] == 'software-distribution-only' and set(reference) == SOFTWARE_KEYS and all(inventory[key] == value for key, value in reference.items()),
                'editorial software reference differs from the archived inventory')
        if reference['tag'] == current_software['tag']:
            require(all(current_software[key] == value for key, value in reference.items()),
                    'editorial software reference differs from the current release')
            require({row['name']: row['bytes'] for row in current_software['assets']}
                    == {name: row['bytes'] for name, row in inventory['files'].items()},
                    'editorial inventory differs from the current release')
            current_assets = {row['name']: row for row in current_software['assets']}
            require(all(row['sha256'] == current_assets[name]['sha256'] for name, row in inventory['files'].items()),
                    'editorial release asset digests differ from the current release')
        snapshot = record['historical_snapshot']
        receipt = json.loads(bundle.read(snapshot['readback']))
        require(receipt['canonical_commit'] == snapshot['repository_source']
                and receipt['pages_workflow_run'] == snapshot['pages_run']
                and receipt['release_id'] == reference['release_id']
                and datetime.fromisoformat(receipt['observed_at']).astimezone(
                    ZoneInfo(record['edition_timezone'])).date().isoformat() == record['edition_date'],
                'editorial deployment receipt differs')
        for lang, edition in record['languages'].items():
            suffix = lang.upper()
            require(len(edition['volumes']) == 3 and all(volume['pages'] > 0 for volume in edition['volumes'])
                    and all(volume['path'].endswith(f'_{suffix}.pdf') for volume in edition['volumes'])
                    and edition['complete'].endswith(f'_{suffix}.pdf')
                    and edition['markdown'].endswith(f'_{suffix}.md') and edition['word'].endswith(f'_{suffix}.docx'),
                    f'invalid {lang} projection')
        mapping = assets(record)
        require(len(mapping) == 15, 'duplicate editorial public filenames')
        projected = {name: bundle.read(path) for name, path in mapping.items() if path is not None}
    return record, {**projected, archive['name']: raw, REGISTRY: metadata}


def download(path, label, css='stable-secondary', *, accessible_label=None):
    name = f' aria-label="{escape(accessible_label)}"' if accessible_label else ''
    return f'<a class="{css}" href="{escape(path)}"{name} download>{escape(label)}</a>'


def megabytes(byte_count, lang):
    amount = f'{byte_count / 1_000_000:.1f}'
    return f'{amount} MB' if lang == 'en' else f'{amount.replace(".", ",")} Mo'


def catalogue(record, files, lang, routes, state_words, link):
    words = COPY[lang]
    language = record['languages'][lang]
    full, archive = filename(language['complete']), record['archive']
    cards = []
    for number, volume in enumerate(language['volumes'], 1):
        pdf = filename(volume['path'])
        title = volume['title']
        html_label = escape(words['volume_read'].format(title=title))
        pdf_label = words['volume_pdf'].format(title=title)
        description = f'{volume["pages"]} {words["pages"]} · PDF · {megabytes(len(files[pdf]), lang)}'
        cards.append(f'<article><h3>{escape(title)}</h3><p>{description}</p><p class="edition-actions">'
                     f'<a href="{READERS[lang]}#volume-{number}" aria-label="{html_label}">HTML</a> '
                     f'{download(pdf, words["download"] + " PDF", accessible_label=pdf_label)}</p></article>')
    verification = link('https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/'
                        + str(record['historical_snapshot']['pages_run']), words['historical'])
    return f'''<section id="edition" class="stable-release edition-feature" aria-labelledby="edition-title">
<div><p class="stable-kicker"><time datetime="{record['edition_date']}">{words['date']}</time></p>
<h2 id="edition-title">{escape(record['title'][lang])}</h2><p>{words['intro']}</p>
<p class="stable-actions">{link(READERS[lang], words['read'], 'stable-primary')}
{download(full, words['pdf'])}</p>
<p>{download(archive['name'], f"{words['zip']} · ZIP · {megabytes(archive['bytes'], lang)}", 'edition-download')}</p></div>
<img src="{filename(record['artwork'])}" width="1800" height="1330" decoding="async" alt="">
</section><section aria-labelledby="volumes"><h2 id="volumes">{words['volumes']}</h2>
<div class="gateway-grid edition-grid">{''.join(cards)}</div></section>
<section aria-labelledby="editable"><h2 id="editable">{words['editable']}</h2>
<p class="edition-actions">{download(filename(language['word']), 'Word · DOCX')} {download(filename(language['markdown']), 'Markdown · UTF-8')}</p></section>
<details class="gateway-history edition-integrity"><summary>{words['verify']}</summary>
<p>{words['offline']}</p><p>SHA-256 <code>{archive['sha256']}</code></p>
<p>{link(REGISTRY, words['records'])} · {verification}</p></details>
<p>{words['scope']} {link(routes['status'], state_words['status'])} · {link(routes['downloads'], state_words['get_founding'])}</p>'''


MARKDOWN_LINK = re.compile(r'\[([^\[\]]+)\]\((https://[^\s)]+)\)')
TABLE_RULE = re.compile(r'\|[-: |]+\|')


def inline(text):
    parts = []
    cursor = 0
    for match in MARKDOWN_LINK.finditer(text):
        label, target = match.groups()
        require(urlsplit(target).hostname, 'editorial link is missing its public destination')
        parts.append(escape(text[cursor:match.start()]))
        parts.append(f'<a href="{escape(target)}">{escape(label)}</a>')
        cursor = match.end()
    parts.append(escape(text[cursor:]))
    return ''.join(parts)


def line_kind(line):
    for prefix in ('### ', '## ', '# ', '|', '- ', '> ', '*'):
        if line.startswith(prefix):
            return prefix
    return 'text' if line.strip() else 'blank'


def render_markdown(raw):
    """Render the reviewed manuscript’s heading, prose, list, quote and table syntax."""
    body = []
    volumes = []
    lines = raw.decode('utf-8').splitlines()
    require(lines[0].startswith('# '), 'editorial manuscript lacks its title')
    for kind, group in groupby(lines[1:], key=line_kind):
        rows = list(group)
        if kind == '# ':
            for row in rows:
                title = row[len(kind):]
                volumes.append(title)
                body.append(f'<h2 id="volume-{len(volumes)}">{inline(title)}</h2>')
        elif kind in ('## ', '### '):
            level = len(kind)
            body.extend(f'<h{level}>{inline(row[len(kind):])}</h{level}>' for row in rows)
        elif kind == '|':
            require(len(rows) >= 3 and TABLE_RULE.fullmatch(rows[1]), 'invalid editorial table')
            cells = [[inline(cell.strip()) for cell in row.strip('|').split('|')] for row in [rows[0], *rows[2:]]]
            require(all(len(row) == len(cells[0]) for row in cells), 'inconsistent editorial table columns')
            headings = ''.join(f'<th scope="col">{cell}</th>' for cell in cells[0])
            data = ''.join('<tr>' + ''.join(f'<td>{cell}</td>' for cell in row) + '</tr>' for row in cells[1:])
            body.append(f'<table><thead><tr>{headings}</tr></thead><tbody>{data}</tbody></table>')
        elif kind == '- ':
            body.append('<ul>' + ''.join(f'<li>{inline(row[2:])}</li>' for row in rows) + '</ul>')
        elif kind == '> ':
            body.extend(f'<blockquote><p>{inline(row[2:])}</p></blockquote>' for row in rows)
        elif kind == '*':
            body.extend(f'<p class="edition-citation"><em>{inline(row.strip("*"))}</em></p>' for row in rows)
        elif kind == 'text':
            body.append('<p>' + '<br>'.join(inline(row) for row in rows) + '</p>')
    require(len(volumes) == 3, 'editorial manuscript must contain three volumes')
    return volumes, ''.join(body)


def reader(record, files, lang, routes, state_words, link):
    words = COPY[lang]
    edition = record['languages'][lang]
    titles, body = render_markdown(files[filename(edition['markdown'])])
    contents = ''.join(f'<li>{link("#volume-" + str(i), title)}</li>' for i, title in enumerate(titles, 1))
    return f'''<p>{words['scope']} {link(routes['status'], state_words['status'])}</p>
<p class="edition-actions">{link(routes['library'] + '#edition', words['catalogue'])}
{download(filename(edition['complete']), words['pdf'])}</p>
<ol class="edition-contents">{contents}</ol>
<article class="edition-reader">{body}</article>'''
