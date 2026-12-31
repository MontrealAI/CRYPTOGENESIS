"""Stage one pinned research edition. No ZIP extraction or execution."""
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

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
STATIC = ('index.html', 'fr.html', BUNDLE, FRAMES, READER, JOINT, LIVING, *NEW,
          'SHA256SUMS.txt', *(p.split('/')[-1] for p in MEMBERS))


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


def publish(root, read_file, files):
    files.update({ROUTE + '/' + k: v for k, v in downloads(root, read_file).items()})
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
        # The separate Century × FAST publication can land on either side of this change.
        paths += [s + '/' + home for s in ('century', 'fast-takeoff', 'tokenogenesis')
                  if s + '/' + home in files]
        for key in paths:
            marker = b'</main>' if b'</main>' in files[key] else b'</body>'
            if marker not in files[key]:
                raise ValueError('Missing research navigation anchor ' + key)
            target = link
            if key.startswith('century/'):
                target = link.replace(route.encode(), (route + '#century').encode(), 1)
            files[key] = files[key].replace(marker, target + marker, 1)
