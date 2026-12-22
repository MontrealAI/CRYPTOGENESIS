"""Real-browser guided private onboarding and actual disposable native receipt."""
from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import os,sys,re,time
origin=sys.argv[1];code=sys.stdin.readline().strip()
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_EXECUTABLE','/usr/bin/google-chrome'),headless=True,args=['--ignore-certificate-errors-spki-list='+Path('tls.spki').read_text().strip()])
    def open(lang):
        page=browser.new_page(viewport={'width':390,'height':844},device_scale_factor=2,is_mobile=True,has_touch=True)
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
    lang=os.environ.get('GUIDED_SEND_LANGUAGE','fr')
    assert lang in ('en','fr')
    def label(en,fr): return en if lang=='en' else fr
    page,box=open(lang)
    expect(page.get_by_text(label('PRIVATE TEST','ESSAI TEST PRIVÉ'),exact=True)).to_be_visible()
    expect(page.get_by_text(label('READ-ONLY PREVIEW','APERÇU EN LECTURE SEULE'),exact=True)).to_have_count(0)
    btn=lambda s:box.get_by_role('button',name=s,exact=True)
    sent=[]
    page.on("request",lambda r:sent.append(r.url) if '/operations/' in r.url and r.method=='POST' else None)
    btn(label('Create wallet','Créer un portefeuille')).click()
    expect(box.get_by_role('status')).to_contain_text(label('Wallet open','Portefeuille ouvert'),timeout=180000)
    expect(box.locator('code')).to_have_text('')
    assert not sent
    box.get_by_text(label('Recovery backup (optional)','Sauvegarde de récupération (facultative)'),exact=True).click()
    expect(box.locator('code')).to_have_text(re.compile('[a-f0-9]{64}'))
    recovery=box.locator('code').inner_text()
    box.get_by_text(label('Recovery backup (optional)','Sauvegarde de récupération (facultative)'),exact=True).click()
    expect(box.locator('code')).to_have_text('')
    assert not sent
    btn(label('Request TEST once','Demander des TEST une fois')).click()
    account=box.locator('p').filter(has_text=re.compile(r'^wallet-[a-f0-9]{40} · 100 TEST$')).first
    expect(account).to_be_visible(timeout=180000)
    name=account.inner_text().split(' · ')[0]
    assert len(sent)==1 and sent[0].endswith('/grant')
    amount=box.get_by_label(label('Amount in TEST','Montant en TEST'))
    expect(amount).to_have_value('7')
    assert amount.evaluate('el=>el.readOnly')
    review=btn(label('Review payment','Examiner le paiement'))
    send=btn(label('Sign and send once','Signer et envoyer une fois'))
    # A mismatched private amount must never reach the signing reservation.
    amount.evaluate("el=>{el.value='5';el.dispatchEvent(new Event('input'))}")
    review.click()
    expect(review).to_be_enabled()
    expect(send).to_be_disabled()
    assert page.evaluate("!Object.keys(localStorage).some(k=>k.startsWith('sovereign-test-outgoing-v1:'))")
    assert len(sent)==1
    amount.evaluate("el=>{el.value='7';el.dispatchEvent(new Event('input'))}")
    expect(box.get_by_label(label('Receiving wallet','Portefeuille destinataire'))).to_have_value('alice')
    review.click()
    expect(send).to_be_enabled(timeout=180000)
    expect(box.get_by_label(label('Local TEST recovery code','Code de récupération TEST local'))).to_be_hidden()
    failed=[]
    page.on('requestfailed',lambda r:failed.append(True) if r.url==origin+'/operations/pay' else None)
    send.click()
    idfield=box.get_by_label(label('Payment ID','Identifiant du paiement'),exact=True)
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
    if os.environ.get('GUIDED_LOST_ACK')=='1':
        expect(send).to_be_disabled()
        assert failed==[True]
    btn(label('Refresh certified blocks','Actualiser les blocs certifiés')).click()
    expect(box.get_by_role('status')).to_contain_text(label('Finalized at block 4','Paiement finalisé au bloc 4'),timeout=180000)
    assert len(sent)==2
    btn(label('Verify receipts locally','Vérifier les reçus localement')).click()
    expect(box.get_by_role('status')).to_contain_text(label('Verified on this device at block 4','Paiement vérifié sur cet appareil au bloc 4'),timeout=180000)
    expect(review).to_be_disabled()
    expect(send).to_be_disabled()
    expect(box.get_by_text(name+' · 84 TEST')).to_be_visible()
    assert len(sent)==2 and sent[1].endswith('/pay')
    page.close()
    # A separate context in the other language must verify the exact same receipt.
    lang='fr' if lang=='en' else 'en'
    page,box=open(lang)
    box.get_by_role('button',name=label('Recover a wallet','Récupérer un portefeuille'),exact=True).click()
    field=box.get_by_label(label('Local TEST recovery code','Code de récupération TEST local'),exact=True)
    expect(field).to_be_visible()
    assert field.bounding_box()['width']>=260
    recover=box.get_by_role('button',name=label('Open recovered wallet','Ouvrir le portefeuille récupéré'),exact=True)
    expect(recover).to_be_disabled()
    expect(box.get_by_text(label('Paste the 64-character code you saved privately. Never send it to anyone.','Collez le code de 64 caractères gardé en privé. Ne l’envoyez à personne.'))).to_be_visible()
    field.fill(recovery)
    expect(recover).to_be_enabled()
    recover.click()
    expect(box.get_by_text(name+' · 84 TEST')).to_be_visible(timeout=180000)
    recovered_review=box.get_by_role('button',name=label('Review payment','Examiner le paiement'),exact=True)
    recovered_send=box.get_by_role('button',name=label('Sign and send once','Signer et envoyer une fois'),exact=True)
    expect(recovered_review).to_be_disabled()
    expect(recovered_send).to_be_disabled()
    expect(field).to_be_hidden()
    expect(box.locator('code')).to_have_text('')
    restored=box.get_by_label(label('Payment ID','Identifiant du paiement'),exact=True)
    expect(restored).to_have_value(txid)
    assert restored.evaluate('el=>el.readOnly')
    assert len(sent)==2
    box.get_by_role('button',name=label('Verify receipts locally','Vérifier les reçus localement'),exact=True).click()
    expect(box.get_by_role('status')).to_contain_text(label('Verified on this device at block 4','Paiement vérifié sur cet appareil au bloc 4'),timeout=180000)
    expect(recovered_review).to_be_disabled()
    expect(recovered_send).to_be_disabled()
    assert page.evaluate("!Object.keys(localStorage).some(k=>k.startsWith('sovereign-test-outgoing-v1:'))")
    # Simulate crossing the controller's exact rendered end without a real running clock.
    page.evaluate("Date.now=()=>Number.MAX_SAFE_INTEGER")
    box.get_by_role('button',name=label('Refresh certified blocks','Actualiser les blocs certifiés')).click()
    expect(box.get_by_role('status')).to_contain_text(label('This private test link has expired','Ce lien d’essai privé a expiré'))
    expect(box.get_by_role('button',name=label('Refresh certified blocks','Actualiser les blocs certifiés'),include_hidden=True)).to_be_disabled()
    expect(box.get_by_role('button',name=label('Create wallet','Créer un portefeuille'),exact=True)).to_be_disabled()
    expect(box.get_by_role('button',name=label('Recover a wallet','Récupérer un portefeuille'),exact=True)).to_be_disabled()
    browser.close()
print('PASS: guided EN/FR, proof unavailable fails closed, optional backup, manual same wallet recovery, full-width hidden/visible local field, no automatic grant or payment, native H4 receipt.',flush=True)

