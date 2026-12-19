#!/usr/bin/env python3
"""Loopback-only browser test. No private file copied or served by web server."""
import argparse
from hashlib import sha256
import http.server
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2] / 'candidate'
LAUNCHER=(ROOT/'test-receipt/index.html').read_bytes()
SIZE=b'const MAX=14608197;'
PIN=b'699e6854f0995d0e5ebda117ec0aa3f58c8f98e0273cbb4cfbd5e0b04cdc0b4c'
SYNTH=b'''<!doctype html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';script-src 'unsafe-inline' 'unsafe-eval' blob:;worker-src blob:;style-src 'unsafe-inline';connect-src 'none'">
<button id="verify">Verify</button><p id="status"></p>
<script>
document.body.dataset.opener=String(window.opener);
document.getElementById('verify').onclick=()=>{
 const w=new Worker(URL.createObjectURL(new Blob(['postMessage("synthetic worker passed");'],{type:'text/javascript'})));
 w.onmessage=e=>{document.getElementById('status').textContent=e.data;w.terminate();};
};
</script>'''
SYNTH_LAUNCHER=LAUNCHER.replace(SIZE,b'const MAX='+str(len(SYNTH)).encode()+b';').replace(PIN,sha256(SYNTH).hexdigest().encode())

class Handler(http.server.BaseHTTPRequestHandler):
 def log_message(self,*args): pass
 def do_GET(self):
  payload={'/':LAUNCHER,'/synthetic':SYNTH_LAUNCHER}.get(self.path)
  if payload is None:
   self.send_error(404)
   return
  self.send_response(200)
  self.send_header('Content-Type','text/html; charset=utf-8')
  self.send_header('Content-Length',str(len(payload)))
  self.send_header('Cache-Control','no-store')
  self.end_headers()
  self.wfile.write(payload)

def browser_test(url, executable):
 with sync_playwright() as p:
  browser=p.chromium.launch(headless=True,executable_path=executable,args=['--disable-background-networking'])
  context=browser.new_context()
  seen=[]
  def deny_external(route):
   address=route.request.url
   seen.append(address)
   if address.startswith((url+'/', 'blob:', 'data:')):
    route.continue_()
   else:
    route.abort()
  context.route('**/*',deny_external)
  page=context.new_page()
  page.goto(url+'/')
  page.locator('#receipt').set_input_files({'name':'wrong.html','mimeType':'text/html','buffer':b'<script>alert(1)</script>'})
  page.get_by_text('This is not the expected receipt file.',exact=False).wait_for()
  assert page.locator('#open').is_hidden()
  page.goto(url+'/synthetic')
  seen.clear()
  page.locator('#receipt').set_input_files({'name':'fixture.html','mimeType':'text/html','buffer':SYNTH})
  page.locator('#open').wait_for(state='visible')
  with context.expect_page() as new:
   page.locator('#open').click()
  child=new.value
  child.locator('#verify').wait_for()
  assert child.evaluate('window.opener === null')
  child.locator('#verify').click()
  child.get_by_text('synthetic worker passed',exact=True).wait_for()
  assert not [s for s in seen if s.startswith(('https:','http:'))],seen
  child.close()
  print('PASS Chromium normal loopback secure context: wrong file refused; synthetic blob opens without opener; Worker runs; no HTTP requests after selection.')
  browser.close()

p=argparse.ArgumentParser()
p.add_argument('--chromium')
a=p.parse_args()
with http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler) as s:
 t=Thread(target=s.serve_forever,daemon=True)
 t.start()
 try: browser_test('http://127.0.0.1:'+str(s.server_port),a.chromium)
 finally: s.shutdown()
