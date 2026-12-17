"""Headless browser check for the local, disabled panel on the Linux CI worker."""
import http.client
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

HERE=Path(__file__).resolve().parent


def wait(check):
    until=monotonic()+15
    while monotonic()<until:
        try:
            if check():
                return
        except (ConnectionError, OSError):
            pass
        sleep(.15)
    raise TimeoutError('Waiting for local dashboard')


def browser(root):
    with socket.socket() as s:
        s.bind(('127.0.0.1',0))
        port=s.getsockname()[1]
    def call(method,path,data=None):
        conn=http.client.HTTPConnection('127.0.0.1',port,timeout=25)
        try:
            conn.request(method,path,None if data is None else json.dumps(data),
                         {'Content-Type':'application/json'})
            r=conn.getresponse()
            body=json.loads(r.read())
            if r.status!=200:
                raise RuntimeError('Local browser error',r.status,body.get('value',{}).get('error'))
            return body['value']
        finally:
            conn.close()

    with subprocess.Popen(['chromedriver','--port='+str(port)],stdout=subprocess.DEVNULL) as driver:
        try:
            wait(lambda:call('GET','/status')['ready'])
            args=['--headless=new','--disable-background-networking','--no-first-run',
                  '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
                  '--user-data-dir='+str(root/'browser')]
            result=call('POST','/session',dict(capabilities=dict(alwaysMatch={
                'browserName':'chrome','goog:chromeOptions':{'args':args}})))
            session='/session/'+result['sessionId']
            def js(code):
                return call('POST',session+'/execute/sync',dict(script=code,args=[]))
            try:
                call('POST',session+'/url',dict(url=(root/'state/dashboard.url').read_text().strip()))
                wait(lambda:js("return ['Off','Désactivé'].includes(document.getElementById('phase').textContent)"))
                assert js("return location.hash==='' && document.getElementById('start').disabled")
                for width,lang,title in [(1280,'en','Help preserve the network'),(375,'fr','Aider à préserver le réseau')]:
                    call('POST',session+'/goog/cdp/execute',dict(cmd='Emulation.setDeviceMetricsOverride',
                         params=dict(width=width,height=960,deviceScaleFactor=1,mobile=False)))
                    if js('return document.documentElement.lang')!=lang:
                        js("document.getElementById('lang').click()")
                    assert js("return document.querySelector('h1').textContent")==title
                    assert js("return document.documentElement.scrollWidth<=innerWidth")
                    assert js("return innerWidth")==width
                js("""const el=id=>document.getElementById(id)
                      el('select').click()
                      el('height').value=7
                      el('disk').value=192
                      el('traffic').value=512
                      el('traffic').dispatchEvent(new Event('input',{bubbles:true}))
                      el('lang').click()
                      el('draft').click()""")
                wait(lambda:js("return document.getElementById('error').textContent==='Saved locally. Sharing stays off.'"))
                assert js("return document.getElementById('start').disabled && document.getElementById('stop').disabled")
                assert json.loads((root/'state/settings.json').read_bytes())==dict(
                    enabled=False,through=7,disk=192*2**20,traffic=512*2**20)
                assert not (root/'state/transport.key').exists()
                assert not list((root/'state/ipfs').iterdir())
                print('Chrome',result['capabilities']['browserVersion'],'EN 1280 FR 375 · saved offline, sharing disabled')
            finally:
                call('DELETE',session)
        finally:
            driver.terminate()


def run():
    assert __debug__ and shutil.which('chromedriver')
    os.umask(0o077)
    with TemporaryDirectory() as folder:
        root=Path(folder)
        with subprocess.Popen([sys.executable,'-I','-B',HERE/'panel.py',root/'state','off'],
                              stdout=subprocess.DEVNULL) as panel:
            try:
                wait(lambda:(root/'state/dashboard.url').exists())
                browser(root)
            finally:
                panel.terminate()
                panel.wait(timeout=10)


if __name__=='__main__':
    run()
