"""Build the bilingual public gateway from the release snapshot and evidence registry."""
import argparse
from datetime import date, datetime
from hashlib import sha256
from html import escape
from io import BytesIO
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen
from zipfile import ZipFile

import public_edition

REPO = 'https://github.com/MontrealAI/CRYPTOGENESIS'
SITE = 'https://montrealai.github.io/CRYPTOGENESIS/'
API = 'https://api.github.com/repos/MontrealAI/CRYPTOGENESIS'
CONSUMER_ARCHIVES = 'docs/evidence/sovereign-v1.0.0-consumers/'
SUCCESSOR_GUIDES = {'en': 'docs/GENESIS-TRANSCENDENCE-EN.md', 'fr': 'docs/GENESIS-TRANSCENDENCE-FR.md'}
INPUTS = ('docs/public-state.json', 'docs/public-ecosystem.json', 'docs/public-gateway.css', 'scripts/public_gateway.py',
          CONSUMER_ARCHIVES, public_edition.DIRECTORY, 'scripts/public_edition.py', *SUCCESSOR_GUIDES.values())
ROUTES = {
    'en': {'downloads': 'downloads.html', 'status': 'status.html', 'atlas': 'index.html', 'library': 'library.html',
           'sov_info': 'sov.html'},
    'fr': {'downloads': 'telechargements.html', 'status': 'etat.html', 'atlas': 'fr.html', 'library': 'bibliotheque.html',
           'sov_info': 'sov-fr.html'},
}
READBACK = 'docs/evidence/rc14-public-download-verification.json'
CONSUMER_TARGETS = ('linux-amd64', 'macos-arm64', 'macos-x64', 'windows-x64')
SUCCESSOR_PREVIEW = {
    'title': 'SOVEREIGN Ω vΩ.∞ — GENESIS TRANSCENDENCE ∞',
    'status': 'qualification-pending',
    'docket': 184,
    'review': 185,
}
FILES = ({'public-state.json', 'gateway.css', 'rc14-download-readback.json'}
         | {f'consumer-{target}.zip' for target in CONSUMER_TARGETS}
         | {name for routes in ROUTES.values() for name in routes.values()}
         | set(public_edition.READERS.values()))
STATUSES = {
    'published-software': ('Published software', 'Logiciel publié'),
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
        'downloads': 'Downloads',
        'downloads_intro': 'Choose a wallet for native SOV and verify your download before opening it.',
        'participation': 'Participation and installation guide', 'historical_test': 'Historical TEST editions',
        'status_intro': 'Check the release, the steps for opening the SOV network and the results of earlier TEST exercises.',
        'successor_preview': 'In qualification for native SOV. Software publication and the protected opening are pending.',
        'successor_guide': 'Successor guide', 'successor_docket': 'Engineering docket', 'successor_review': 'Draft integration',
        'sov_info': 'SOV and network participation',
        'sov_info_intro': 'See what SOV does, what is available today and what to verify before making a payment.',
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
        'get_founding': 'Download GENESIS ∞',
        'sov': 'SOV is the native currency of SOVEREIGN Ω.',
        'sov_access': 'Public SOV payments will be available after financial Genesis and the authorized opening of the network.',
        'sov_status': 'SOV network status',
        'browser': 'Browser-native SOV', 'constitution': 'Constitutional adoption', 'production': 'Production commissioning',
        'finance': 'Financial Genesis', 'opening': 'Public network opening', 'pending': 'Pending public record',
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
        'downloads': 'Téléchargements',
        'downloads_intro': 'Choisissez un portefeuille pour le SOV natif et authentifiez le fichier avant de l’ouvrir.',
        'participation': 'Guide de participation et d’installation', 'historical_test': 'Éditions TEST historiques',
        'status_intro': 'Consultez la version publiée, les étapes de l’ouverture du réseau SOV et les résultats des essais TEST.',
        'successor_preview': 'En qualification pour le SOV natif. La publication du logiciel et l’ouverture protégée sont en attente.',
        'successor_guide': 'Guide de la prochaine version', 'successor_docket': 'Dossier technique', 'successor_review': 'Intégration en cours',
        'sov_info': 'Le SOV et la participation au réseau',
        'sov_info_intro': 'Découvrez à quoi sert le SOV, ce qui est accessible aujourd’hui et les vérifications à faire avant tout paiement.',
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
        'get_founding': 'Télécharger GENESIS ∞',
        'sov': 'Le SOV est la monnaie native de SOVEREIGN Ω.',
        'sov_access': 'Les paiements en SOV seront accessibles au public après la Genèse financière et l’ouverture officielle du réseau.',
        'sov_status': 'État du réseau SOV',
        'browser': 'SOV natif dans le navigateur', 'constitution': 'Adoption constitutionnelle', 'production': 'Mise en service du réseau de production',
        'finance': 'Genèse financière', 'opening': 'Ouverture du réseau au public', 'pending': 'En attente d’une preuve publique',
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
    successor = state.get('genesis_successor')
    if successor is not None:
        for path in SUCCESSOR_GUIDES.values():
            require(read_file(root, path).decode().startswith(f'# {successor["title"]}\n'),
                    f'successor guide title differs in {path}')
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


def validate_successor_preview(record):
    require(record == SUCCESSOR_PREVIEW and type(record['docket']) is int and type(record['review']) is int,
            'successor preview requires its exact pending identity and no publication fields')


def validate(state, release, atlas):
    require(state['schema'] == 'sovereign.public-state.v1', 'unsupported public state schema')
    if 'genesis_successor' in state:
        validate_successor_preview(state['genesis_successor'])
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
    for name in ('constitutional_adoption', 'production_commissioning', 'financial_genesis', 'public_opening'):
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
    if software['status'] == 'published':
        wallet = next(row for row in atlas['capabilities'] if row['id'] == 'sovereign-key')
        require(ledger['status'] == wallet['status'] == 'published-software',
                'ledger and wallet must identify the published software')
        require(ledger['links'][0]['href'] == f'{REPO}/releases/tag/{software["tag"]}',
                'atlas must link to the official software first')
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


STABLE_PLATFORMS = {
    'Linux x86-64': ('linux-amd64', 'ubuntu-24.04'),
    'macOS Apple Silicon': ('macos-arm64', 'macos-15'),
    'macOS Intel': ('macos-x64', 'macos-15-intel'),
    'Windows x64': ('windows-x64', 'windows-2025'),
}


def stable_asset_names(software):
    source = software['source'][:12]
    core = 'CRYPTOGENESIS-SOVEREIGN-' + source
    return set(stable_downloads(software)) | {
        core + '.tar.gz', core + '.bom.json', core + '.runtime-lock.json',
        'cryptogenesis_omega-0.1.0-py3-none-any.whl',
        f'SOVEREIGN-GENESIS-VERIFIER-{source}.zip', 'sovereign-validator-linux-amd64',
        'qualified-main-runs.json', 'repository-producer-evidence.json',
        'repository-software-manifest.json', 'SHA256SUMS', 'SHA256SUMS.sigstore.json'}


def validate_stable_inventory(software):
    assets = software['assets']
    names = {row['name'] for row in assets}
    require(software['financial_activation'] is False
            and re.fullmatch(r'SOVEREIGN Ω v[0-9]+\.[0-9]+\.[0-9]+ — GENESIS ∞', software['title'])
            and software['tag'] == 'sovereign-' + software['title'].split()[2]
            and all(type(software[key]) is int and software[key] > 0 for key in (
                'publisher_attestation_id', 'immutable_release_attestation_id', 'canonical_workflows',
                'cross_host_test_jobs', 'cross_host_test_run_id'))
            and len(names) == len(assets) == software['asset_count']
            and names == stable_asset_names(software)
            and all(type(row['bytes']) is int and row['bytes'] > 0
                    and re.fullmatch(r'[a-f0-9]{64}', row['sha256']) for row in assets),
            'invalid founding software inventory')
    require(next(row['sha256'] for row in assets if row['name'] == 'repository-software-manifest.json')
            == software['manifest_sha256'], 'founding manifest digest differs')
    receipt = software['consumer_verification']
    require(receipt['scope'] == 'hosted-public-installation-and-valueless-test'
            and datetime.fromisoformat(receipt['observed_at'].replace('Z', '+00:00')).tzinfo is not None,
            'invalid stable consumer scope')
    rows = receipt['platforms']
    require(len(rows) == len(STABLE_PLATFORMS)
            and {row['platform'] for row in rows} == set(STABLE_PLATFORMS)
            and all((row['target'], row['runner']) == STABLE_PLATFORMS[row['platform']]
                    and type(row['run_id']) is int and row['run_id'] > 0
                    and row['status'] in {'success', 'not-established'} for row in rows),
            'invalid stable consumer platform evidence')
    successes = [row for row in rows if row['status'] == 'success']
    require(len({row['job_id'] for row in successes}) == len(successes)
            and len({row['artifact_id'] for row in successes}) == len(successes)
            and all(all(type(row[key]) is int and row[key] > 0 for key in ('attempt', 'job_id', 'artifact_id', 'desktop_test_height'))
                    and re.fullmatch(r'[a-f0-9]{40}', row['verifier_source'])
                    and datetime.fromisoformat(row['artifact_expires_at']).tzinfo is not None
                    and all(re.fullmatch(r'[a-f0-9]{64}', row[key]) for key in ('artifact_sha256', 'public_fetch_sha256'))
                    for row in successes), 'invalid stable consumer receipt evidence')
    require({row['target'] for row in successes} == set(CONSUMER_TARGETS),
            'the current founding edition must have verified evidence for each displayed platform')


def consumer_archives(root, read_file, software):
    files = {}
    identity = {key: software[key] for key in ('tag', 'source', 'tree', 'manifest_sha256', 'asset_count', 'published_at')}
    identity.update(id=software['release_id'], repository='MontrealAI/CRYPTOGENESIS',
                    scope='software-distribution-only', financial_activation=False, financial_admission=False,
                    immutable_release_verified=True, attestation_verified=True)
    inventory = {row['name']: {'bytes': row['bytes'], 'sha256': row['sha256']} for row in software['assets']}
    for platform in software['consumer_verification']['platforms']:
        target = platform['target']
        raw = read_file(root, CONSUMER_ARCHIVES + target + '.zip')
        require(sha256(raw).hexdigest() == platform['artifact_sha256'], f'consumer archive checksum differs: {target}')
        with ZipFile(BytesIO(raw)) as archive:
            desktop_name = 'off-checkout/desktop/wallet-journey.json'
            browser_name = 'off-checkout/portable-browser.json'
            required = {'public-fetch.json', 'installation.json', 'valueless-operation.json', desktop_name}
            if target == 'linux-amd64':
                required.add(browser_name)
            require(set(archive.namelist()) == required and len(archive.namelist()) == len(required),
                    f'consumer archive contents differ: {target}')
            fetch_raw = archive.read('public-fetch.json')
            fetch, install, operation, desktop = (json.loads(archive.read(name)) for name in
                ('public-fetch.json', 'installation.json', 'valueless-operation.json', desktop_name))
            require(sha256(fetch_raw).hexdigest() == platform['public_fetch_sha256']
                    and fetch['files'] == inventory
                    and all(entry['target'] == target
                            and all(entry['release'].get(k) == v for k, v in identity.items())
                            for entry in (fetch, install, operation))
                    and all(entry['public_fetch_sha256'] == platform['public_fetch_sha256']
                            for entry in (install, operation))
                    and operation['scope'] == 'valueless-consumer-operation'
                    and operation['desktop'] == desktop and desktop['height'] == platform['desktop_test_height']
                    and all(desktop[key] is True for key in ('verified_activity', 'qr_read_verified',
                                                            'french_mobile_qr_and_finality'))
                    and bool(install['diagnostics'])
                    and all(row['ok'] is True for row in install['diagnostics'].values()),
                    f'consumer receipt evidence differs: {target}')
            if target == 'linux-amd64':
                portable = json.loads(archive.read(browser_name))
                require(operation['portable_browser'] == portable
                        and portable['source'] == software['source']
                        and portable['independent_browser_settlement'] is True
                        and portable['wallet_sha256'] == inventory[stable_downloads(software)[3]]['sha256']
                        and portable['relay_sha256'] == inventory[stable_downloads(software)[4]]['sha256'],
                        'portable wallet consumer evidence differs')
        files[f'consumer-{target}.zip'] = raw
    return files


def check_stable_consumers(software):
    """Check original successful jobs, including a read-only follow-up on a different verifier source."""
    validate_stable_inventory(software)
    run_cache, job_cache, artifacts = {}, {}, {}
    for row in software['consumer_verification']['platforms']:
        if row['status'] != 'success':
            continue
        path = f'/actions/runs/{row["run_id"]}'
        if path not in run_cache:
            run_cache[path] = api_json(path)
        run = run_cache[path]
        original = run['path'] == '.github/workflows/production-repository-release.yml'
        require(run['id'] == row['run_id'] and run['event'] == 'workflow_dispatch'
                and run['head_sha'] == row['verifier_source']
                and run['repository']['full_name'] == run['head_repository']['full_name'] == 'MontrealAI/CRYPTOGENESIS'
                and (original and run['head_branch'] == 'release/' + software['tag']
                     and row['verifier_source'] == software['source']
                     or not original and run['path'] == '.github/workflows/production-published-consumer.yml'
                     and run['head_branch'] in ('release/' + software['tag'], 'verification/' + software['tag'])),
                'stable consumer run identity differs')
        attempt = path + f'/attempts/{row["attempt"]}/jobs?per_page=100'
        if attempt not in job_cache:
            job_cache[attempt] = api_json(attempt)['jobs']
        expected = ('verify-public / ' if original else '') + f'consume ({row["runner"]}, {row["target"]})'
        job = next((item for item in job_cache[attempt] if item['id'] == row['job_id']), None)
        require(job and job['name'] == expected and job['head_sha'] == row['verifier_source']
                and job['run_id'] == row['run_id'] and job['run_attempt'] == row['attempt']
                and (job['status'], job['conclusion']) == ('completed', 'success'),
                'stable consumer job identity or outcome differs')
        steps = {step['name']: step['conclusion'] for step in job['steps']}
        installation = ('Install and exercise the downloaded Linux, wheel and browser packages'
                        if row['target'] == 'linux-amd64'
                        else 'Install and exercise the downloaded macOS or Windows packages')
        require(steps.get('Authenticate every public asset of the immutable software release') == 'success'
                and steps.get(installation) == 'success'
                and any(name.startswith('Run actions/upload-artifact@') and result == 'success'
                        for name, result in steps.items()),
                'stable consumer download, installation or evidence upload step differs')
        if path not in artifacts:
            artifacts[path] = api_json(path + '/artifacts?per_page=100')['artifacts']
        artifact = next((item for item in artifacts[path] if item['id'] == row['artifact_id']), None)
        if artifact is None:
            require(datetime.now().astimezone() >= datetime.fromisoformat(row['artifact_expires_at']),
                    'stable consumer artifact is missing during its retention period')
        else:
            run_ref = artifact['workflow_run']
            require(artifact['name'] == f'sovereign-stable-consumer-{row["target"]}-attempt-{row["attempt"]}'
                    and artifact['digest'] == 'sha256:' + row['artifact_sha256']
                    and artifact['expires_at'] == row['artifact_expires_at']
                    and run_ref['id'] == row['run_id'] and run_ref['head_sha'] == row['verifier_source']
                    and run_ref['head_branch'] == run['head_branch'],
                    'stable consumer artifact identity or digest differs')


def participation_guide(lang, fragment=''):
    return f'{REPO}/blob/main/docs/GENESIS-PARTICIPATION-{lang.upper()}.md{fragment}'


def successor_preview(state, lang):
    record = state.get('genesis_successor')
    if record is None:
        return ''
    validate_successor_preview(record)
    words = COPY[lang]
    guide = link(f'{REPO}/blob/main/{SUCCESSOR_GUIDES[lang]}', words['successor_guide'])
    docket = link(f'{REPO}/issues/{record["docket"]}', words['successor_docket'])
    review = link(f'{REPO}/pull/{record["review"]}', words['successor_review'])
    return ('<section class="stable-release" aria-labelledby="genesis-successor">'
            f'<h2 id="genesis-successor">{escape(record["title"])}</h2><p>{words["successor_preview"]}</p>'
            f'<p>{guide} · {docket} · {review}</p></section>')


def publication_guide(lang, revision='main'):
    section = ('repository-attested-software-distribution' if lang == 'en'
               else 'diffusion-avec-attestation-du-d%C3%A9p%C3%B4t')
    return f'{REPO}/blob/{revision}/docs/SOVEREIGN-PRODUCTION-PUBLICATION.md#{section}'


def founding_download_section(state, lang, *, prefix='', full=False):
    software = state['founding_software']
    if software['status'] != 'published':
        return ''
    words = COPY[lang]
    validate_stable_inventory(software)
    url = f'{REPO}/releases/tag/{software["tag"]}'
    base = f'{REPO}/releases/download/{software["tag"]}/'
    en = lang == 'en'
    filenames = stable_downloads(software)
    status_link = link(prefix + ROUTES[lang]['status'] + '#genesis', words['sov_status'])
    guide_link = link(participation_guide(lang, '#sov'), 'How SOV works' if en else 'Comprendre le SOV')
    receipt = software['consumer_verification']
    count = sum(row['status'] == 'success' for row in receipt['platforms'])
    verified = (f'{software["asset_count"]} authenticated assets · {count}/{len(STABLE_PLATFORMS)} wallet checks passed with valueless TEST units'
                if en else f'{software["asset_count"]} fichiers authentifiés · {count}/{len(STABLE_PLATFORMS)} essais du portefeuille réussis avec des unités TEST sans valeur financière')
    opening = ('<section class="stable-release" aria-labelledby="stable-release">'
               f'<h2 id="stable-release">{escape(software["title"])}</h2>'
               f'<p><strong>{words["sov"]}</strong> {guide_link}</p>'
               f'<p>{words["sov_access"]} {status_link}</p>')
    results = f'<p class="stable-muted">{verified}</p>'
    if not full:
        return (opening + results + f'<p class="stable-actions">{link(prefix + ROUTES[lang]["downloads"], words["get_founding"], "stable-primary")} '
                f'{link(url, words["release"], "stable-secondary")}</p></section>')

    core = 'CRYPTOGENESIS-SOVEREIGN-' + software['source'][:12]
    options = (
        (filenames[3], 'Browser wallet · HTML', 'Portefeuille navigateur · HTML',
         'Sign on your device. For SOV, verify the authorized network profile and its independently obtained fingerprint.',
         'Signez sur votre appareil. Pour le SOV, vérifiez le profil réseau autorisé et son empreinte obtenue par une voie indépendante.'),
        (filenames[4], 'Browser relay · HTML', 'Relais navigateur · HTML',
         'Submit signed payments and retrieve settlement proofs. Never enter recovery words in the relay.',
         'Transmettez les paiements signés et récupérez les preuves de règlement. Ne saisissez jamais vos mots de récupération dans le relais.'),
        (filenames[0], 'Linux x86-64 wallet · TAR.GZ', 'Portefeuille Linux x86-64 · TAR.GZ',
         'Python 3.12+, OpenSSL 3.5+ and libsodium. Extract and use the included user-local installer.',
         'Python 3.12+, OpenSSL 3.5+ et libsodium. Extrayez et utilisez l’installateur fourni pour votre compte.'),
        (filenames[1], 'macOS Apple Silicon / Intel wallet · ZIP', 'Portefeuille macOS Apple Silicon / Intel · ZIP',
         'Both architectures use the same app archive. Prepare the documented Python, OpenSSL and libsodium dependencies.',
         'Les deux architectures utilisent la même archive. Installez les dépendances Python, OpenSSL et libsodium indiquées.'),
        (filenames[2], 'Windows x64 wallet · ZIP', 'Portefeuille Windows x64 · ZIP',
         'Extract the archive. The included installer uses the bundled runtime.',
         'Extrayez l’archive. L’installateur fourni utilise l’environnement d’exécution inclus.'),
    )
    assets = {row['name']: row for row in software['assets']}

    def asset(name, label):
        amount = assets[name]['bytes']
        unit, per = ('MB' if en else 'Mo', 1_000_000) if amount >= 1_000_000 else ('kB' if en else 'ko', 1_000)
        size = f'{amount / per:.2f}' if en else f'{amount / per:.2f}'.replace('.', ',')
        return f'{link(base + name, label)} <span>{size} {unit}</span>'

    packages = [f'<li>{asset(name, english if en else french)}<p>{usage if en else usage_fr}</p></li>'
                for name, english, french, usage, usage_fr in options]
    rows = []
    for row in receipt['platforms']:
        run = f'{REPO}/actions/runs/{row["run_id"]}'
        if row['status'] == 'success':
            result = 'Passed · TEST' if en else 'Réussi · TEST'
            evidence = link(f'{run}/job/{row["job_id"]}', row['platform'])
            archive = link(f'consumer-{row["target"]}.zip', 'Archived receipt' if en else 'Reçu archivé')
            rows.append(f'<li><strong>{evidence}</strong><span>{result} · {archive}</span></li>')
        else:
            result = 'Not established; see follow-up' if en else 'Non établi; voir le suivi'
            rows.append(f'<li><strong>{link(run, row["platform"])}</strong><span>{result}</span></li>')
    heading = 'Hosted platform results' if en else 'Résultats par plateforme hébergée'
    guide = publication_guide(lang)
    release_guide = link(publication_guide(lang, software['source']),
                         'Instructions at release' if en else 'Instructions d’origine')
    help_link = link(f'{REPO}/blob/main/docs/WALLET-{lang.upper()}.md#receipt-help',
                     'Wallet busy? Check a receipt without sending again' if en else
                     'Portefeuille occupé? Vérifier un reçu sans renvoyer le paiement')
    install = participation_guide(lang)
    browser = 'Browser · download both files' if en else 'Navigateur · téléchargez les deux fichiers'
    browser_scope = (
        'Neither file includes a network profile. To enroll or pay on TEST, get the authenticated profile '
        'and enrollment details from an authorized TEST operator. This site does not enroll wallets.'
        if en else
        'Aucun des deux fichiers n’inclut de profil réseau. Pour vous inscrire ou payer sur TEST, obtenez '
        'le profil authentifié et les modalités d’inscription auprès d’un opérateur TEST autorisé. '
        'Ce site n’inscrit pas de portefeuilles.'
    )
    local_test = link(participation_guide(lang, '#first-test'),
                      'Try a local Linux TEST payment without a gateway or sponsor' if en else
                      'Essayer un paiement TEST local sous Linux, sans passerelle ni parrainage')
    desktop = 'Desktop · choose one package' if en else 'Ordinateur · choisissez un seul paquet'
    verify = 'Verify your files' if en else 'Vérifier vos fichiers'
    jump = ' '.join((link('#wallets', 'Browser' if en else 'Navigateur'),
                     link('#desktop', 'Desktop' if en else 'Ordinateur'),
                     link('#verification', 'Verify' if en else 'Vérifier')))
    procedure = link(participation_guide(lang, '#verify'), 'Verification guide' if en else 'Guide de vérification')
    checker = link('../verify-release.html' + ('' if en else '#fr'),
                   'Check a file in your browser' if en else 'Vérifier un fichier dans le navigateur')
    instruction = ('Confirm the fingerprint of SHA256SUMS independently. Use it in the browser verifier for each file.'
                   if en else 'Confirmez l’empreinte de SHA256SUMS par une voie indépendante. Utilisez-la dans le vérificateur pour chaque fichier.')
    disclosure = ('The hosted results cover the recorded runner images and a valueless TEST exercise. Consult the participation guide for first-open requirements.'
                  if en else 'Les résultats couvrent les environnements hébergés indiqués et un exercice TEST sans valeur financière. Consultez le guide pour les conditions de la première ouverture.')
    validator = 'Validator · Linux x86-64' if en else 'Validateur · Linux x86-64'
    requirements = link(participation_guide(lang, '#native'),
                        'Check dependencies' if en else 'Vérifier les dépendances')
    admission = ('Verify the binary before running it. Joining a network requires an authorized assignment.'
                 if en else 'Vérifiez le fichier avant de l’exécuter. Une affectation autorisée est nécessaire pour rejoindre un réseau.')
    all_files = (
        ('cryptogenesis_omega-0.1.0-py3-none-any.whl', 'Python wheel', 'Paquet Python'),
        (core + '.tar.gz', 'Source archive', 'Archive du code source'),
        (core + '.runtime-lock.json', 'Runtime commitments', 'Engagements d’exécution'),
        (core + '.bom.json', 'Software bill of materials', 'Nomenclature logicielle'),
        ('SOVEREIGN-GENESIS-VERIFIER-' + software['source'][:12] + '.zip', 'Offline verification bundle', 'Trousse de vérification hors ligne'),
        ('repository-software-manifest.json', 'Release manifest', 'Manifeste de publication'),
        ('SHA256SUMS.sigstore.json', 'Publisher attestation bundle', 'Trousse d’attestation de l’éditeur'),
        ('qualified-main-runs.json', 'Canonical qualification record', 'Relevé de qualification canonique'),
        ('repository-producer-evidence.json', 'Producer evidence', 'Preuves de production'),
    )
    technical = ''.join(f'<li>{asset(name, english if en else french)}</li>'
                        for name, english, french in all_files)
    integrity = 'Developer and verification downloads' if en else 'Téléchargements pour le développement et la vérification'
    attestations = ' · '.join((
        link(f'{REPO}/attestations/{software["publisher_attestation_id"]}', words['provenance']),
        link(f'{REPO}/attestations/{software["immutable_release_attestation_id"]}/download',
             'GitHub release attestation' if en else 'Attestation GitHub de publication'),
        link(f'{REPO}/actions/runs/{software["cross_host_test_run_id"]}',
             f'{software["cross_host_test_jobs"]} cross-host TEST jobs' if en else
             f'{software["cross_host_test_jobs"]} tâches TEST entre hôtes'),
    ))
    canonical = (f'{software["canonical_workflows"]} canonical workflows passed' if en else
                 f'{software["canonical_workflows"]} flux canoniques réussis')
    return (opening + f'<p class="wallet-jumps">{jump}</p>'
            f'<h3 id="wallets">{browser}</h3><p>{browser_scope} {local_test}</p>'
            f'<ul class="stable-packages">{"".join(packages[:2])}</ul>'
            f'<h3 id="desktop">{desktop}</h3><ul class="stable-packages">{"".join(packages[2:])}</ul>'
            f'<p>{help_link}</p>'
            f'<p class="stable-actions">{link(install, words["participation"], "stable-primary")} '
            f'{link(url, words["release"], "stable-secondary")}</p>'
            f'<h3 id="verification">{verify}</h3><p>{instruction} {procedure}</p>'
            f'<p>{asset("SHA256SUMS", "SHA256SUMS")} · SHA-256 <code>{assets["SHA256SUMS"]["sha256"]}</code></p>'
            f'<p>{checker} · {link(guide, "Publisher verification" if en else "Authentifier l’éditeur")}</p>'
            f'<h3 id="validator">{validator}</h3>'
            f'<p>{admission} {requirements}</p>'
            f'<p>{asset("sovereign-validator-linux-amd64", "sovereign-validator-linux-amd64")} · {procedure}</p>'
            f'<details><summary>{integrity}</summary><ul class="stable-packages">{technical}</ul>'
            f'<p>{words["source"]} <code>{software["source"]}</code></p>'
            f'<p>repository-software-manifest.json · SHA-256 <code>{software["manifest_sha256"]}</code></p>'
            f'<p>{attestations} · {canonical} · {release_guide}</p></details>'
            f'<h3 id="platform-results">{heading}</h3>{results}<ul class="stable-evidence">{"".join(rows)}</ul>'
            f'<p class="stable-muted">{disclosure}</p></section>')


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
        software_link += link(f'{REPO}/attestations/{software["publisher_attestation_id"]}', words['provenance'])
        original = 'Original run including failed checks' if lang == 'en' else 'Exécution initiale avec échecs'
        follow_up = 'Intel Mac follow-up' if lang == 'en' else 'Reprise sur Mac Intel'
        intel = next(row for row in software['consumer_verification']['platforms'] if row['target'] == 'macos-x64')
        rerun = f'{REPO}/actions/runs/{intel["run_id"]}/attempts/{intel["attempt"]}'
        software_link += f' · {link(software["evidence_url"], original)} · {link(rerun, follow_up)}'
    browser_key = {'canonical': 'browser_merged', 'isolated-qualified': 'browser_pending'}[browser['status']]
    founding_states = [(words['software'], words[software['status']], software_link),
                       (words['founding_impl'], words['merged'], founding_link),
                       (words['browser'], words[browser_key], browser_links),
                       *((words[key], words['pending'], '') for key in ('constitution', 'production', 'finance', 'opening'))]
    states = ''.join(f'<div><dt>{label}</dt><dd>{description} {ref}</dd></div>'
                     for label, description, ref in founding_states)
    name = release['release'].split('-')[-1].upper()
    consumer_scope = current_consumer_notice(state, release, lang)
    verifier = '../verify-release.html' + ('#fr' if lang == 'fr' else '')
    home = words['home']
    history = f'''<details class="gateway-history"><summary>{words['historical_test']}</summary><section aria-labelledby="test"><h2 id="test">{words['test']} · {name}</h2>
<p>{words['test_scope']}</p><p><time datetime="{release['published_at']}">{release['published_at'][:10]}</time> · {release['asset_count']} {words['assets']}</p>
<p>{words['source']} <code>{release['source']}</code></p><h3>{words['platforms']}</h3>
<ul class="gateway-pills">{platforms}</ul><p>{words['authenticate']}</p>
<p class="gateway-links">{' · '.join(verification)} · {link(verifier, words['verify'])}</p>
<p>{link(release['release_url'], words['release'])} · {link('public-state.json', words['inventory'])}</p>
{consumer_scope}<p>{link(evidence['authorization'], words['commission'])} · {link(evidence['consumer_verification'], words['consumer'])} · {link('rc14-download-readback.json', words['readback'])}</p></section></details>'''
    founder = link(f'{REPO}/blob/main/docs/FOUNDING-QUALIFICATION.md#founder-{lang}',
                   'How the founding team starts Genesis' if lang == 'en' else
                   'Comment l’équipe fondatrice lance la Genèse')
    receipts = link(ROUTES[lang]['downloads'] + '#platform-results',
                    'Wallet test results' if lang == 'en' else 'Résultats des essais du portefeuille')
    return successor_preview(state, lang) + founding_download_section(state, lang) + f'''<section aria-labelledby="genesis"><h2 id="genesis">{words['founding']}</h2>
<p><strong>{words['sov_access']}</strong> {receipts}</p><dl class="gateway-grid">{states}</dl>
<p>{link(ROUTES[lang]['sov_info'], words['sov_info'])}</p>
<p>{founder} · {link(publication_guide(lang), words['operations'])}</p></section>{history}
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


def render_sov(lang):
    words, routes = COPY[lang], ROUTES[lang]
    en = lang == 'en'
    status = link(routes['status'] + '#genesis', words['sov_status'])
    practice = link(participation_guide(lang, '#first-test'),
                    'Practise with valueless TEST units' if en else 'Exercez-vous avec des unités TEST sans valeur financière')
    repo = REPO + '/blob/main/'
    governance = link(repo + 'docs/SOVEREIGN-FOUNDER-AUTHORITY.md',
                      'Founder authority and reserve rules' if en else 'Autorité fondatrice et règles des réserves')
    custody = link(repo + 'docs/WALLET-BROWSER.md#sov-profile',
                   'Verify the network profile' if en else 'Vérifier le profil réseau')
    privacy = link('https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement',
                   'GitHub’s privacy statement' if en else 'Déclaration de confidentialité de GitHub')
    support = link(REPO + '/issues', 'Public software issues' if en else 'Suivi public du logiciel')
    security = link(repo + 'SECURITY.md', 'Report a security issue' if en else 'Signaler un problème de sécurité')
    licence = link(repo + 'docs/WALLET-LICENCE.md', 'Wallet and SDK licence' if en else 'Licence du portefeuille et du SDK')
    if en:
        sections = {
            'availability': ('What you can use today', f'{words["sov_access"]} The published GENESIS ∞ software includes local wallet signing and independent settlement verification. Its published practice payments used valueless TEST units. {status} · {practice}'),
            'monetary-rules': ('Monetary rules and ownership', 'SOV is the native cryptocurrency of SOVEREIGN Ω. The protocol uses SOV to record balances, transfer value directly and pay native transaction fees. The published founding rules specify 1,000,000,000 SOV at Genesis, nine decimal places and zero issuance after Genesis. The opening supply is a quantity of native units. It carries no market valuation.'),
            'rights': ('What a balance gives you', 'A native balance gives its enrolled owner the ability to authorize transfers under the network’s rules. Holding SOV alone confers no equity, debt claim, dividend, revenue share, interest in an investment vehicle or claim on institutional reserves or assets. SOV carries no guarantee of price, liquidity, return or redemption. A separate contract or service may create its own rights, obligations and risks.'),
            'governance': ('Who can act on the network', f'Enrolled validators certify blocks. Owner credentials authorize spending from personal accounts. Institutional reserve payments operate under distinct custody, governance and Founder controls. Those reserve controls give no authority to spend from independently owned personal accounts. Validator admission and changes to the network are governed. {governance}'),
            'payments': ('Before sending a payment', f'Authenticate the wallet and confirm that the network is open. Independently check the network profile, recipient, amount and fee. The recipient should verify the certificate on the intended chain. A certified transfer cannot be reversed through a wallet chargeback. A recipient can separately authorize a return payment. Delays or outages can affect submission and certification. Loss or compromise of your enrolled keys or recovery materials can prevent recovery or lead to loss. {custody}'),
            'privacy': ('Privacy and support', f'Keep recovery words, passphrases and keys inside your verified local wallet. A public ledger can reveal account identifiers, balances and transaction details. A relay handles signed envelopes and public queries. Its host or hosting provider may process connection data. The documentation site is hosted on GitHub Pages. Never put identity documents, credentials or recovery material in a public issue or transaction. {privacy} · {support} · {security}'),
            'services': ('Services, licences and applicable rights', f'Exchange, bridge and other application experiments have separate scopes. Consult the terms, privacy notice and dispute process of any service you choose to use. Legal treatment depends on the activity and jurisdiction, and mandatory statutory rights apply where provided by law. Software licences cover their stated files and upstream components. {licence}'),
        }
    else:
        sections = {
            'availability': ('Ce que vous pouvez utiliser aujourd’hui', f'{words["sov_access"]} Le logiciel GENESIS ∞ publié permet de signer sur son appareil et de vérifier un règlement de façon indépendante. Les essais publiés ont utilisé des unités TEST sans valeur financière. {status} · {practice}'),
            'monetary-rules': ('Règles monétaires et propriété', 'Le SOV est la cryptomonnaie native de SOVEREIGN Ω. Le protocole utilise le SOV pour inscrire les soldes, transférer de la valeur directement et payer les frais de transaction natifs. Les règles fondatrices publiées fixent l’offre à 1 000 000 000 SOV à la Genèse, avec neuf décimales et aucune émission ultérieure. Cette offre représente une quantité d’unités natives. Elle ne constitue pas une évaluation de marché.'),
            'rights': ('Les droits associés à un solde', 'Un solde natif permet à son titulaire inscrit d’autoriser des transferts selon les règles du réseau. La seule détention de SOV ne confère ni participation au capital, ni créance, ni dividende, ni droit au partage de revenus, ni part dans un véhicule d’investissement, ni droit sur les réserves ou les actifs institutionnels. Le SOV ne comporte aucune garantie de prix, de liquidité, de rendement ou de rachat. Un contrat ou un service distinct peut créer ses propres droits, obligations et risques.'),
            'governance': ('Qui peut agir sur le réseau', f'Les validateurs inscrits certifient les blocs. Les clés des titulaires autorisent les dépenses sur leurs comptes personnels. Les paiements des réserves institutionnelles relèvent de règles distinctes de garde, de gouvernance et d’autorité fondatrice. Ces règles ne donnent aucun pouvoir de dépenser les fonds des comptes personnels détenus de façon indépendante. L’admission des validateurs et les changements au réseau sont soumis à des règles de gouvernance. {governance}'),
            'payments': ('Avant d’envoyer un paiement', f'Authentifiez le portefeuille et vérifiez que le réseau est ouvert. Confirmez par une source indépendante le profil réseau, puis vérifiez le destinataire, le montant et les frais. Le destinataire devrait vérifier le certificat sur la chaîne prévue. Le portefeuille ne peut pas annuler un transfert certifié. Le destinataire peut autoriser un paiement de retour distinct. Les délais et les pannes peuvent nuire à la transmission ou à la certification. La perte ou la compromission des clés inscrites ou des éléments de récupération peut empêcher la récupération ou entraîner une perte. {custody}'),
            'privacy': ('Confidentialité et assistance', f'Conservez vos mots de récupération, phrases secrètes et clés dans votre portefeuille local authentifié. Un registre public peut révéler des identifiants de comptes, des soldes et des détails de transaction. Un relais traite des enveloppes signées et des requêtes publiques. Son exploitant ou son hébergeur peut traiter des données de connexion. Le site de documentation est hébergé sur GitHub Pages. N’inscrivez jamais de pièce d’identité, de clé ou d’élément de récupération dans un signalement public ou une transaction. {privacy} · {support} · {security}'),
            'services': ('Services, licences et droits applicables', f'Les essais liés à l’échange, aux ponts et aux autres applications ont chacun leur propre périmètre. Consultez les conditions, l’avis de confidentialité et la procédure de règlement des différends de tout service que vous choisissez d’utiliser. Le traitement juridique dépend de l’activité et du territoire. Les droits impératifs prévus par la loi s’appliquent. Les licences logicielles visent les fichiers et composants tiers qu’elles précisent. {licence}'),
        }
    return ''.join(f'<section aria-labelledby="{key}"><h2 id="{key}">{title}</h2><p>{body}</p></section>'
                   for key, (title, body) in sections.items())


def render_page(kind, lang, state, body, edition=None):
    words, routes = COPY[lang], ROUTES[lang]
    other = 'fr' if lang == 'en' else 'en'
    is_reader = kind == 'reader'
    page = public_edition.READERS[lang] if is_reader else routes[kind]
    alternate = public_edition.READERS[other] if is_reader else ROUTES[other][kind]
    title = edition['title'][lang] if is_reader else words[kind]
    intro = public_edition.COPY[lang]['intro'] if is_reader else words[kind + '_intro']
    date_label = (f'<time datetime="{edition["edition_date"]}">{public_edition.COPY[lang]["date"]}</time>'
                  if is_reader else f'{words["as_of"]} <time datetime="{state["observed_on"]}">{state["observed_on"]}</time>')
    labels = ({'downloads': 'Downloads', 'status': 'Network', 'atlas': 'Atlas', 'library': 'Library', 'sov_info': 'SOV'} if lang == 'en'
              else {'downloads': 'Logiciel', 'status': 'Réseau', 'atlas': 'Atlas', 'library': 'Livres', 'sov_info': 'SOV'})
    nav = ' '.join(f'<a href="{url}"' + (' aria-current="page"' if key == kind else '')
                   + f' title="{escape(words[key])}">{labels[key]}</a>' for key, url in routes.items())
    observed = f'<p class="gateway-observed">{date_label} · {link("public-state.json", words["data"])}</p>'
    return f'''<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'">
<meta name="description" content="{escape(intro)}"><title>{escape(title)} · SOVEREIGN Ω</title>
<link rel="canonical" href="{SITE}ecosystem/{page}"><link rel="alternate" hreflang="{other}" href="{SITE}ecosystem/{alternate}">
<link rel="stylesheet" href="../style.css"><link rel="stylesheet" href="gateway.css"></head>
<body class="gateway"><a class="skip" href="#main">{words['skip']}</a>
<header><div class="wrap topbar"><a class="wordmark" href="../{words['home']}" aria-label="Ω SOVEREIGN"><span aria-hidden="true">Ω</span> SOVEREIGN</a>
<nav aria-label="{words['nav']}">{nav}</nav><a class="gateway-lang" href="{alternate}" lang="{other}" hreflang="{other}">{words['language']}</a></div></header>
<main id="main" class="wrap"><div class="gateway-intro"><h1>{escape(title)}</h1><p class="lead">{escape(intro)}</p>
{observed if kind != 'downloads' else ''}</div>
{body}{observed if kind == 'downloads' else ''}</main><footer><div class="wrap">{link(REPO, 'Source repository' if lang == 'en' else 'Dépôt du code source')} · {link(REPO + '/releases', words['view_releases'])}</div></footer></body></html>
'''


def publish(state, release, atlas, css, edition, edition_files):
    data = {**state, 'latest_test_release': release, 'routes': ROUTES, **atlas,
            'editorial_edition': {'edition': edition['edition'], 'record': public_edition.REGISTRY,
                                  'reading_routes': public_edition.READERS}}
    files = {**edition_files, 'gateway.css': css,
             'public-state.json': (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode()}
    for lang, routes in ROUTES.items():
        stable = founding_download_section(state, lang)
        successor = successor_preview(state, lang)
        words = COPY[lang]
        edition_link = link(routes['library'] + '#edition', edition['title'][lang])
        bodies = {'downloads': successor + founding_download_section(state, lang, full=True) + f'<p>{edition_link}</p>',
                  'status': render_status(state, release, lang), 'sov_info': successor + render_sov(lang),
                  'atlas': successor + stable + f'<p>{edition_link}</p>' + render_cards(atlas['capabilities'], lang, True),
                  'library': public_edition.catalogue(edition, edition_files, lang, routes, words, link)
                             + stable + render_cards(atlas['library'], lang, False)}
        for kind, name in routes.items():
            files[name] = render_page(kind, lang, state, bodies[kind]).encode()
        reader = public_edition.reader(edition, edition_files, lang, routes, words, link)
        files[public_edition.READERS[lang]] = render_page('reader', lang, state, reader, edition).encode()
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
        stable_tags = [item for item in observed if not item['prerelease'] and not item['draft']
                       and re.fullmatch(r'sovereign-v[0-9]+\.[0-9]+\.[0-9]+', item['tag_name'])]
        require(stable_tags and max(stable_tags, key=lambda item: item['published_at'])['tag_name'] == software['tag'],
                'latest stable publication differs from the public release record')
        stable_target = api_json('/git/ref/tags/' + quote(software['tag']))['object']
        if stable_target['type'] == 'tag':
            stable_target = api_json('/git/tags/' + stable_target['sha'])['object']
        manifest = next((item for item in (published or {}).get('assets', [])
                         if item['name'] == 'repository-software-manifest.json'), None)
        require(published and published['id'] == software['release_id'] and published['immutable']
                and not published['draft'] and not published['prerelease']
                and published['name'] == software['title']
                and published['published_at'] == software['published_at']
                and {item['name']: (item['size'], item['digest']) for item in published['assets']}
                == {item['name']: (item['bytes'], 'sha256:' + item['sha256']) for item in software['assets']}
                and stable_target['type'] == 'commit' and stable_target['sha'] == software['source']
                and api_json('/git/commits/' + software['source'])['tree']['sha'] == software['tree']
                and manifest and manifest['digest'] == 'sha256:' + software['manifest_sha256'],
                'founding publication record differs')
        check_stable_consumers(software)
        jobs = api_json(f'/actions/runs/{software["cross_host_test_run_id"]}/jobs?per_page=100')
        require(jobs['total_count'] == software['cross_host_test_jobs']
                and len(jobs['jobs']) == jobs['total_count']
                and all(job['head_sha'] == software['source'] and job['conclusion'] == 'success'
                        for job in jobs['jobs']), 'founding cross-host TEST results differ')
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
