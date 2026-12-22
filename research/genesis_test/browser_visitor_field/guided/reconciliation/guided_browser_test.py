"""Real-browser guided private onboarding and actual disposable native receipt."""
from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import os,sys,re,time,ssl,urllib.request,json
origin=sys.argv[1];code=sys.stdin.readline().strip()
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_EXECUTABLE','/usr/bin/google-chrome'),headless=True,args=['--ignore-certificate-errors-spki-list='+Path('tls.spki').read_text().strip()])
    if os.environ.get('DISPOSABLE_STOCK_RECOVERY')=='1':
        assert os.environ['CHROMIUM_EXECUTABLE']
        assert browser.version=='158.0.8127.0'
        print('Stock recovery Chromium 158.0.8127.0',flush=True)
    def open(lang):
        page=browser.new_context(viewport={'width':390,'height':844},device_scale_factor=2,is_mobile=True,has_touch=True).new_page()
        page.goto(origin+('/start/fr' if lang=='fr' else '/start')+'#'+code)
        page.wait_for_url(origin+('/fr.html' if lang=='fr' else '/index.html'),timeout=30000)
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
                assert re.fullmatch('[a-f0-9]{64}',value)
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
    assert stored and re.fullmatch('[a-f0-9]{64}',stored[1])
    gid=stored[1]
    expect(btn('Demander des TEST une fois')).to_be_disabled()
    grant_reads=[]
    def false_positive(route):
        grant_reads.append(route.request.url.rsplit('/',1)[-1])
        route.fulfill(status=200,json={'id':gid,'status':'Finalized'})
    page.route('**/operations/status/*',false_positive)
    btn('Vérifier la demande de TEST').click()
    expect(box.get_by_text('Demande de TEST reçue; confirmation native en attente. '+gid,exact=True)).to_be_visible(timeout=180000)
    expect(box.get_by_text('Solde TEST vérifié sur cet appareil.',exact=True)).to_have_count(0)
    expect(btn('Examiner le paiement')).to_be_hidden()
    assert len(sent)==1 and grant_reads==[gid]
    page.evaluate("Date.now=()=>Number.MAX_SAFE_INTEGER")
    btn('Vérifier la demande de TEST').click()
    expect(box.get_by_role('status')).to_contain_text('a expiré')
    expect(box.get_by_role('button',name='Vérifier la demande de TEST',exact=True,include_hidden=True)).to_be_disabled()
    next_page=context.new_page()
    page.close()
    page=next_page
    page.on("request",lambda r:sent.append(r.url) if '/operations/' in r.url and r.method=='POST' else None)
    page.goto(origin+'/fr.html')
    box=page.locator('#walletCandidate')
    btn('Récupérer un portefeuille').click()
    box.get_by_label('Code de récupération TEST local').fill(recovery)
    btn('Ouvrir le portefeuille récupéré').click()
    expect(box.get_by_text('Demande de TEST reçue; confirmation native en attente. '+gid,exact=True)).to_be_visible(timeout=180000)
    expect(btn('Demander des TEST une fois')).to_be_disabled()
    assert len(sent)==1
    assert_no_saved_code(page)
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
    page.evaluate("k=>localStorage.setItem(k,'0'.repeat(64))",stored[0])
    btn('Vérifier la demande de TEST').click()
    expect(box.get_by_text('Demande enregistrée non vérifiée. Ne la renvoyez pas.',exact=True)).to_be_visible(timeout=180000)
    expect(btn('Examiner le paiement')).to_be_disabled()
    page.evaluate("([k,v])=>localStorage.setItem(k,v)",stored)
    btn('Actualiser les blocs certifiés').click()
    expect(box.get_by_text('Solde TEST vérifié sur cet appareil.',exact=True)).to_be_visible(timeout=180000)
    account=box.locator('p').filter(has_text=re.compile(r'^wallet-[a-f0-9]{40} · 100 TEST$')).first
    expect(account).to_be_visible(timeout=180000)
    name=account.inner_text().split(' · ')[0]
    assert len(sent)==1 and sent[0].endswith('/grant')
    amount=box.get_by_label('Montant en TEST')
    assert amount.evaluate('el=>el.readOnly')
    expect(amount).to_have_value('7')
    amount.evaluate("el=>{el.value='5';el.dispatchEvent(new Event('input'))}")
    btn('Examiner le paiement').click()
    expect(btn('Examiner le paiement')).to_be_enabled()
    expect(btn('Signer et envoyer une fois')).to_be_disabled()
    assert page.evaluate("!Object.keys(localStorage).some(k=>k.startsWith('sovereign-test-outgoing-v1:'))")
    amount.evaluate("el=>{el.value='7';el.dispatchEvent(new Event('input'))}")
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
    # Lose the tab too. Recovery must derive the same outgoing ID from storage.
    next_page=context.new_page()
    page.close()
    page=next_page
    page.on("request",lambda r:sent.append(r.url) if '/operations/' in r.url and r.method=='POST' else None)
    page.goto(origin+'/fr.html')
    box=page.locator('#walletCandidate')
    btn('Récupérer un portefeuille').click()
    box.get_by_label('Code de récupération TEST local').fill(recovery)
    btn('Ouvrir le portefeuille récupéré').click()
    expect(box.get_by_label('Identifiant du paiement',exact=True)).to_have_value(txid,timeout=180000)
    send=btn('Signer et envoyer une fois')
    expect(send).to_be_disabled()
    btn('Vérifier les reçus localement').click()
    expect(box.get_by_role('status')).to_contain_text('Paiement vérifié sur cet appareil au bloc 4',timeout=180000)
    expect(send).to_be_disabled()
    expect(btn('Examiner le paiement')).to_be_disabled()
    expect(box.get_by_text(name+' · 84 TEST')).to_be_visible()
    assert len(sent)==2 and sent[1].endswith('/pay')
    assert_no_saved_code(page)
    page.close()
    page,box=open('en')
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
    expect(btn('Review payment')).to_be_disabled()
    expect(btn('Sign and send once')).to_be_disabled()
    box.get_by_label('Payment ID',exact=True).fill(txid)
    box.get_by_role('button',name='Verify receipts locally',exact=True).click()
    expect(box.get_by_role('status')).to_contain_text('Verified on this device at block 4',timeout=180000)
    # Simulate crossing the controller's exact rendered end without a real running clock.
    page.evaluate("Date.now=()=>Number.MAX_SAFE_INTEGER")
    box.get_by_role('button',name='Refresh certified blocks').click()
    expect(box.get_by_role('status')).to_contain_text('This private test link has expired')
    expect(box.get_by_role('button',name='Refresh certified blocks',include_hidden=True)).to_be_disabled()
    expect(box.get_by_role('button',name='Create wallet',exact=True)).to_be_disabled()
    expect(box.get_by_role('button',name='Recover a wallet',exact=True)).to_be_disabled()
    browser.close()
print('PASS: guided EN/FR, proof unavailable fails closed, optional backup, manual same wallet recovery, full-width hidden/visible local field, false operator finality refused, grant exact-ID restored across expiry and ACK loss, no duplicate POST, payment ACK loss reconciled by native H4 receipt.',flush=True)
