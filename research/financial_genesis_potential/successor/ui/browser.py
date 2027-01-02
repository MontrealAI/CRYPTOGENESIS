"""Offline TEST document regression using the standard runner's local WebDriver."""
from pathlib import Path
import tempfile,json,subprocess,urllib.request,urllib.error,time,sys,shutil,socket
here=Path(__file__).resolve().parent
assert __debug__
def call(path,body=None,method=None):
 req=urllib.request.Request(url+path,data=json.dumps(body).encode() if body is not None else None,
       headers={'Content-Type':'application/json'},method=method)
 try:
  with urllib.request.urlopen(req,timeout=20) as r:return json.load(r)['value']
 except urllib.error.HTTPError as e:raise RuntimeError(e.read().decode()[:800]) from None
def js(s,*args):return call(sid+'/execute/sync',{'script':s,'args':args})
def key(c):
 call(sid+'/actions',{'actions':[{'type':'key','id':'kbd','actions':[{'type':'keyDown','value':c},{'type':'keyUp','value':c}]}]})
def cdp(cmd,params={}):return call(sid+'/goog/cdp/execute',{'cmd':cmd,'params':params})
def test():
 tot=0
 for w,h in [(320,740),(390,844),(768,1024),(1440,900)]:
  cdp('Emulation.setDeviceMetricsOverride',dict(width=w,height=h,deviceScaleFactor=1,mobile=w<600))
  for fr in (False,True):
   call(sid+'/url',{'url':(here/'Successor-Observatory-EN-FR.html').as_uri()+('#fr' if fr else '#en')})
   call(sid+'/refresh',{})
   assert js('return document.documentElement.lang')==('fr-CA' if fr else 'en')
   assert js('return document.querySelectorAll("nav button").length')==6
   js('document.querySelector("#lang").focus()')
   key('\ue004')
   assert js('return document.activeElement.dataset.tab')=='0'
   for n in range(6):
    if n:key('\ue004')
    assert js('return document.activeElement.dataset.tab')==str(n),(w,fr,n,'tab order')
    key('\ue007')
    assert js('return document.activeElement.getAttribute("aria-pressed")')=='true'
    report=js("""return {width:innerWidth,scroll:document.documentElement.scrollWidth,controls:[...document.querySelectorAll('button,input,select')].filter(x=>x.offsetWidth).map(x=>[x.tagName,x.getBoundingClientRect().height,x.tabIndex]),text:document.querySelector('#out').innerText.length,offsite:performance.getEntriesByType('resource').filter(x=>/^https?:/.test(x.name)).length}""")
    assert report['width']==w and report['scroll']<=w+1 and not report['offsite'] and report['text']>12,(n,w,fr,report)
    assert all(x[1]>=43.9 and x[2]>=0 for x in report['controls']),(n,report)
    ax=cdp('Accessibility.getFullAXTree')['nodes']
    actionable=[a for a in ax if a.get('role',{}).get('value') in ('button','slider','combobox') and not a['ignored']]
    assert len(actionable)>=len(report['controls']) and all(a.get('name',{}).get('value','').strip() for a in actionable),(n,[(a['role']['value'],a.get('name',{}).get('value','')) for a in actionable],report)
    tot+=1
   js("document.querySelector('[data-key=saving]').focus()")
   key('\ue010')
   assert js('return document.querySelector("[data-key=saving]").value')=='100'
   assert js('return document.querySelector("#out").innerText.includes("1 / 9")')
   js("document.querySelector('#lang').click()")
   assert js('return document.documentElement.lang')==('en' if fr else 'fr-CA')
   print('PASS',w,fr,'navigation, accessible names, geometry, end key and language')
 print('PASS',tot,'viewport-language-page checks. One browser engine. No physical device or human screen-reader claim.')
if __name__=='__main__':
 driver=shutil.which('chromedriver')
 if not driver:raise SystemExit('ChromeDriver required for browser qualification. No PASS.')
 with socket.socket() as s:
  s.bind(('127.0.0.1',0));port=s.getsockname()[1]
 url='http://127.0.0.1:'+str(port)
 proc=subprocess.Popen([driver,'--port='+str(port)],stdout=subprocess.DEVNULL)
 sid=None
 try:
  for _ in range(100):
   try:
    if call('/status')['ready']:break
   except OSError:time.sleep(.1)
  setup=call('/session',{'capabilities':{'alwaysMatch':{'browserName':'chrome','goog:chromeOptions':{'args':['--headless=new','--disable-background-networking','--no-first-run','--disable-sync','--disable-extensions','--force-renderer-accessibility','--lang=en-US']}}}})
  sid='/session/'+setup['sessionId'];print('Chrome',setup['capabilities']['browserVersion'],flush=True)
  test()
 finally:
  if sid:call(sid,method='DELETE')
  proc.terminate();proc.wait()
