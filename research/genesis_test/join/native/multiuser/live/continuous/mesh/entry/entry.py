"""Add a Community TESTnet entry to an in-memory Explorer build. No network or publishing."""
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re


ISSUES = 'https://github.com/MontrealAI/CRYPTOGENESIS/issues/'
PAGES = {'index.html': 'en', 'fr.html': 'fr'}
STYLESHEET = 'genesis/home.css'
HERE = Path(__file__).resolve().parent


def unique(pairs):
    if len(pairs) != len(dict(pairs)):
        raise ValueError('Duplicate field')
    return dict(pairs)


def approved(raw, pin, manifest, trust):
    """Bind the handoff to a separately authenticated approval digest. Never self-authorize."""
    if not raw or len(raw) > 4096 or sha256(raw).hexdigest() != pin:
        raise ValueError('Missing or different independent handoff pin')
    record = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(record, dict) or not all(isinstance(x, str) for x in record.values()):
        raise ValueError('Expected a flat string record')
    if (set(record) != {'scope', 'url', 'manifest_sha256', 'decision', 'evidence'} or
            record['scope'] != 'community-test-payments-approved' or
            not re.fullmatch('[a-f0-9]{64}', record['manifest_sha256']) or
            any(not re.fullmatch(re.escape(ISSUES + n + '#issuecomment-') + '[1-9][0-9]*', record[k])
                for k, n in [('decision', '184'), ('evidence', '188')])):
        raise ValueError('Expected approved TEST payments, operating decision and field evidence')
    # The pinned participant client reads the independently supplied trust hash from ?net=.
    label = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
    if not re.fullmatch(rf'https://(?:{label}\.)+[a-z]{{2,63}}/\?net=[0-9a-f]{{64}}', record['url']):
        raise ValueError('Expected one canonical HTTPS viewer URL with its network pin')
    if (not manifest or not trust or sha256(manifest).hexdigest() != record['manifest_sha256'] or
            sha256(trust).hexdigest() != record['url'].split('=')[-1]):
        raise ValueError('Wrong deployment or chain trust')
    return record


def insert(data, marker, extra, after=False):
    if data.count(marker) != 1:
        raise ValueError('Explorer layout changed or entry already present')
    return data.replace(marker, marker + extra if after else extra + marker, 1)


def home(data, lang, record):
    en = lang == 'en'
    if '<html lang="' + lang + '">' not in data or 'id="community-test"' in data:
        raise ValueError('Unexpected homepage')
    title = 'Community TESTnet' if en else 'Réseau TEST communautaire'
    label = 'In your browser' if en else 'Dans votre navigateur'
    closed = 'Public access is closed.' if en else 'L’accès public est fermé.'
    old = 'View the original receipts' if en else 'Voir les reçus d’origine'
    launch = 'Open the TESTnet' if en else 'Ouvrir le réseau TEST'
    heading = 'From your first block to your first receipt' if en else 'Du premier bloc au premier reçu'
    steps = (('Watch certified blocks', 'Join', 'Get TEST', 'Send', 'Verify') if en else
             ('Voir les blocs certifiés', 'Participer', 'Obtenir des TEST', 'Envoyer', 'Vérifier'))
    caution = ('TEST has no monetary value. Never send real funds or enter a recovery phrase.' if en else
               'Les TEST n’ont aucune valeur monétaire. N’envoyez jamais de fonds réels et ne saisissez aucune phrase de récupération.')
    if record:
        target = escape(record['url'], quote=True)
        note = ('Check network status in the viewer. Your wallet verifies each receipt.' if en else
                'Consultez l’état du réseau dans l’explorateur. Votre portefeuille vérifie chaque reçu.')
        link = f'<a class="button primary" href="{target}" rel="noreferrer">{launch} <span aria-hidden="true">→</span></a>'
    else:
        note = closed
        link = f'<a class="button secondary" href="#test-room">{old}</a>'
    path = ''.join(f'<li>{step}</li>' for step in steps)
    panel = f'''<section id="community-test" aria-labelledby="community-title">
<div><p class="eyebrow">{title} · {label}</p><h2 id="community-title">{heading}</h2>
<ol role="list">{path}</ol><p>{caution}</p></div>
<div><p>{note}</p>{link}</div>
</section>'''
    # Keep even the old hero destination and original receipt section intact.
    archive = 'Archive · Original room' if en else 'Archive · Salle d’origine'
    data = insert(data, '<section id="test-room"', panel + f'<p class="eyebrow">{archive}</p>')
    anchor = '<a class="button secondary" href="#test-room">'
    old_action = anchor + title + '</a>'
    if data.count(old_action) != 1:
        raise ValueError('Expected one original TEST room action')
    data = data.replace(old_action, anchor + 'Archive · ' + title + '</a>')
    action = f'<a class="button primary" href="#community-test">{title}</a>'
    start = data.index('<div class="home-reading">')
    end = data.index('<div class="home-support">', start)
    hero = insert(data[start:end], '<div class="actions">', action, after=True)
    return data[:start] + hero + data[end:]


def project(files, handoff=None, pin=None, manifest=None, trust=None):
    """Pure projection for stage_public_explorer.expected(). Originals remain byte-identical."""
    inputs = (handoff, pin, manifest, trust)
    record = None if all(x is None for x in inputs) else approved(*inputs)
    out = dict(files)
    if b'#community-test' in files[STYLESHEET]:
        raise ValueError('Community styles already present')
    for name, lang in PAGES.items():
        out[name] = home(files[name].decode('utf-8'), lang, record).encode('utf-8')
    out[STYLESHEET] += b'\n' + (HERE/'entry.css').read_bytes()
    return out
