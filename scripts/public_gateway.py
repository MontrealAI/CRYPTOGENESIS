"""Build the bilingual public gateway from the release snapshot and evidence registry."""
import argparse
from datetime import date, datetime
from html import escape
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

REPO = 'https://github.com/MontrealAI/CRYPTOGENESIS'
SITE = 'https://montrealai.github.io/CRYPTOGENESIS/'
API = 'https://api.github.com/repos/MontrealAI/CRYPTOGENESIS'
INPUTS = ('docs/public-state.json', 'docs/public-ecosystem.json', 'docs/public-gateway.css', 'scripts/public_gateway.py')
ROUTES = {
    'en': {'status': 'status.html', 'atlas': 'index.html', 'library': 'library.html'},
    'fr': {'status': 'etat.html', 'atlas': 'fr.html', 'library': 'bibliotheque.html'},
}
READBACK = 'docs/evidence/rc14-public-download-verification.json'
FILES = {'public-state.json', 'gateway.css', 'rc14-download-readback.json'} | {name for routes in ROUTES.values() for name in routes.values()}
STATUSES = {
    'published-test': ('Published TEST', 'TEST publié'),
    'qualified-test': ('Qualified TEST', 'TEST qualifié'),
    'implemented': ('Implemented', 'Mis en œuvre'),
    'research': ('Research', 'Recherche'),
    'proposed': ('Proposed', 'Proposé'),
    'protected': ('Protected process', 'Processus protégé'),
    'review-pending': ('Integration review', 'Intégration en révision'),
    'strategy': ('Strategic objective', 'Objectif stratégique'),
}
COPY = {
    'en': {
        'home': 'index.html', 'language': 'Français', 'skip': 'Skip to content', 'nav': 'Public gateway',
        'status': 'Network & releases', 'atlas': 'Ecosystem atlas', 'library': 'Founding library',
        'status_intro': 'Check what you can download, what has been exercised in TEST, and which founding decisions remain pending.',
        'atlas_intro': 'Explore the tools, research and institutions behind the sovereign economy. Each entry identifies its demonstrated scope and links to evidence.',
        'library_intro': 'Read the founding vision, follow a practical guide or reproduce a technical result. Historical records retain their original edition and scope.',
        'as_of': 'Records observed', 'data': 'Public evidence registry (JSON)', 'platforms': 'Wallet downloads',
        'test': 'Latest published TEST release', 'source': 'Source revision', 'inventory': 'Complete artifact inventory',
        'assets': 'published assets', 'release': 'Release notes and downloads', 'verify': 'Verify the release',
        'authenticate': 'Obtain the expected source and manifest digest through a trusted independent channel. Verify the publisher attestation for the manifest, then check each downloaded file before running it.',
        'test_scope': 'This immutable prerelease uses valueless TEST units. The RC.13 controlled commissioning authorization applies to that earlier release.',
        'readback': 'RC.14 public download and Linux wallet receipt (JSON)',
        'consumer': 'RC.13 installation evidence', 'commission': 'RC.13 commissioning authorization', 'more': 'Evidence and archives',
        'founding': 'Founding software and Genesis', 'software': 'Founding software', 'founding_impl': 'Founding implementation',
        'get_founding': 'Download the founding release',
        'browser': 'Browser-native SOV', 'constitution': 'Constitutional adoption', 'production': 'Production commissioning',
        'finance': 'Financial Genesis', 'pending': 'Pending public record',
        'unpublished': 'No public founding software release in this record.', 'published': 'Published immutable founding software.',
        'merged': 'Merged into the canonical repository.', 'browser_pending': 'Qualified in an isolated integration branch. Canonical integration is under review.',
        'browser_merged': 'Merged into the canonical repository. Qualification applies to its documented scope.',
        'archive': 'Historical TEST explorer', 'snapshot': 'Snapshot (JSON)', 'ledger': 'Ledger (JSONL)', 'archive_scope': 'Browse the recorded single-host TEST history and download the certified archive.',
        'operations': 'Software publication procedure', 'authority': 'Published software direction', 'manifest': 'Checksum manifest',
        'signature': 'Publisher attestation', 'provenance': 'Build provenance', 'view_releases': 'All releases',
    },
    'fr': {
        'home': 'fr.html', 'language': 'English', 'skip': 'Aller au contenu', 'nav': 'Portail public',
        'status': 'État du réseau et versions', 'atlas': 'Atlas de l’écosystème', 'library': 'Bibliothèque fondatrice',
        'status_intro': 'Consultez les logiciels téléchargeables, les résultats obtenus en TEST et les décisions fondatrices encore en attente.',
        'atlas_intro': 'Explorez les outils, les travaux de recherche et les institutions de l’économie souveraine. Chaque fiche précise la portée démontrée et donne accès aux preuves.',
        'library_intro': 'Lisez la vision fondatrice, suivez un guide pratique ou reproduisez un résultat technique. Chaque archive conserve son édition et sa portée d’origine.',
        'as_of': 'Relevé du', 'data': 'Registre public des preuves (JSON)', 'platforms': 'Téléchargements du portefeuille',
        'test': 'Dernière version TEST publiée', 'source': 'Révision source', 'inventory': 'Inventaire complet des fichiers',
        'assets': 'fichiers publiés', 'release': 'Notes de version et téléchargements', 'verify': 'Vérifier la version',
        'authenticate': 'Obtenez la révision source et l’empreinte du manifeste auprès d’une source indépendante de confiance. Authentifiez l’attestation du manifeste, puis vérifiez chaque fichier téléchargé avant de l’exécuter.',
        'test_scope': 'Cette préversion immuable utilise des unités TEST sans valeur financière. L’autorisation de mise en service contrôlée de la RC.13 s’applique à cette version antérieure.',
        'readback': 'Reçu RC.14 des téléchargements et du portefeuille Linux (JSON)',
        'consumer': 'Preuves d’installation RC.13', 'commission': 'Autorisation de mise en service RC.13', 'more': 'Preuves et archives',
        'founding': 'Logiciel fondateur et Genèse', 'software': 'Logiciel fondateur', 'founding_impl': 'Mise en œuvre fondatrice',
        'get_founding': 'Télécharger la version fondatrice',
        'browser': 'SOV natif dans le navigateur', 'constitution': 'Adoption constitutionnelle', 'production': 'Mise en service de production',
        'finance': 'Genèse financière', 'pending': 'En attente d’une preuve publique',
        'unpublished': 'Aucune publication du logiciel fondateur dans ce relevé.', 'published': 'Logiciel fondateur immuable publié.',
        'merged': 'Intégré au dépôt canonique.', 'browser_pending': 'Qualifié dans une branche isolée. L’intégration canonique est en révision.',
        'browser_merged': 'Intégré au dépôt canonique. La qualification s’applique au périmètre documenté.',
        'archive': 'Explorateur TEST historique', 'snapshot': 'Instantané (JSON)', 'ledger': 'Registre (JSONL)', 'archive_scope': 'Consultez l’historique TEST enregistré sur un seul hôte et téléchargez l’archive certifiée.',
        'operations': 'Procédure de publication logicielle', 'authority': 'Directive publique de publication', 'manifest': 'Manifeste des empreintes',
        'signature': 'Attestation de publication', 'provenance': 'Provenance de la compilation', 'view_releases': 'Toutes les versions',
    },
}


def load(root, read_file):
    state = json.loads(read_file(root, INPUTS[0]))
    atlas = json.loads(read_file(root, INPUTS[1]))
    release = json.loads(read_file(root, 'docs/genesis-premier/release.json'))
    validate(state, release, atlas)
    for path in ('README.md', 'README.fr.md'):
        copy = read_file(root, path).decode()
        require(release['release_url'] in copy and str(release['asset_count']) in copy,
                f'featured TEST release or inventory count differs in {path}')
        software = state['founding_software']
        if software['status'] == 'published':
            require(f'{REPO}/releases/tag/{software["tag"]}' in copy, f'founding release link is missing in {path}')
    historic_url = f'{REPO}/releases/tag/{state["hosted_test_consumer"]["tag"]}'
    for path in ('docs/genesis-premier/index.html', 'docs/genesis-premier/fr.html'):
        require(historic_url in read_file(root, path).decode(), f'Genesis historical release link differs in {path}')
    return state, release, atlas


def require(condition, message):
    if not condition:
        raise ValueError(message)


def bilingual(mapping):
    return set(mapping) == set(ROUTES) and all(isinstance(word, str) and word.strip() for word in mapping.values())


def validate(state, release, atlas):
    require(state['schema'] == 'sovereign.public-state.v1', 'unsupported public state schema')
    date.fromisoformat(state['observed_on'])
    require(re.fullmatch(r'[0-9a-f]{40}', state['observed_main']), 'invalid observed main source')
    require(release['immutable'] is True and release['prerelease'] is True
            and release['release_url'] == f'{REPO}/releases/tag/{release["release"]}'
            and re.fullmatch(r'[0-9a-f]{40}', release['source']), 'invalid published TEST release identity')
    validate_hosted_consumer(state['hosted_test_consumer'], release)
    inventory = release['assets']
    names = {item['name'] for item in inventory}
    require(len(names) == len(inventory) == release['asset_count'] and type(release['release_id']) is int
            and all(type(item['bytes']) is int and item['bytes'] > 0
                    and re.fullmatch(r'[a-zA-Z0-9._-]+', item['name'])
                    and re.fullmatch(r'[0-9a-f]{64}', item['sha256']) for item in inventory), 'invalid TEST inventory')
    require(set(downloads(release).values()) <= names, 'current platform or verification file absent from inventory')
    browser = state['browser_access']
    founding = state['founding_implementation']
    require(founding['status'] == 'merged'
            and all(re.fullmatch(r'[0-9a-f]{40}', founding[key]) for key in ('qualified_source', 'tree', 'merge')),
            'invalid founding implementation record')
    require(all(re.fullmatch(r'[0-9a-f]{40}', browser[key]) for key in ('qualified_source', 'tree'))
            and ((browser['status'] == 'isolated-qualified' and browser['integration_merge'] is None)
                 or (browser['status'] == 'canonical' and re.fullmatch(r'[0-9a-f]{40}', browser['integration_merge'] or ''))),
            'invalid browser qualification record')
    software = state['founding_software']
    require((software['status'] == 'unpublished' and software['release_id'] is None)
            or (software['status'] == 'published'
                and type(software['release_id']) is int and software['release_id'] > 0
                and type(software['asset_count']) is int and software['asset_count'] > 0
                and re.fullmatch(r'[0-9a-f]{64}', software['manifest_sha256'])
                and all(re.fullmatch(r'[0-9a-f]{40}', software[key]) for key in ('source', 'tree'))
                and datetime.fromisoformat(software['published_at'].replace('Z', '+00:00')).tzinfo is not None),
            'missing publication evidence')
    if software['status'] == 'published':
        validate_stable_inventory(software)
    for name in ('constitutional_adoption', 'production_commissioning', 'financial_genesis'):
        entry = state[name]
        # A final state requires a separate, attributable public receipt and reviewed rendering support.
        require(entry == {'status': 'pending', 'public_receipt': None}, f'{name} needs a reviewed public receipt and renderer')
    require(state['public_network'] == {'status': 'historical-test', 'snapshot': 'snapshot.json', 'ledger': 'ledger.jsonl'},
            'public explorer scope differs from the historical TEST archive')
    for category, entries in atlas.items():
        ids = set()
        for entry in entries:
            key = entry['id']
            require(re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', key) and key not in ids, f'invalid or duplicate ID: {key}')
            ids.add(key)
            require(bilingual(entry['description']) and entry['links'], f'missing bilingual text or evidence: {key}')
            if category == 'capabilities':
                require(entry['status'] in STATUSES and entry['name'].strip(), f'invalid capability: {key}')
            else:
                require(bilingual(entry['title']), f'missing bilingual title: {key}')
            for item in entry['links']:
                url = urlsplit(item['href'])
                require(bilingual(item['label']) and (url.scheme == 'https' and url.netloc
                        or not url.scheme and not url.netloc and not url.path.startswith('/') and url.path),
                        f'invalid evidence link: {key}')
    require(set(atlas) == {'capabilities', 'library'} and all(atlas.values()), 'incomplete ecosystem registry')
    ledger = next(row for row in atlas['capabilities'] if row['id'] == 'sovereign-omega')
    require(any(item['href'] == release['release_url'] for item in ledger['links']),
            'atlas must link to the registered current TEST release')
    access = next(row for row in atlas['capabilities'] if row['id'] == 'sovereign-access')
    require(access['status'] == ('review-pending' if browser['status'] == 'isolated-qualified' else 'implemented'),
            'browser status differs across the public registry')


def validate_hosted_consumer(receipt, release):
    """Keep the later hosted consumer observation distinct from the dated release snapshot."""
    require(receipt['tag'] == 'sovereign-testnet-v0.1.0-rc.14'
            and re.fullmatch(r'[0-9a-f]{40}', receipt['source'])
            and re.fullmatch(r'[0-9a-f]{64}', receipt['manifest_sha256'])
            and type(receipt['release_id']) is int and type(receipt['run_id']) is int
            and receipt['financial_activation'] is False, 'invalid hosted TEST consumer scope')
    date.fromisoformat(receipt['observed_on'])
    platforms = receipt['platforms']
    require(len(platforms) == 3
            and {row['platform'] for row in platforms} == {'ubuntu-24.04', 'macos-15', 'windows-2025'}
            and len({row['job_id'] for row in platforms}) == 3
            and all(type(row['job_id']) is int and row['conclusion'] == 'success'
                    and isinstance(row['scope'], str) and row['scope'].strip() for row in platforms),
            'incomplete hosted TEST consumer evidence')
    if receipt['tag'] == release['release']:
        manifest = next(row for row in release['assets'] if row['name'] == 'SHA256SUMS')
        require(receipt['release_id'] == release['release_id']
                and receipt['source'] == release['source']
                and receipt['manifest_sha256'] == manifest['sha256'],
                'hosted consumer evidence differs from registered release')


def hosted_consumer_notice(receipt, lang):
    run = f'{REPO}/actions/runs/{receipt["run_id"]}'
    description = (
        'RC.14 passed hosted clean-machine wallet installation and valueless TEST verification on Linux, macOS and Windows. The linked jobs identify the runner and scope.'
        if lang == 'en' else
        'La RC.14 a réussi l’installation du portefeuille sur des machines hébergées propres et les vérifications TEST sans valeur financière sous Linux, macOS et Windows. Les liens précisent les environnements et la portée des essais.')
    label = 'Hosted consumer evidence' if lang == 'en' else 'Preuves de qualification hébergée'
    jobs = ' · '.join(link(f'{run}/job/{row["job_id"]}', row['platform']) for row in receipt['platforms'])
    return f'<p>{description} {link(run, label)} · {jobs}.</p>'


def current_consumer_notice(state, release, lang):
    receipt = state['hosted_test_consumer']
    return hosted_consumer_notice(receipt, lang) if receipt['tag'] == release['release'] else ''


def commissioning_notice(state, release, lang):
    evidence = release['authorized_test_commissioning']
    description = ('RC.13 is the authorized controlled TEST commissioning baseline.' if lang == 'en' else
                   'La RC.13 est la version de référence autorisée pour la mise en service TEST contrôlée.')
    return (f'<p>{description} {link(evidence["authorization"], COPY[lang]["commission"])} · '
            f'{link(evidence["consumer_verification"], COPY[lang]["consumer"])}.</p>'
            + current_consumer_notice(state, release, lang))


def validate_readback(release, raw):
    receipt = json.loads(raw)
    require(receipt['tag'] == 'sovereign-testnet-v0.1.0-rc.14' and receipt['financial_activation'] is False
            and receipt['installed_linux_history']['receipt']['verified'] is True, 'invalid historical readback scope')
    if receipt['tag'] == release['release']:
        manifest = next(row for row in release['assets'] if row['name'] == 'SHA256SUMS')
        require(receipt['release_id'] == release['release_id'] and receipt['source'] == release['source']
                and receipt['assets_verified'] == release['asset_count']
                and receipt['asset_total_bytes'] == sum(row['bytes'] for row in release['assets'])
                and receipt['manifest_attestation']['manifest_sha256'] == manifest['sha256'],
                'public TEST readback differs from registered release')


def downloads(release):
    prefix = f'SOVEREIGN-WALLET-{release["source"][:12]}'
    return {'Linux x86-64': f'{prefix}.tar.gz', 'macOS Arm64': f'{prefix}-macos.zip', 'Windows x64': f'{prefix}-windows-x64.zip',
            'manifest': 'SHA256SUMS', 'signature': 'SHA256SUMS.sigstore.json', 'provenance': 'provenance.json'}


def link(href, label, css=''):
    classname = f' class="{css}"' if css else ''
    return f'<a{classname} href="{escape(href)}">{escape(label)}</a>'


def card_links(items, lang):
    return ''.join(f'<li>{link(item["href"] if urlsplit(item["href"]).scheme else "../" + item["href"], item["label"][lang])}</li>'
                   for item in items)


def stable_downloads(software):
    prefix = f'SOVEREIGN-WALLET-{software["source"][:12]}'
    return [prefix + suffix for suffix in ('.tar.gz', '-macos.zip', '-windows-x64.zip',
                                           '-browser.html', '-browser-relay.html')]


def validate_stable_inventory(software):
    assets = software['assets']
    names = {row['name'] for row in assets}
    require(software['financial_activation'] is False
            and len(names) == len(assets) == software['asset_count']
            and set(stable_downloads(software)) | {'repository-software-manifest.json', 'SHA256SUMS',
                                                  'SHA256SUMS.sigstore.json'} <= names
            and all(type(row['bytes']) is int and row['bytes'] > 0
                    and re.fullmatch(r'[A-Za-z0-9._-]+', row['name'])
                    and re.fullmatch(r'[0-9a-f]{64}', row['sha256']) for row in assets),
            'invalid founding software inventory')
    require(next(row['sha256'] for row in assets if row['name'] == 'repository-software-manifest.json')
            == software['manifest_sha256'], 'founding manifest digest differs')
    receipt = software['consumer_verification']
    require(receipt['scope'] == 'hosted-public-installation-and-valueless-test'
            and datetime.fromisoformat(receipt['observed_at'].replace('Z', '+00:00')).tzinfo is not None,
            'invalid stable consumer scope')
    rows = receipt['platforms']
    require(len(rows) == 4 and {row['platform'] for row in rows}
            == {'Linux x86-64', 'macOS Apple Silicon', 'Windows x64', 'macOS Intel'}
            and all(type(row['run_id']) is int and row['run_id'] > 0
                    and ((row['status'] == 'success' and type(row['job_id']) is int and row['job_id'] > 0)
                         or (row['status'] == 'not-established' and row['job_id'] is None)) for row in rows),
            'invalid stable consumer evidence')


def founding_download_section(state, lang):
    software = state['founding_software']
    if software['status'] != 'published':
        return ''
    words = COPY[lang]
    validate_stable_inventory(software)
    url = f'{REPO}/releases/tag/{software["tag"]}'
    base = f'{REPO}/releases/download/{software["tag"]}/'
    labels = ['Linux x86-64', 'macOS (Arm64 / Intel)', 'Windows x64',
              'Portable browser wallet' if lang == 'en' else 'Portefeuille portatif pour navigateur',
              'Browser relay' if lang == 'en' else 'Relais pour navigateur']
    packages = ''.join(f'<li>{link(base + name, label)}</li>'
                       for name, label in zip(stable_downloads(software), labels))
    boundary = ('Published software only. Constitutional adoption, production commissioning and financial Genesis remain pending.'
                if lang == 'en' else
                'Distribution logicielle seulement. L’adoption constitutionnelle, la mise en service de production et la Genèse financière demeurent en attente.')
    receipt = software['consumer_verification']
    rows = []
    for row in receipt['platforms']:
        run = f'{REPO}/actions/runs/{row["run_id"]}'
        if row['status'] == 'success':
            result = 'Passed' if lang == 'en' else 'Réussi'
            run += f'/job/{row["job_id"]}'
        else:
            result = 'Not established in this record; see follow-up' if lang == 'en' else 'Non établi dans ce relevé; voir le suivi'
        rows.append(f'<li>{link(run, row["platform"])} — {result}</li>')
    heading = 'Hosted public installation evidence (valueless TEST)' if lang == 'en' else 'Preuves d’installation hébergée (TEST sans valeur financière)'
    guide = f'{REPO}/blob/{software["source"]}/docs/SOVEREIGN-PRODUCTION-PUBLICATION.md'
    verification = ' · '.join(link(base + name, label) for name, label in (
        ('repository-software-manifest.json', words['inventory']), ('SHA256SUMS', words['manifest']),
        ('SHA256SUMS.sigstore.json', words['signature'])))
    return (f'<section class="vision-section home-release" aria-labelledby="stable-release">'
            f'<h2 id="stable-release">SOVEREIGN Ω v1.0.0 — GENESIS ∞</h2>'
            f'<p>{words["published"]} {software["asset_count"]} {words["assets"]}. {boundary}</p>'
            f'<p><time datetime="{software["published_at"]}">{software["published_at"]}</time> · '
            f'{words["source"]} <code>{software["source"]}</code></p>'
            f'<p>{link(url, words["get_founding"], "button primary")}</p>'
            f'<h3>{words["platforms"]}</h3><ul class="gateway-pills">{packages}</ul>'
            f'<p>{words["authenticate"]} {link(guide, words["verify"])}.</p><p>{verification}</p>'
            f'<h3>{heading}</h3><p><time datetime="{receipt["observed_at"]}">{receipt["observed_at"]}</time></p>'
            f'<ul>{"".join(rows)}</ul></section>')


def render_status(state, release, lang):
    words = COPY[lang]
    path = f'{REPO}/releases/download/{release["release"]}/'
    package_links = downloads(release)
    platforms = ''.join(f'<li>{link(path + filename, platform)}</li>' for platform, filename in list(package_links.items())[:3])
    verification = [link(path + package_links[key], words[key]) for key in ('manifest', 'signature', 'provenance')]
    evidence = release['authorized_test_commissioning']
    founding, browser, software = (state[key] for key in ('founding_implementation', 'browser_access', 'founding_software'))
    founding_link = link(f'{REPO}/pull/{founding["pr"]}', f'PR #{founding["pr"]}')
    browser_links = ' · '.join(link(f'{REPO}/pull/{browser[key]}', f'PR #{browser[key]}') for key in ('isolated_pr', 'integration_pr'))
    software_link = (link(f'{REPO}/releases/tag/{software["tag"]}', software['tag']) if software['status'] == 'published'
                     else link(software['evidence_url'], words['authority']))
    if software['status'] == 'published':
        software_link += f' · {software["asset_count"]} {words["assets"]} · '
        software_link += link(software['evidence_url'], words['provenance'])
    browser_key = {'canonical': 'browser_merged', 'isolated-qualified': 'browser_pending'}[browser['status']]
    founding_states = [(words['software'], words[software['status']], software_link),
                       (words['founding_impl'], words['merged'], founding_link),
                       (words['browser'], words[browser_key], browser_links),
                       *((words[key], words['pending'], '') for key in ('constitution', 'production', 'finance'))]
    states = ''.join(f'<div><dt>{label}</dt><dd>{description} {ref}</dd></div>'
                     for label, description, ref in founding_states)
    name = release['release'].split('-')[-1].upper()
    consumer_scope = current_consumer_notice(state, release, lang)
    verifier = '../verify-release.html' + ('#fr' if lang == 'fr' else '')
    home = words['home']
    return founding_download_section(state, lang) + f'''<section aria-labelledby="test"><h2 id="test">{words['test']} · {name}</h2>
<p>{words['test_scope']}</p><p><time datetime="{release['published_at']}">{release['published_at'][:10]}</time> · {release['asset_count']} {words['assets']}</p>
<p>{words['source']} <code>{release['source']}</code></p><h3>{words['platforms']}</h3>
<ul class="gateway-pills">{platforms}</ul><p>{words['authenticate']}</p>
<p class="gateway-links">{' · '.join(verification)} · {link(verifier, words['verify'])}</p>
<p>{link(release['release_url'], words['release'])} · {link('public-state.json', words['inventory'])}</p>
{consumer_scope}<p>{link(evidence['authorization'], words['commission'])} · {link(evidence['consumer_verification'], words['consumer'])} · {link('rc14-download-readback.json', words['readback'])}</p></section>
<section aria-labelledby="genesis"><h2 id="genesis">{words['founding']}</h2><dl class="gateway-grid">{states}</dl>
<p>{link(f'{REPO}/blob/{state["observed_main"]}/docs/SOVEREIGN-PRODUCTION-PUBLICATION.md', words['operations'])}</p></section>
<section aria-labelledby="archive"><h2 id="archive">{words['archive']}</h2><p>{words['archive_scope']}</p>
<p>{link(f'../{home}#archive', words['archive'])} · {link('../snapshot.json', words['snapshot'])} · {link('../ledger.jsonl', words['ledger'])}</p></section>'''


def render_cards(entries, lang, atlas):
    index = 0 if lang == 'en' else 1
    cards = []
    for item in entries:
        label = f'<p class="gateway-label">{STATUSES[item["status"]][index]}</p>' if atlas else ''
        name = item['name'] if atlas else item['title'][lang]
        cards.append(f'<article id="{item["id"]}">{label}<h2>{escape(name)}</h2>'
                     f'<p>{escape(item["description"][lang])}</p><ul>{card_links(item["links"], lang)}</ul></article>')
    return '<div class="gateway-grid">' + ''.join(cards) + '</div>'


def render_page(kind, lang, state, body):
    words, routes = COPY[lang], ROUTES[lang]
    other = 'fr' if lang == 'en' else 'en'
    page = routes[kind]
    alternate = ROUTES[other][kind]
    nav = ' '.join(f'<a href="{url}"' + (' aria-current="page"' if key == kind else '') + f'>{words[key]}</a>'
                   for key, url in routes.items())
    return f'''<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; base-uri 'none'; form-action 'none'">
<meta name="description" content="{escape(words[kind + '_intro'])}"><title>{words[kind]} · SOVEREIGN Ω</title>
<link rel="canonical" href="{SITE}ecosystem/{page}"><link rel="alternate" hreflang="{other}" href="{alternate}">
<link rel="stylesheet" href="../style.css"><link rel="stylesheet" href="gateway.css"></head>
<body class="gateway"><a class="skip" href="#main">{words['skip']}</a>
<header><div class="wrap topbar"><a class="wordmark" href="../{words['home']}" aria-label="Ω SOVEREIGN"><span aria-hidden="true">Ω</span> SOVEREIGN</a>
<nav aria-label="{words['nav']}">{nav} <a href="{alternate}" lang="{other}" hreflang="{other}">{words['language']}</a></nav></div></header>
<main id="main" class="wrap"><div class="gateway-intro"><h1>{words[kind]}</h1><p class="lead">{words[kind + '_intro']}</p>
<p class="gateway-observed">{words['as_of']} <time datetime="{state['observed_on']}">{state['observed_on']}</time> · {link('public-state.json', words['data'])}</p></div>
{body}</main><footer><div class="wrap">{link(REPO, 'MONTREAL.AI · SOVEREIGN Ω')} · {link(REPO + '/releases', words['view_releases'])}</div></footer></body></html>
'''


def publish(state, release, atlas, css):
    data = {**state, 'latest_test_release': release, 'routes': ROUTES, **atlas}
    files = {'gateway.css': css, 'public-state.json': (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode()}
    for lang, routes in ROUTES.items():
        bodies = {'status': render_status(state, release, lang),
                  'atlas': render_cards(atlas['capabilities'], lang, True),
                  'library': render_cards(atlas['library'], lang, False)}
        for kind, name in routes.items():
            files[name] = render_page(kind, lang, state, bodies[kind]).encode()
    return files


def api_json(path):
    headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'sovereign-public-state-check'}
    token = os.environ.get('GH_TOKEN')
    if token:
        headers['Authorization'] = f'Bearer {token}'
    with urlopen(Request(API + path, headers=headers), timeout=20) as response:
        return json.load(response)


def check_hosted_consumer(receipt):
    path = f'/actions/runs/{receipt["run_id"]}'
    run = api_json(path)
    require(run['head_sha'] == receipt['source']
            and run['head_branch'] == f'verification/{receipt["tag"]}'
            and run['path'] == '.github/workflows/testnet-published-consumer.yml'
            and run['event'] == 'workflow_dispatch' and run['status'] == 'completed'
            and run['conclusion'] == 'success', 'hosted TEST consumer run identity or outcome differs')
    registered = {row['job_id']: (f'consume ({row["platform"]})', row['conclusion'])
                  for row in receipt['platforms']}
    jobs = api_json(path + f'/attempts/{run["run_attempt"]}/jobs?per_page=100')
    observed = {job['id']: (job['name'], job['conclusion']) for job in jobs['jobs']
                if job['status'] == 'completed' and job['name'].startswith('consume (')}
    require(observed == registered, 'hosted TEST consumer jobs differ from the registered platform receipts')


def check_live(state, release):
    observed = api_json('/releases?per_page=30')
    tags = [item for item in observed if item['prerelease'] and not item['draft']
            and re.fullmatch(r'sovereign-testnet-v[0-9.]+-rc\.[0-9]+', item['tag_name'])]
    require(tags and max(tags, key=lambda item: item['published_at'])['tag_name'] == release['release'],
            'latest published TEST release differs; update the public release record')
    current = api_json('/releases/tags/' + quote(release['release']))
    api_assets = {item['name']: (item['size'], item['digest']) for item in current['assets']}
    registered = {item['name']: (item['bytes'], 'sha256:' + item['sha256']) for item in release['assets']}
    tag = api_json('/git/ref/tags/' + quote(release['release']))
    target = tag['object']
    if target['type'] == 'tag':
        target = api_json('/git/tags/' + target['sha'])['object']
    require(current['id'] == release['release_id'] and current['immutable'] and current['prerelease']
            and current['published_at'] == release['published_at'] and registered == api_assets
            and target['type'] == 'commit' and target['sha'] == release['source'],
            'published TEST source, inventory, or release metadata differs')
    check_hosted_consumer(state['hosted_test_consumer'])
    software = state['founding_software']
    try:
        published = api_json('/releases/tags/' + quote(software['tag']))
    except HTTPError as error:
        if error.code != 404:
            raise
        published = None
    if software['status'] == 'published':
        stable_target = api_json('/git/ref/tags/' + quote(software['tag']))['object']
        if stable_target['type'] == 'tag':
            stable_target = api_json('/git/tags/' + stable_target['sha'])['object']
        manifest = next((item for item in (published or {}).get('assets', [])
                         if item['name'] == 'repository-software-manifest.json'), None)
        require(published and published['id'] == software['release_id'] and published['immutable']
                and not published['draft'] and not published['prerelease']
                and published['published_at'] == software['published_at']
                and {item['name']: (item['size'], item['digest']) for item in published['assets']}
                == {item['name']: (item['bytes'], 'sha256:' + item['sha256']) for item in software['assets']}
                and stable_target['type'] == 'commit' and stable_target['sha'] == software['source']
                and api_json('/git/commits/' + software['source'])['tree']['sha'] == software['tree']
                and manifest and manifest['digest'] == 'sha256:' + software['manifest_sha256'],
                'founding publication record differs')
    else:
        require(published is None or published['draft'], 'founding software is now public; reconcile its evidence')
    founding = state['founding_implementation']
    merged = api_json(f'/pulls/{founding["pr"]}')
    require(merged['merged'] and merged['merge_commit_sha'] == founding['merge']
            and merged['head']['sha'] == founding['qualified_source']
            and api_json('/git/commits/' + founding['qualified_source'])['tree']['sha'] == founding['tree'],
            'founding integration identity differs; reconcile the evidence')
    browser = state['browser_access']
    isolated = api_json(f'/pulls/{browser["isolated_pr"]}')
    require(isolated['head']['sha'] == browser['qualified_source']
            and api_json('/git/commits/' + browser['qualified_source'])['tree']['sha'] == browser['tree'],
            'isolated browser qualification identity differs; reconcile the evidence')
    canonical = api_json(f'/pulls/{browser["integration_pr"]}')
    require((browser['status'] == 'canonical') == canonical['merged']
            and (browser['status'] != 'canonical' or browser['integration_merge'] == canonical['merge_commit_sha']),
            'browser integration status differs; reconcile the evidence')
    print(f'Verified current TEST release {release["release_id"]}, exact source and {len(registered)} asset metadata records.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-live', action='store_true', required=True)
    parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    state, release, _ = load(root, lambda base, name: (base / name).read_bytes())
    check_live(state, release)
