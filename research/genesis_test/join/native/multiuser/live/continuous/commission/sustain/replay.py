"""Replay the exact archived public TEST inputs against the pinned Debian kit."""
import base64
from hashlib import sha256
import json
import lzma
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
CASES = {
    'timeout11': ('48459ec5e0137c6b876f4a10c47f4fe73338c8ac9d5ccbb439238f03a56864c0',
        'bafkreiasm5vjudpislz5ixmsdiaeyh3t45g4z24ii7bcggacyc5usolcjq',
        'bafkreida5js2oggkc4awzzoibmyt5pteo7yzghhtv75jujlmrvzqq2wmsi', [50,84,86], 45),
    'height13': ('af22dbbeb7f5eb6313809d8054d4ae56aa14f5a68b898c8b4b52eb2f50673af7',
        'bafkreifozxybfeb4pa7akriuzl54rtc5uhjs46tn6l3cpawrcxvd2yjreq',
        'bafkreidogxtas2t43hziy2nxejcohs6xhqvrpyaas4s6gvu4guhgqk63ka', [40,70,86], 53),
    'journey': ('3051d38ea8421c41546d208a8984952d57f2e06a82a5e51a9c2f91a210c3ffcc',
        'bafkreidsuh7yacjcyof7msu2gyy67icjbonvrezzptfsfbj56a7ekcurpm',
        'bafkreictkrbm7fh3cbuobqxwqqhpxvkdxlrl5axm5olj4frke5higlkeza', [84], 13)
}

def require(value):
    if not value:
        raise ValueError('TEST proof check failed')

def verify(kit, work):
    work.mkdir(mode=0o700)
    for run,(expected,first,last,balances,n) in CASES.items():
        path=HERE/'evidence'/(run+'.json.xz')
        data=path.read_bytes()
        require(sha256(data).hexdigest()==expected)
        decoder=lzma.LZMADecompressor(memlimit=64<<20)
        records=json.loads(decoder.decompress(data,max_length=16<<20))
        require(decoder.eof and len(records)==n)
        out=work/run
        out.mkdir(mode=0o700)
        for key,raw in records.items():
            b=raw.encode()
            require(len(b)<=1048576 and key=='b'+base64.b32encode(bytes([1,85,18,32])+sha256(b).digest()).decode().lower().rstrip('='))
            (out/key).write_bytes(b)
        report=subprocess.check_output(['bash',HERE/'../../overlap/audit.sh',kit,out,first,last])
        details=json.loads(report)
        require(details['balances']==balances and details['objects']==n and
                details['blocks'][-1]['root']==last and details['blocks'][0]['root']==first)
        (work/(run+'.json')).write_bytes(report)
        print(run, len(details['blocks']), 'blocks', n, 'objects', sum(len(v.encode()) for v in records.values()),'bytes',balances)

if __name__=='__main__':
    verify(*(Path(x).resolve() for x in sys.argv[1:]))
