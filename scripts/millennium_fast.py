"""Stage one pinned research edition. Read pinned ZIP members as data. Never execute the contents."""
from base64 import b64encode
from hashlib import sha256
from io import BytesIO
from zipfile import ZIP_STORED, ZIP_DEFLATED, ZipFile, ZipInfo
import json

SOURCE = 'research/millennium_fast/v1/'
ROUTE = 'millennium-v1'
BUNDLE = 'Millennium-v1.zip'
PIN = '64fa4e0de13d00d4b95735d1fb6a84163265b6a6b2af8132842ffba0c3a4e421'
FRAMES = 'Millennium-Frames.zip'
FRAMES_PIN = '5d3515faa910c99842f2fec7675d2283d4819ab909509ce35162a145cf869315'
READER = 'Millennium-12.html'
JOINT = 'Living-Frontier-v1.zip'
JOINT_PIN = '76507bd2a6eb9644f2256d5fd03cb26381375979a8262878fdf51fe834bbc5b7'
LIVING = 'Millennium-Frontier.zip'
LIVING_PIN = '41966f7971070928b9d6f12a410f7f478f9a6b4eaddcb09c053e52a28d50da6a'
NEW = ('Millennium-Live.html', 'Millennium-Live-EN.pdf', 'Millennium-Live-FR.pdf',
       'Frontier-EN.pdf', 'Frontier-FR.pdf')
MEMBERS = ('Millennium-EN.pdf', 'Millennium-FR.pdf', 'Millennium-Omega.html',
           'Audit-EN-FR.md', 'native/proof.zip', 'research/data/summary.csv')


def downloads(root, read_file):
    raw = b''.join(read_file(root, SOURCE + f'download/{BUNDLE}.{i:02d}') for i in range(1, 17))
    if sha256(raw).hexdigest() != PIN:
        raise ValueError('MILLENNIUM archive mismatch')
    with ZipFile(BytesIO(raw)) as z:
        data = {p.split('/')[-1]: z.read(p) for p in MEMBERS}
        if z.read('SHA256SUMS.txt') != read_file(root, SOURCE + 'inventory.sha256'):
            raise ValueError('MILLENNIUM inventory mismatch')
    data[BUNDLE] = raw
    addon = b''.join(read_file(root, SOURCE + f'download/{FRAMES}.{i:02d}') for i in range(1, 8))
    if sha256(addon).hexdigest() != FRAMES_PIN:
        raise ValueError('MILLENNIUM framing supplement mismatch')
    data[FRAMES] = addon
    with ZipFile(BytesIO(addon)) as z:
        data[READER] = z.read(READER)
        if z.read('SHA256SUMS.txt') != read_file(root, SOURCE + 'frames/inventory.sha256'):
            raise ValueError('MILLENNIUM supplement inventory mismatch')
    for name, count, pin in ((JOINT, 5, JOINT_PIN), (LIVING, 13, LIVING_PIN)):
        package = b''.join(read_file(root, SOURCE + f'download/{name}.{i:02d}') for i in range(1, count + 1))
        if sha256(package).hexdigest() != pin:
            raise ValueError('MILLENNIUM source mismatch ' + name)
        data[name] = package
    with ZipFile(BytesIO(data[LIVING])) as z:
        if z.read('SHA256SUMS.txt') != read_file(root, SOURCE + 'frontier/inventory.sha256'):
            raise ValueError('MILLENNIUM Observatory inventory mismatch')
        data.update({k: z.read(k) for k in NEW})
    reader = data[NEW[0]]
    if reader.count(b'<html lang="en">') != 1:
        raise ValueError('Missing MILLENNIUM language marker')
    data['index.html'] = reader
    data['fr.html'] = reader.replace(b'<html lang="en">', b'<html lang="fr-CA">', 1)
    hashes = ''.join(f'{sha256(data[k]).hexdigest()}  {k}\n' for k in sorted(data)).encode()
    if hashes != read_file(root, SOURCE + 'SHA256SUMS.txt'):
        raise ValueError('MILLENNIUM download mismatch')
    data['SHA256SUMS.txt'] = hashes
    return data


# Edition 1.3. Keep downloads() as the exact 1.2 reconstruction.

VOLUMES = {BUNDLE: 16, FRAMES: 7, JOINT: 5, LIVING: 13}
ARCHIVE = 'Millennium-Collection.zip'
DETACHED = 'Collection-SHA256.txt'
ALIAS = 'Frontier-SHA256.txt'
SUMS = 'SHA256SUMS.txt'
INTERNAL = 'Collection-files.sha256'
V5 = 'Millennium-V5-Native-Supplement.json'
OLDER = {'Millennium-Omega.html': BUNDLE, READER: FRAMES}
EDITION_INPUTS = ('entry.html', 'gallery.html', 'brief.html', 'arrival.html', 'arrival.css', 'arrival.js',
                  'collection.html', 'download.js', 'Guide.md', 'Acceptance.md', 'Posts.md', 'Verify.py')
STATIC = ('index.html', 'fr.html', *NEW, 'Millennium-EN.pdf', 'Millennium-FR.pdf',
          'Audit-EN-FR.md', 'proof.zip', 'summary.csv', V5, 'Keepsake.png', 'Briefing.html',
          'Millennium-Gallery.html', 'Acceptance.md', 'Posts.md', 'Verify.py', 'Edition-source.zip',
          INTERNAL, ALIAS, SUMS, DETACHED, 'Collection.json')


def b64(raw):
    return b64encode(raw).decode('ascii')


def manifest(files):
    return ''.join(f'{sha256(files[k]).hexdigest()}  {k}\n' for k in sorted(files)).encode()


def archive_bytes(files):
    """Flat ZIP32, fixed headers, no host compression library dependency."""
    out = BytesIO()
    with ZipFile(out, 'w', compression=ZIP_STORED, allowZip64=False) as z:
        for name in sorted(files):
            info = ZipInfo(name, (2026, 12, 31, 23, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, files[name])
    return out.getvalue()


def present(raw, source):
    def part(name):
        return source[SOURCE + 'edition/' + name].decode('utf-8')

    with ZipFile(BytesIO(raw[LIVING])) as live, ZipFile(BytesIO(raw[BUNDLE])) as old:
        plates = []
        for name in ('keepsake', 'evidence', 'leaf', 'eclipse', 'transit', 'tide', 'harvest', 'orreries'):
            kit = old if name in ('leaf', 'eclipse', 'tide', 'harvest') else live
            png = kit.read('art/' + name + '.png')
            if name == 'keepsake':
                raw['Keepsake.png'] = png
            plates.append([name + '.png', 'data:image/png;base64,' + b64(png)])
        art = 'data:image/webp;base64,' + b64(live.read('art/keepsake.webp'))
        results = json.loads(live.read('framing/five.json'))['results']
    rows = []
    for name in ('F0', 'F2', 'H5', 'H6'):
        s = results[name]['millennium']
        values = [s['verified'], s['securityUSD']/10**9, s['net']/10**9]
        rows.append('<tr><th scope="row">' + name + '</th>' +
                    ''.join(f'<td data-n="{v}">{v:,.3f}</td>' for v in values) + '</tr>')
    raw['Briefing.html'] = part('brief.html').replace('@keepsake@', art).replace('@rows@', ''.join(rows)).encode()
    raw['Millennium-Gallery.html'] = part('gallery.html').replace('@plates@', json.dumps(plates)).encode()
    site = 'https://montrealai.github.io/CRYPTOGENESIS/millennium-v1/'
    for name in ('Acceptance.md', 'Posts.md', 'Verify.py'):
        raw[name] = part(name).replace('](' + site, '](').encode()
    raw['README.md'] = part('Guide.md').replace('](' + site, '](').encode()

    page = raw[NEW[0]].decode()
    i = page.index('<div class="wrap opening">')
    j = page.index('<main>', i) + len('<main>')
    page = page[:i] + part('arrival.html') + page[j:]
    page = page.replace('</style>', part('arrival.css') + '</style>', 1)
    page = page.replace('</main>', part('collection.html') + '</main>', 1)
    page = page.replace('</body>', '<script>' + part('arrival.js') + '\n' + part('download.js') + '</script></body>', 1)
    page = page.replace('tree/research/millennium-fast-v1/research/', 'tree/main/research/')
    page = page.replace('All files, data and replay kit', 'Original ten-path kit').replace(
        'Dossier complet, données et outils de rejeu', 'Étude initiale à dix trajectoires')
    for name in VOLUMES:
        before = f'href="{name}"'
        if before not in page:
            raise ValueError('Missing volume link ' + name)
        page = page.replace(before, f'href="#collection" data-volume="{name}"')
    if page.count('id="voyage"') != 1 or page.count('id="save-book"') != 1:
        raise ValueError('Incomplete observatory')
    # Keep exactly one full reader in both destinations. The portable entry pages
    # preserve deep links, work under file: and bind the same standalone digest.
    language = """<script>if(new URLSearchParams(location.search).get('lang')==='fr-CA'){
document.documentElement.lang='fr-CA'}</script>"""
    raw[NEW[0]] = page.replace('</head>', language + '</head>', 1).encode()
    entry = part('entry.html').replace('@digest@', sha256(raw[NEW[0]]).hexdigest())
    raw['index.html'] = entry.encode()
    raw['fr.html'] = entry.replace('<html lang="en">', '<html lang="fr-CA">', 1).encode()


def recipe(archive, raw):
    """Serve the canonical ZIP as headers and exact pinned content, without a second bulk copy."""
    with ZipFile(BytesIO(archive)) as z:
        table = {}
        pos = 0
        for info in z.infolist():
            k = info.filename
            end = info.header_offset + 30 + len(k.encode('ascii'))
            if info.header_offset != pos or info.extra or info.compress_type != ZIP_STORED:
                raise ValueError('Noncanonical header ' + k)
            entry = {'header': b64(archive[pos:end])}
            if k in VOLUMES:
                entry['parts'] = VOLUMES[k]
            elif k in OLDER:
                with ZipFile(BytesIO(raw[OLDER[k]])) as vol:
                    item = vol.getinfo(k)
                    if item.compress_type not in (ZIP_DEFLATED, ZIP_STORED):
                        raise ValueError('Unknown volume encoding')
                    start = item.header_offset
                    buf = raw[OLDER[k]]
                    data = start + 30 + sum(int.from_bytes(buf[start+i:start+i+2], 'little') for i in (26, 28))
                    entry.update(inside=OLDER[k], start=data, length=item.compress_size,
                                 compressed=item.compress_type == ZIP_DEFLATED)
            elif '/' in k:
                entry['copy'] = k.split('/')[-1]
            elif k == 'README.md':
                entry['inline'] = b64(raw[k])
            elif k not in STATIC:
                raise ValueError('Missing hosted input ' + k)
            table[k] = entry
            pos = end + info.file_size
        return json.dumps(dict(order=list(table), entries=table, end=b64(archive[pos:])),
                          separators=(',', ':')).encode()


def collection(root, read_file):
    raw = downloads(root, read_file)
    source = {path: read_file(root, path) for path in (
        'scripts/millennium_fast.py', SOURCE + 'assemble.py', SOURCE + 'assemble_1_2.py',
        SOURCE + SUMS, SOURCE + 'inventory.sha256', SOURCE + 'frames/inventory.sha256',
        SOURCE + 'frontier/inventory.sha256', SOURCE + V5,
        *(SOURCE + 'edition/' + k for k in EDITION_INPUTS))}
    # The 1.2 checksum table describes the unmodified readers. Keep that table
    # in Edition-source.zip, never as a self-reference in the new manifest.
    if raw.pop(SUMS) != source[SOURCE + SUMS]:
        raise ValueError('Frozen download table mismatch')
    raw[V5] = source[SOURCE + V5]
    if sha256(raw[V5]).hexdigest() != '37748dd3aee9ca98bca167e408d265031149063669dff22d7f2c19c3da701046':
        raise ValueError('V5 replay record mismatch')
    present(raw, source)
    source[SUMS] = manifest(source)
    raw['Edition-source.zip'] = archive_bytes(source)
    raw['native/proof.zip'] = raw['proof.zip']
    raw['research/data/summary.csv'] = raw['summary.csv']
    raw[ALIAS] = raw[SUMS] = manifest(raw)
    raw[INTERNAL] = manifest(raw)
    archive = archive_bytes(raw)
    detached = manifest(dict(raw, **{ARCHIVE: archive}))
    return raw, archive, detached


def staged(root, read_file):
    raw, archive, detached = collection(root, read_file)
    data = {k: raw[k] for k in STATIC if k in raw}
    data[DETACHED] = detached
    data['Collection.json'] = recipe(archive, raw)
    if set(data) != set(STATIC):
        raise ValueError('Incomplete MILLENNIUM staging')
    return data


def publish(root, read_file, files):
    files.update({ROUTE + '/' + k: v for k, v in staged(root, read_file).items()})
    print('Explorer bytes with MILLENNIUM:', sum(map(len, files.values())), flush=True)
    for home, suffix, label in (('index.html', '', 'Living Frontier Observatory'),
                                ('fr.html', '-fr', 'Observatoire vivant des avancées')):
        title = 'MILLENNIUM Ω × FAST TAKEOFF Ω'
        route = f'{ROUTE}/{home}'
        marker = f'<a class="button secondary" href="governance/millennium{suffix}.html">'.encode()
        if marker not in files[home]:
            raise ValueError('Missing historical home link ' + home)
        button = f'<a class="button secondary" href="{route}">{title}</a>'.encode()
        files[home] = files[home].replace(marker, button + marker, 1)
        link = (f'<div class="actions"><a class="button secondary" href="../{route}">'
                f'{title} · {label}</a></div>').encode()
        paths = ['governance/' + home, f'governance/millennium{suffix}.html',
                 f'governance/committee{suffix}.html']
        # Preserve the exact CENTURY home pages and their existing checksums.
        paths += [s + '/' + home for s in ('fast-takeoff', 'tokenogenesis')
                  if s + '/' + home in files]
        for key in paths:
            marker = b'</main>' if b'</main>' in files[key] else b'</body>'
            if marker not in files[key]:
                raise ValueError('Missing research navigation anchor ' + key)
            files[key] = files[key].replace(marker, link + marker, 1)
