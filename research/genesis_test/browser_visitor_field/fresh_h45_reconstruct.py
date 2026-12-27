"""Ubuntu reconstruction from the independently approved pre-renewal page.
No remote scripting, file fetches, custody operations or activation.
"""
from hashlib import sha384
from base64 import b64encode
from fresh_h45_relay import encode,parse
from fresh_h45_link import need,fingerprint


def sri(data):
    return b'sha384-'+b64encode(sha384(data).digest())


def rebuild(original,plan,assets,previous,current):
    need(type(original) is bytes and 0<len(original)<=16384
         and fingerprint(original)==plan['gateway_build'])
    doc=parse(original)
    files=doc['files']
    floor=doc['profile']['walletFloor']
    need(len(files)==22 and set(assets)==set(files)
         and all(type(v) is bytes and 0<len(v)<=(12<<20 if k=="runtime/py/pyodide.asm.wasm" else 4194304) and fingerprint(v)==files[k]
                 for k,v in assets.items())
         and doc['guidedEndsAt']==plan['stop']['at'] and floor['height']==3
         and floor['head']==previous and previous!=current
         and all(len(x)==64 and set(x)<=set('0123456789abcdef') for x in (previous,current)))
    js=assets['verify.js']
    prefix=b'  const PROFILE = '
    lines=[line for line in js.splitlines() if line.startswith(prefix)]
    need(len(lines)==1)
    line=lines[0]
    config=parse(line[len(prefix):])
    need(encode(config['floor'])==encode(floor)
         and config['guidedEndsAt']==doc['guidedEndsAt']
         and config['guidedWallet'] is True and config.get('visitorReturn') is None
         and config['readMode']=='private-single-test')
    config['floor']['head']=floor['head']=current
    revised=js.replace(line,prefix+encode(config),1)
    files['verify.js']=fingerprint(revised)
    for k in ('index.html','fr.html'):
        need(assets[k].count(sri(js))==1)
        files[k]=fingerprint(assets[k].replace(sri(js),sri(revised)))
    return encode(doc)
