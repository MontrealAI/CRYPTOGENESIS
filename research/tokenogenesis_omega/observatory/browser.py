"""Check TOKENOGENESIS in a staged tree or by anonymous HTTPS, in fresh Chrome profiles."""
import argparse
import hashlib
import io
import json
import sys
import threading
import zipfile
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'tests'))
from check_test_y_browser import chrome
SRC = ROOT/'docs/evidence/tokenogenesis/mechanisms'

def run(base):
    for manifest in ('continuity.sha256','mechanisms.sha256','observatory.sha256'):
        raw = urlopen(base+manifest, timeout=60).read()
        assert raw == (SRC/manifest).read_bytes(), manifest
        for entry in raw.decode().splitlines():
            pin, name = entry.split('  ',1)
            assert Path(name).name == name
            blob = urlopen(base+name, timeout=75).read()
            assert blob == (SRC/name).read_bytes(), name
            assert hashlib.sha256(blob).hexdigest() == pin, name
            if name.endswith('.zip'):
                with zipfile.ZipFile(io.BytesIO(blob)) as z:
                    assert z.testzip() is None
                    for line in z.read('SHA256SUMS').decode().splitlines():
                        h, f = line.split('  ',1)
                        assert hashlib.sha256(z.read(f)).hexdigest() == h
                        if f.startswith('research/'):
                            assert (ROOT/f).read_bytes() == z.read(f), f
                    assert len(z.namelist()) == 188
            print('Verified', name, pin, flush=True)
    for lang, home in (('en','index.html'), ('fr','fr.html')):
        landing = urlopen(base+home, timeout=60).read().decode()
        assert 'observatory-'+lang+'.html' in landing
        for width in (390,1320):
            with chrome(width) as call:
                def visit(name):
                    call('POST','/url',{'url':base+name})
                def js(expr):
                    return call('POST','/execute/sync',{'script':'return '+expr,'args':[]})
                def click(css):
                    found = call('POST','/element',{'using':'css selector','value':css})
                    call('POST','/element/'+found['element-6066-11e4-a52e-4f735466cecf']+'/click',{})
                def n(id):
                    return int(''.join(x for x in js('document.getElementById("'+id+'").innerText') if x.isdigit()))
                def layout():
                    assert js('document.documentElement.lang') == lang+'-CA'
                    assert js('document.documentElement.scrollWidth <= window.innerWidth + 1')
                visit('observatory-'+lang+'.html')
                layout()
                assert js('document.querySelector(".hero img").naturalWidth') > 1500
                assert js('document.querySelectorAll("#rows tr").length') == 11
                assert js('Array.from(document.querySelectorAll("select")).every(s=>s.labels.length>0)')
                assert n('paid') == 1750 and n('principal') == 0
                call('POST','/actions',{'actions':[{'type':'key','id':'keyboard','actions':[
                  {'type':'keyDown','value':'\ue004'},{'type':'keyUp','value':'\ue004'}]}]})
                assert js('document.activeElement.getAttribute("href")') == '#compare'
                click('#rule option[value="flat"]')
                assert n('paid') == 2024 and n('principal') == 117709
                click('#weather option[value="0"]')
                assert n('net') == 45550
                click('#fee option:last-child')
                assert n('net') == 39614
                click('#cohort option[value="both"]')
                assert n('paid') == 7843
                click('#reset')
                assert n('paid') == 1750 and n('net') == 0
                for mode, count in [('FAIL',7),('pending',10),('all',32)]:
                    click('#filter option[value="'+mode+'"]')
                    assert js('document.querySelectorAll("#findings details:not([hidden])").length') == count
                click('#findings details:first-of-type summary')
                assert js('document.querySelector("#findings details").open')
                layout()
                visit('continuity-'+lang+'.html')
                layout()
                assert js('document.querySelectorAll("nav button").length') == 6
                for i in range(1,7):
                    click('nav button:nth-of-type('+str(i)+')')
                    assert js('document.querySelector("nav button:nth-of-type('+str(i)+')").getAttribute("aria-pressed")') == 'true'
                assert js('!!document.querySelector("#save") && !!document.querySelector("#json")')
                print('Chrome controls and navigation OK', lang, width, flush=True)

if __name__ == '__main__':
    assert __debug__
    args = argparse.ArgumentParser()
    args.add_argument('target', help='staged site directory, or published')
    target = args.parse_args().target
    if target == 'published':
        run('https://montrealai.github.io/CRYPTOGENESIS/tokenogenesis/')
    else:
        server = ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=target))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            run('http://127.0.0.1:'+str(server.server_port)+'/tokenogenesis/')
        finally:
            server.shutdown()
            server.server_close()
