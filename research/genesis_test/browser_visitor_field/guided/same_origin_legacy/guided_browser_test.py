"""Real-browser guided private onboarding and actual disposable native receipt."""
from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import sys,re,time,ssl,urllib.request,json
origin=sys.argv[1];code=sys.stdin.readline().strip()
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--ignore-certificate-errors-spki-list='+Path('tls.spki').read_text().strip()])
    def open(lang,url=None):
        url=url or origin
        page=browser.new_context(viewport={'width':390,'height':844},device_scale_factor=2,is_mobile=True,has_touch=True).new_page()
        page.goto(url+('/start/fr' if lang=='fr' else '/start')+'#'+code)
        page.wait_for_url(url+('/fr.html' if lang=='fr' else '/index.html'),timeout=30000)
        return page,page.locator('#walletCandidate')
    english,box=open('en')
    expect(english.get_by_text('PRIVATE TEST',exact=True)).to_be_visible()
    expect(english.get_by_text('READ-ONLY PREVIEW',exact=True)).to_have_count(0)
    sent=[]
    english.on("request",lambda r:sent.append(r.url) if '/operations/' in r.url and r.method=='POST' else None)
    create=box.get_by_role('button',name='Create wallet',exact=True)
    expect(create).to_be_enabled()
    expect(box.get_by_role('button',name='Find approved NODEs')).to_be_hidden()
    english.route('**/feed/**',lambda route:route.abort())
    create.click()
    expect(box.get_by_role('status')).to_contain_text('Ask for a fresh link',timeout=45000)
    expect(box.get_by_text('Registration unverified')).to_have_count(0)
    expect(box.get_by_text('Recovery backup (optional)')).to_be_hidden()
    assert not sent
    english.unroute('**/feed/**')
    create.click()
    expect(box.get_by_role('status')).to_contain_text('Wallet open',timeout=180000)
    expect(box.get_by_role('button',name='Request TEST once')).to_be_enabled()
    expect(box.locator('code')).to_have_text('')
    expect(box.get_by_label('Local TEST recovery code')).to_be_hidden()
    assert not sent
    english.evaluate('window.dispatchEvent(new Event("pagehide"))')
    expect(create).to_be_enabled()
    expect(box.get_by_role('button',name='Request TEST once')).to_be_hidden()
    english.close()
    page,box=open('fr')
    expect(page.get_by_text('ESSAI TEST PRIVÉ',exact=True)).to_be_visible()
    expect(page.get_by_text('APERÇU EN LECTURE SEULE',exact=True)).to_have_count(0)
    btn=lambda s:box.get_by_role('button',name=s,exact=True)
    sent=[]
    page.on("request",lambda r:sent.append(r.url) if '/operations/' in r.url and r.method=='POST' else None)
    btn('Créer un portefeuille').click()
    expect(box.get_by_role('status')).to_contain_text('Portefeuille ouvert',timeout=180000)
    expect(box.locator('code')).to_have_text('')
    assert not sent
    box.get_by_text('Sauvegarde de récupération (facultative)',exact=True).click()
    expect(box.locator('code')).to_have_text(re.compile('[a-f0-9]{64}'))
    recovery=box.locator('code').inner_text()
    legacy_key=[]
    def assert_no_saved_code(page):
        inventory=page.evaluate("""async()=>{
          const db=typeof indexedDB.databases==='function' ? await indexedDB.databases() : [];
          const names=typeof caches==='undefined' ? [] : await caches.keys();
          return {local:Object.entries(localStorage),session:Object.entries(sessionStorage),db,names};
        }""")
        assert recovery not in str(inventory)
        assert inventory['session']==[] and inventory['db']==[] and inventory['names']==[]
        for key,value in inventory['local']:
            if key.startswith('sovereign-reader-v1:'):
                public_floor=json.loads(value)
                assert sorted(public_floor)==['height','link']
                assert type(public_floor['height']) is int and type(public_floor['link']) is str
            else:
                assert key.startswith(('test-grant-v1:','sovereign-test-outgoing-v1:'))
                assert re.fullmatch('[a-f0-9]{64}',value) or (value=='hold' and key in legacy_key)
    box.get_by_text('Sauvegarde de récupération (facultative)',exact=True).click()
    expect(box.locator('code')).to_have_text('')
    assert_no_saved_code(page)
    assert not sent
    context=page.context
    # Deliver the actual POST to the exact gateway but lose its response.
    def lose_ack(route):
        ctx=ssl.create_default_context(cafile='tls.crt')
        r=route.request
        headers={k:v for k,v in r.all_headers().items() if k in ('origin','content-type','cookie')}
        with urllib.request.urlopen(urllib.request.Request(r.url,r.post_data_buffer,headers,method='POST'),context=ctx) as response:
            assert 200<=response.status<300
        route.abort()
    page.route('**/operations/grant',lose_ack)
    btn('Demander des TEST une fois').click()
    expect(box.get_by_role('status')).to_contain_text('n’est pas confirmée',timeout=180000)
    stored=page.evaluate("""Object.entries(localStorage).find(([k])=>k.startsWith('test-grant-v1:'))""")
    assert stored and stored[1]=='hold'
    legacy_key.append(stored[0])
    expect(btn('Demander des TEST une fois')).to_be_disabled()
    Path('legacy-ack-lost').touch()
    end=time.monotonic()+180
    while not Path('upgrade-ready').is_file() and time.monotonic()<end: time.sleep(.1)
    gid=Path('upgrade-ready').read_text()
    assert re.fullmatch('[a-f0-9]{64}',gid) and gid!='hold'
    context=page.context
    upgraded=context.new_page()
    page.close()
    page=upgraded
    page.goto(origin+'/fr.html')
    box=page.locator('#walletCandidate')
    assert page.evaluate('(k)=>localStorage.getItem(k)',legacy_key[0])=='hold'
    page.on("request",lambda r:sent.append(r.url) if '/operations/' in r.url and r.method=='POST' else None)
    assert page.evaluate('(k)=>localStorage.getItem(k)',legacy_key[0])=='hold'
    expect(btn('Créer un portefeuille')).to_be_hidden()
    btn('Récupérer un portefeuille').click()
    field=box.get_by_label('Code de récupération TEST local')
    field.fill('1'*64)
    btn('Ouvrir le portefeuille récupéré').click()
    expect(box.get_by_role('status')).to_contain_text('n’a pas pu être ouvert',timeout=180000)
    expect(btn('Demander des TEST une fois')).to_be_hidden()
    btn('Récupérer un portefeuille').click() if not field.is_visible() else None
    field.fill(recovery)
    # There is no status response on the new origin yet. Preserve the exact existing hold.
    page.route('**/operations/status/*',lambda r:r.abort())
    btn('Ouvrir le portefeuille récupéré').click()
    expect(box.get_by_text('Attribution d’origine en attente ou partielle. Ne la redemandez pas. '+gid,exact=True)).to_be_visible(timeout=180000)
    expect(btn('Demander des TEST une fois')).to_be_hidden()
    expect(btn('Examiner le paiement')).to_be_hidden()
    assert len(sent)==1
    assert_no_saved_code(page)
    page.unroute('**/operations/status/*')
    Path('allow-native-grant').touch()
    until=time.monotonic()+180
    while time.monotonic()<until:
        observed=page.evaluate("""async id=>{
          const r=await fetch('/operations/status/'+id,{cache:'no-store'});
          return r.ok && (await r.json()).status==='Finalized'
        }""",gid)
        if observed is True:break
        time.sleep(.25)
    else:raise AssertionError('Exact grant did not finalize')
    blocked=[]
    def hide_status(route):
        blocked.append(route.request.url.rsplit('/',1)[-1])
        route.abort()
    page.route('**/operations/status/*',hide_status)
    btn('Vérifier la demande de TEST').click()
    expect(btn('Vérifier la demande de TEST')).to_be_enabled(timeout=180000)
    assert gid in blocked
    expect(box.get_by_text('Attribution d’origine en attente ou partielle. Ne la redemandez pas. '+gid,exact=True)).to_be_visible(timeout=180000)
    expect(btn('Examiner le paiement')).to_be_hidden()
    page.unroute('**/operations/status/*')
    btn('Vérifier la demande de TEST').click()
    expect(box.get_by_text('Solde TEST vérifié sur cet appareil. '+gid,exact=True)).to_be_visible(timeout=180000)
    account=box.locator('p').filter(has_text=re.compile(r'^wallet-[a-f0-9]{40} · 100 TEST$')).first
    expect(account).to_be_visible(timeout=180000)
    name=account.inner_text().split(' · ')[0]
    assert len(sent)==1 and sent[0].endswith('/grant')
    box.get_by_label('Montant en TEST').fill('7')
    expect(box.get_by_label('Portefeuille destinataire')).to_have_value('alice')
    btn('Examiner le paiement').click()
    send=btn('Signer et envoyer une fois')
    expect(send).to_be_enabled(timeout=180000)
    expect(box.get_by_label('Code de récupération TEST local')).to_be_hidden()
    page.route('**/operations/pay',lose_ack)
    send.click()
    idfield=box.get_by_label('Identifiant du paiement',exact=True)
    expect(idfield).to_have_value(re.compile('[a-f0-9]{64}'),timeout=180000)
    txid=idfield.input_value()
    end=time.monotonic()+180
    while time.monotonic()<end:
        observed=page.evaluate("""async id=>{
          const r=await fetch('/operations/status/'+id,{cache:'no-store'});
          if (!r.ok || (await r.json()).status!=='Finalized')return false;
          const v=await fetch('/feed/'+'e'.repeat(64),{cache:'no-store'});
          if (!v.ok)return false;const f=(await v.json()).entries[0];
          return f.height===4 && f.ids.includes(id);
        }""",txid)
        if observed is True:break
        time.sleep(.3)
    else:raise AssertionError('The exact disposable H4 receipt ID did not arrive')
    btn('Vérifier les reçus localement').click()
    expect(box.get_by_role('status')).to_contain_text('Paiement vérifié sur cet appareil au bloc 4',timeout=180000)
    assert len(sent)==2 and sent[1].endswith('/pay')
    assert page.evaluate('(k)=>localStorage.getItem(k)',legacy_key[0])=='hold'
    assert_no_saved_code(page)
    page.close()
    page,box=open('en',origin)
    box.get_by_role('button',name='Recover a wallet',exact=True).click()
    field=box.get_by_label('Local TEST recovery code',exact=True)
    expect(field).to_be_visible()
    assert field.bounding_box()['width']>=260
    recover=box.get_by_role('button',name='Open recovered wallet',exact=True)
    expect(recover).to_be_disabled()
    expect(box.get_by_text('Paste the 64-character code you saved privately. Never send it to anyone.')).to_be_visible()
    field.fill(recovery)
    expect(recover).to_be_enabled()
    recover.click()
    expect(box.get_by_text(name+' · 84 TEST')).to_be_visible(timeout=180000)
    expect(field).to_be_hidden()
    expect(box.locator('code')).to_have_text('')
    box.get_by_label('Payment ID',exact=True).fill(txid)
    box.get_by_role('button',name='Verify receipts locally',exact=True).click()
    expect(box.get_by_role('status')).to_contain_text('Verified on this device at block 4',timeout=180000)
    # Simulate crossing the controller's exact rendered end without a real running clock.
    page.evaluate("Date.now=()=>Number.MAX_SAFE_INTEGER")
    box.get_by_role('button',name='Refresh certified blocks').click()
    expect(box.get_by_role('status')).to_contain_text('This private test link has expired')
    expect(box.get_by_role('button',name='Refresh certified blocks',include_hidden=True)).to_be_disabled()
    expect(box.get_by_role('button',name='Create wallet',exact=True,include_hidden=True)).to_be_disabled()
    expect(box.get_by_role('button',name='Recover a wallet',exact=True)).to_be_disabled()
    browser.close()
print('PASS: guided EN/FR, proof unavailable fails closed, optional backup, manual same wallet recovery, full-width hidden/visible local field, same HTTPS origin, genuine 4e8f4cc legacy hold retained without overwrite, wrong-wallet refusal, independently pinned exact-ID restored with no grant resubmission, no duplicate POST, payment ACK loss reconciled by native H4 receipt.',flush=True)

