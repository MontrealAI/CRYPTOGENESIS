"""Opt-in TEST payment links. Produce a new site from an exact unmodified static input."""
from hashlib import sha256
from pathlib import Path
import json
import runpy
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[8]
STATIC = 'f2ca287c6a5ba40dd9d0b8a4bf71044d10c0341b3af9068443fe15b123676470'
ENCODER = ROOT/'cryptogenesis/_wallet_qrcode.py'


def qr_profile():
    """Compile one fixed QR layout. No wallet worker and no runtime downloads."""
    if sha256(ENCODER.read_bytes()).hexdigest() != 'b089855caf16185c61421ea4927c1b213cf9468940d71fa8ab11ef83662dcc84':
        raise ValueError('Unexpected QR generator')
    QrCode = runpy.run_path(str(ENCODER))['QrCode']
    slots = []

    class Trace(list):
        def __setitem__(self, column, value):
            slots.append(self.offset + column)
            super().__setitem__(column, value)

    class Layout(QrCode):
        def _draw_codewords(self, data):
            for i, row in enumerate(self._modules):
                self._modules[i] = tracer = Trace(row)
                tracer.offset = i * self._size
            super()._draw_codewords(data)
            self._modules = [list(row) for row in self._modules]

    version, correction = 13, QrCode.Ecc.MEDIUM
    count = QrCode._get_num_data_codewords(version, correction)
    groups = QrCode._NUM_ERROR_CORRECTION_BLOCKS[correction.ordinal][version]
    parity = QrCode._ECC_CODEWORDS_PER_BLOCK[correction.ordinal][version]
    # All-zero codewords give the function modules plus mask 0.
    grid = Layout(version, correction, bytes(count), 0)
    if len(set(slots)) != len(slots) or len(slots) != (count + groups * parity) * 8:
        raise ValueError('Unexpected QR layout')
    return dict(count=count, groups=groups, side=grid.get_size(), slots=slots,
                divisor=list(QrCode._reed_solomon_compute_divisor(parity)),
                pattern=[int(b) for row in grid._modules for b in row])


def build(source, dest):
    raw = (source/'STATIC.json').read_bytes()
    if sha256(raw).hexdigest() != STATIC:
        raise ValueError('Expected the reviewed NODE static web build')
    files = json.loads(raw)['files']
    if source.resolve() in dest.resolve().parents:
        raise ValueError('Separate destination required')
    dest.mkdir(mode=0o700)
    site = dest/'site'
    # Copy only the pinned application. Never copy trust, runtime or user data.
    for name, pin in files.items():
        path = source/'site'/name
        data = path.read_bytes()
        if path.resolve() != path.absolute() or sha256(data).hexdigest() != pin:
            raise ValueError('Changed static input ' + name)
        out = site/name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)

    def patch(file, old, new):
        path = site/file
        content = path.read_text()
        if content.count(old) != 1:
            raise ValueError('Unexpected wallet source')
        path.write_text(content.replace(old, new))

    receive, review = (HERE/'panels.html').read_text().split('<!-- review -->')
    patch('wallet.html', '</button></section>\n<section id="proof"',
          '</button>' + receive + '</section>\n<section id="proof"')
    patch('wallet.html', '<section id="form"', review + '<section id="form"')
    patch('wallet.html', '<script src="phone.js">', '<script src="requests.js"></script><script src="phone.js">')
    patch('wallet.html', '</header>', '</header><p id="networkState" role="status" '
          'style="font-weight:650;overflow-wrap:anywhere"></p>')
    patch('phone.js', 'function draw(){', 'function draw(){\n paymentRequests.draw()')
    patch('phone.js', "function writable(){return !!view", "function writable(){return "
          "globalThis.navigator?.onLine!==false&&!!view")
    patch('phone.js', "syncPhase={h,n,phase}", "syncPhase={h,n,phase};paymentRequests.state()")
    patch('phone.js', "formForJob()\nboot().catch",
          "globalThis.addEventListener?.('offline',()=>{pause();draw()})\n"
          "globalThis.addEventListener?.('online',()=>draw())\nformForJob()\nboot().catch")
    patch('phone.js', 'formForJob()\nboot().catch', 'formForJob()\npaymentRequests.install()\nboot().catch')
    profile = json.dumps(qr_profile(), separators=(',', ':'))
    (site/'requests.js').write_text((HERE/'requests.js').read_text().replace('/* QR_PROFILE */null', profile))
    inventory = {str(p.relative_to(site)): sha256(p.read_bytes()).hexdigest()
                 for p in site.rglob('*') if p.is_file()}
    result = json.dumps(dict(schema='private-test-payment-links-1', parent=STATIC, files=inventory),
                        sort_keys=True, separators=(',', ':')).encode()
    (dest/'PAYMENTS.json').write_bytes(result)
    return sha256(result).hexdigest()


if __name__ == '__main__':
    print(build(*map(Path, sys.argv[1:])))
