"""Three fixed non-signing readbacks interleaved with the existing owner stream.
The attended machine obtains its private entry locally. No URL supplied by a relay.
"""
import secrets,tempfile
from types import SimpleNamespace
from pathlib import Path
from fresh_h45_link import need,fingerprint
from fresh_h45_relay import encode,parse
from fresh_h45_publication import pin,index,read

LIMIT=160000


def check(raw,run,stop,height,build):
    m=parse(raw)
    need(len(raw)<=LIMIT and set(m)=={'run','stop','height','build','nonce','snapshot','manifest','pins'}
         and m['run']==run and m['stop']==stop and m['height']==height and m['build']==build
         and all(pin(m[k]) for k in ('run','build','nonce','snapshot')))
    manifest=m['manifest'].encode('ascii')
    names=index(manifest,m['snapshot'])
    need(names['pins.json']==fingerprint(encode(m['pins'])) and m['pins']['height']==height)
    return m


def relay(control,peer,run,build,height):
    raw=control.read(LIMIT)
    check(raw,run,control.window.stop,height,build)
    peer.write(raw)
    response=peer.read(64)
    need(response==fingerprint(raw).encode())
    control.write(response)


class External:
    def __init__(self,control,run,output,independent):
        self.control,self.run,self.output=control,run,output
        self.independent=independent
        self.height=3

    def __call__(self,build,snapshot,stop):
        h,self.height=self.height,None
        need(h in (3,4,5) and self.control.window.stop==stop)
        proof=self.output/('proof-'+str(h))
        raw=encode(dict(run=self.run,stop=stop,height=h,build=build,nonce=secrets.token_hex(32),
            snapshot=snapshot,manifest=read(proof/'SHA256SUMS',131072).decode('ascii'),
            pins=parse(read(proof/'pins.json',16384))))
        check(raw,self.run,stop,h,build)
        self.control.write(raw)
        expected=fingerprint(raw)
        need(self.control.read(64)==expected.encode())
        # The relay can echo a digest. Require the independent attended observation.
        need(self.independent('https-'+str(h),self.run,stop)==expected)
        self.control.window.left()
        self.height=h+1
        return True


def local(peer,run,actual,height,host,leaf,entry):
    from fresh_h45_https_readback import Readback
    stop=peer.window.stop
    raw=peer.read(LIMIT)
    build=fingerprint(actual)
    m=check(raw,run,stop,height,build)
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp).resolve()
        proof=d/('proof-'+str(height))
        proof.mkdir()
        (proof/'SHA256SUMS').write_bytes(m['manifest'].encode('ascii'))
        (proof/'pins.json').write_bytes(encode(m['pins']))
        (d/'renewed').mkdir()
        (d/'renewed/build.json').write_bytes(actual)
        page=SimpleNamespace(output=d,stop=stop,profile=parse(actual)['profile'])
        verifier=Readback(page,d,peer.window,host,leaf,entry)
        verifier.height=height
        need(verifier(build,m['snapshot'],stop) is True)
    peer.window.left()
    print('HTTPS VERIFIED',height,fingerprint(raw),flush=True)
    peer.write(fingerprint(raw).encode())


def settlement_edge(page,plan,publication,control,output,independent,shutdown):
    from fresh_h45_install_page import controller
    need(control is not publication and control.window.stop==publication.window.stop)
    verify=External(control,plan['run'],output,independent)
    return controller(page,plan,publication,output,verify,shutdown)
