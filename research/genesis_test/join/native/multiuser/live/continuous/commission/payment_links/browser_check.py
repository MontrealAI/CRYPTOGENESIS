"""Offline Chromium view test only. No service, actual wallet, signer or delivery."""
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build import build, ROOT


def exercise(browser, path, lang, width):
    origin = 'https://example.invalid/CRYPTOGENESIS/'
    room, pin = '1'*64, '2'*64
    recipient = 'guest-'+'a'*20
    url = origin+'wallet.html?'+lang+'&net='+pin+'#'+room+'/pay1/'+recipient+'/7'
    page = browser.new_page(viewport=dict(width=width,height=850),service_workers='block')
    page.set_default_timeout(5000)
    errors, posts = [], []
    page.on('pageerror', lambda e: errors.append(str(e)))

    def local(route):
        request = route.request
        if request.method != 'GET':
            posts.append(request.method)
        name = urlsplit(request.url).path.split('/')[-1]
        if (request.method=='GET' and request.url.startswith(origin) and
                (name in ('wallet.html','phone.css') or name.endswith('.js')) and
                (path/name).is_file()):
            return route.fulfill(path=path/name)
        route.abort()

    page.route('**/*',local)
    # Use an explicit browser signal in this intercepted, synthetic view.
    # A loopback-only host can correctly start out offline.
    page.context.set_offline(True)
    page.goto(url)

    def reconnect():
        page.context.set_offline(False)
        if not page.evaluate("navigator.onLine"):
            # Removing offline emulation restores the OS signal. When the
            # machine has only loopback, model the online event explicitly
            # in this intercepted page only. No route or wallet is enabled.
            print('Synthetic connectivity event on loopback-only browser')
            page.evaluate("""()=>{
                Object.defineProperty(navigator,'onLine',{configurable:true,value:true})
                window.dispatchEvent(new Event('online'))
            }""")
        page.wait_for_function("()=>navigator.onLine")

    page.wait_for_function("()=>document.getElementById('requestURL').value.length>0")
    assert page.url == url.split('/pay1/')[0]
    # Let the failed bootstrap finish before checking Paused or changing the view.
    page.wait_for_function("()=>msg==='fail'||msg==='closed'")
    page.wait_for_function("()=>document.getElementById('networkState').textContent===('"+('Offline' if lang=='en' else 'Hors ligne')+"')")
    assert page.is_disabled('#reviewRequest') and page.is_disabled('#send')
    reconnect()
    page.wait_for_function("label=>document.getElementById('networkState').textContent.startsWith(label)",
                           arg='Paused' if lang=='en' else 'En pause')
    assert page.text_content('#networkState').startswith('Paused' if lang=='en' else 'En pause')
    page.evaluate("syncPhase={};paymentRequests.state()")
    assert page.text_content('#networkState') == ('Synchronizing' if lang=='en' else 'Synchronisation')
    page.evaluate("syncPhase=null")
    # The trust fetch failed intentionally. Never replace the application's verification path.
    page.wait_for_function("()=>msg==='fail'||msg==='closed'")
    assert page.is_disabled('#reviewRequest') and page.is_disabled('#send')
    page.evaluate("""recipient=>{
        const sender='guest-'+'b'.repeat(20)
        routes.status=()=>({room:scope})
        view={known:true, address:sender, accounts:[recipient,sender], fee:9, balance:100,
              jobs:{},activity:[],height:7,nonce:1}
        db={}; channel={rx:0,tx:0}; cfg={expiry:Date.now()+60000,pins:{chain:'fixture'}}
        leaseUntil=cfg.expiry; busy=false; msg='ready'; draw()
    }""",recipient)
    assert page.text_content('#networkState') == ('Live' if lang=='en' else 'En direct')+' · #7'
    page.evaluate('pending={};draw()')
    assert page.is_disabled('#reviewRequest') and page.is_disabled('#pay')
    assert ('Pending' if lang=='en' else 'En attente') in page.text_content('#networkState')
    page.evaluate('pending=null;draw()')
    assert page.is_visible('#reviewRequest') and page.input_value('#amount')==''
    page.click('#reviewRequest')
    assert page.input_value('#amount')=='7' and page.input_value('#to')==recipient
    assert 'Total 16 TEST' in page.text_content('#cost') and page.is_enabled('#send')
    page.click('#receive')
    page.fill('#ask','12')
    assert page.is_visible('#payQR')
    decoder = ROOT/'cryptogenesis/wallet_web/scan-qr.js'
    assert sha256(decoder.read_bytes()).hexdigest()=='bc40c8a15196236b2314db0856f72ca0b49980cd5413b8c852a7349f5fee0859'
    page.evaluate(decoder.read_text()+'\n;void 0')
    result = page.evaluate("""()=>{
        const el=document.querySelector('#payQR'), w=el.width, h=el.height
        const image=el.getContext('2d').getImageData(0,0,w,h)
        return jsQR(image.data,w,h).data
    }""")
    assert result == url.split('/pay1/')[0]+'/pay1/guest-'+'b'*20+'/12'
    page.context.set_offline(True)
    page.evaluate("""()=>{
        if(Object.hasOwn(navigator,'onLine')){
            delete navigator.onLine
            window.dispatchEvent(new Event('offline'))
        }
    }""")
    page.wait_for_function("()=>document.getElementById('networkState').textContent===('"+('Offline' if lang=='en' else 'Hors ligne')+"')")
    assert page.is_disabled('#send') and page.text_content('#balance')=='—'
    reconnect()
    page.evaluate('draw()')
    assert page.is_disabled('#send') and page.text_content('#balance')=='—'
    assert page.text_content('#networkState') == ('Read-only' if lang=='en' else 'Lecture seule')
    assert not page.is_visible('#payQR') and page.is_disabled('#copyRequest')
    assert not posts and not errors, (posts,errors)
    page.context.close()
    print('PASS',lang,width,'synthetic review, canvas decode, expiry, zero writes')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise ValueError('Use python -I -B browser_check.py BASE CHROMIUM')
    with TemporaryDirectory() as temp, sync_playwright() as api:
        dest = Path(temp)/'trial'
        build(Path(sys.argv[1]),dest)
        browser = api.chromium.launch(executable_path=sys.argv[2],args=['--disable-background-networking'])
        try:
            for lang,width in [('en',1120),('fr',390)]:
                exercise(browser,dest/'site',lang,width)
        finally:
            browser.close()
