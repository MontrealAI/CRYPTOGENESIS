"""Build from authenticated original browser inputs, preserving the certified floor.
No network, key access or wallet enrollment. The controller supplies route and room.
"""
from pathlib import Path
from fresh_h45_link import need,fingerprint
from fresh_h45_relay import encode,parse
from fresh_h45_edge import render
from fresh_h45_reconstruct import rebuild


def unpack(z,inventory_pin,out):
    inventory=z.read('OUTER-CHECKSUMS')
    need(fingerprint(inventory)==inventory_pin and len(set(z.namelist()))==len(z.namelist()))
    hashes={}
    for row in inventory.decode('ascii').splitlines():
        pin,name=row.split(maxsplit=1)
        need(name not in hashes and not Path(name).is_absolute() and
             '..' not in Path(name).parts and str(Path(name))==name)
        hashes[name]=pin
    out.mkdir(mode=0o700)
    for name in z.namelist():
        if name.startswith(('closed/','modules/')) and not name.endswith('/'):
            need(name in hashes and 0<z.getinfo(name).file_size<=12<<20)
            raw=z.read(name)
            need(fingerprint(raw)==hashes[name])
            target=out/name
            target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            with target.open('xb') as f:f.write(raw)
    return out


def assets(folder,raw):
    need(folder.resolve(strict=True)==folder and 0<len(raw)<=16384)
    files=parse(raw)['files']
    need(len(files)==22)
    result={}
    for name,pin in files.items():
        p=folder/name
        need(p.is_relative_to(folder) and '..' not in p.parts and p.resolve(strict=True)==p
             and p.is_file() and p.stat().st_nlink==1 and 0<p.stat().st_size<=12<<20)
        data=p.read_bytes()
        need(fingerprint(data)==pin)
        result[name]=data
    return result


class Page:
    def __init__(self,source,inputs,output,profile,original,stop):
        self.source,self.inputs,self.output=source,inputs,output
        self.profile=parse(encode(profile))
        self.original,self.stop=original,stop
        self.raw=self.make(self.profile,'initial')
        self.read=False
        self.done=False

    def make(self,profile,label):
        src=self.source
        target=self.output/label
        render(src/'gateway.py',src/'guided_render.py',self.inputs/'closed',
               self.inputs/'modules',src/'entrance.mjs',profile,target,self.stop,self.original)
        raw=(target/'build.json').read_bytes()
        m=parse(raw)
        need(m['profile']==profile and m['guidedEndsAt']==self.stop)
        assets(target,raw)
        return raw

    def initial_assets(self):
        need(not self.read)
        self.read=True
        return assets(self.output/'initial',self.raw)

    def renewed(self,info,plan):
        need(self.read and not self.done and info['height']==3 and
             self.stop==plan['stop']['at'] and info['readerPins']==self.profile['readerPins'])
        self.done=True
        old=self.profile['walletFloor']
        current=info['walletFloor']['head']
        need(info['walletFloor']==dict(old,head=current))
        expected=rebuild(self.raw,plan,assets(self.output/'initial',self.raw),old['head'],current)
        actual=self.make(dict(self.profile,walletFloor=info['walletFloor']),'renewed')
        need(actual==expected)
        return actual,expected
