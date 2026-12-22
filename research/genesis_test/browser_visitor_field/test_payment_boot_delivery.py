"""Disposable fixed-wire test. No network, command execution, or credentials."""
import io
from pathlib import Path
import shlex
import tarfile

import payment_boot_delivery as wire


def run(source_tar, installer, boot_guard):
    data = {}
    with tarfile.open(source_tar, mode='r:gz') as tf:
        for row in tf:
            if row.isfile():
                data['bundle/' + row.name] = tf.extractfile(row).read()
    data['payment_boot_source_stage.py'] = Path(installer).read_bytes()
    data['pending_boot_installer.py'] = Path(boot_guard).read_bytes()
    receipt = b'{"offline_fixture":true}\n'
    data['stop-receipt.json'] = receipt
    case = {'schema':'community-00001-h4-inactive-seat-stage/1',
            'run':'a'*64,'seat':'seat-a','expires':1800000000,'stop_readback':wire.h(receipt)}
    data['seat-case.json'] = wire.json.dumps(case).encode()
    pin = wire.h(data['seat-case.json'])
    raw = wire.make_archive(data,pin,case['run'],case['seat'])
    wire_sha = wire.h(raw)
    out = wire.fixed_remote_command(raw,pin,case['run'],case['seat'],wire_sha)
    parsed = shlex.split(out)
    assert parsed[:7]==['sudo','-n','--','/usr/bin/python3','-ISB','-c',wire.REMOTE]
    assert parsed[7:11]==[wire_sha,pin,case['run'],case['seat']]
    assert '\n' in parsed[6] and wire.make_archive(dict(reversed(list(data.items()))),
                                                  pin,case['run'],case['seat'])==raw
    compile(wire.REMOTE,'<root-inactive-delivery>','exec')

    def refuse(fn):
        try:
            fn()
        except ValueError:
            return
        raise AssertionError('mismatched delivery accepted')

    args=(pin,case['run'],case['seat'],wire_sha)
    refuse(lambda:wire.fixed_remote_command(raw,args[0],args[1],'seat-b',args[3]))
    refuse(lambda:wire.fixed_remote_command(raw,args[0],'b'*64,args[2],args[3]))
    refuse(lambda:wire.fixed_remote_command(raw,'0'*64,*args[1:]))
    refuse(lambda:wire.fixed_remote_command(raw+b'0'*512,*args))
    for changed in (data|{'stop-receipt.json':b'tampered'},
                    data|{'payment_boot_source_stage.py':b'tampered'},
                    data|{'bundle/sources/wal.py':b'tampered'},
                    data|{'unexpected-extra':b'not allowed'}):
        refuse(lambda:wire.make_archive(changed,pin,case['run'],case['seat']))
    # An archive member may never represent a link, even before pin checks.
    out=io.BytesIO()
    with tarfile.open(fileobj=out,mode='w',format=tarfile.USTAR_FORMAT) as tf:
        link=tarfile.TarInfo('seat-case.json')
        link.type=tarfile.SYMTYPE
        link.linkname='bundle/sources/SHA256SUMS'
        tf.addfile(link)
    invalid=out.getvalue()
    refuse(lambda:wire.fixed_remote_command(invalid,*args[:3],wire.h(invalid)))
    print('PASS: fixed H4 source-only wire and nine refusal checks; no SSH invoked')
