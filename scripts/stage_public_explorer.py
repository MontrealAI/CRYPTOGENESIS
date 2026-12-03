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

from verify_explorer_snapshot import FILES as ROOT_FILES, Page, verify as verify_snapshot

ROOT = Path(__file__).resolve().parents[1]
DOCS = 'docs/stellar-genesis/'
LAB = 'qualification/stellar_genesis/'
STATIC = ('model-en.html', 'model-fr.html', 'model-theme.css', 'model-ui.js', 'capacity-en.png',
          'capacity-fr.png', 'scenario-results.json', 'scenario-results.csv', 'model-verification.json')
MODELS = {name: DOCS + name for name in STATIC}
MODELS.update({'scenarios.json': LAB + 'scenarios.json', 'criteria-en.md': LAB + 'PROSPECTIVE-PLAN.md',
               'criteria-fr.md': LAB + 'PROSPECTIVE-PLAN-FR.md'})
PORTALS = {'index.html': 'en', 'docs.html': 'en', 'worldwide.html': 'en',
           'fr.html': 'fr', 'docs-fr.html': 'fr', 'worldwide-fr.html': 'fr'}
PUBLIC_FILES = ROOT_FILES | {'stellar/' + name for name in MODELS}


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


def expected(root=ROOT):
    root = Path(root)
    files = {name: read_file(root, 'explorer/' + name) for name in ROOT_FILES}
    for name, lang in PORTALS.items():
        label = 'Capacity model' if lang == 'en' else 'Modèle de capacité'
        files[name] = insert_nav(files[name].decode(), f'<a href="stellar/model-{lang}.html">{label}</a>').encode()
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
            url = urlsplit(value)
            if url.scheme:
                check(url.scheme == 'https' and url.hostname, f'unexpected external target in {name}: {value}')
                continue
            check(not url.netloc and not url.path.startswith('/') and not url.query,
                  f'non-portable local route in {name}: {value}')
            target = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(url.path))) if url.path else name
            check(target in files, f'missing public target in {name}: {value}')
            if target in pages and url.fragment:
                check(unquote(url.fragment) in pages[target].ids, f'missing public fragment in {name}: {value}')
    for name, lang in PORTALS.items():
        check(f'stellar/model-{lang}.html' in pages[name].links, f'missing matching model in {name}')


def verify_tree(output, files):
    check(output.is_dir() and not output.is_symlink(), 'choose a regular staged public directory')
    check({p.name for p in output.iterdir()} == ROOT_FILES | {'stellar'}, 'unexpected or absent root entry')
    sub = output / 'stellar'
    check(sub.is_dir() and not sub.is_symlink() and {p.name for p in sub.iterdir()} == set(MODELS),
          'unexpected or absent stellar publication entry')
    for name, data in files.items():
        check(read_file(output, name) == data, f'staged public bytes differ: {name}')
    verify_links(files)


def stage(output, files):
    check(not output.exists() and not output.is_symlink(), 'choose a new public output directory')
    with TemporaryDirectory(dir=output.parent) as temp:
        directory = Path(temp) / 'site'
        (directory / 'stellar').mkdir(parents=True)
        for name, raw in files.items():
            (directory / name).write_bytes(raw)
        verify_tree(directory, files)
        os.rename(directory, output)


def current_inputs(root, previous, candidate):
    paths = ['explorer', 'scripts/stage_public_explorer.py', 'scripts/verify_explorer_snapshot.py', *sorted(set(MODELS.values()))]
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
