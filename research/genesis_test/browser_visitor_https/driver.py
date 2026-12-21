"""Drive the real desktop Chromium EN/FR wallet, not a DOM/Worker mock."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import json,sys,re,os
primary,alternate,closed,chain,flag,one,named_flag=sys.argv[1:]
named=named_flag=='1'
dynamic=flag=="1"
single=one=="1"
height="4" if named else ("6" if dynamic else "4")
send_fr=os.environ.get('TEST_SEND_LANGUAGE','en')=='fr'
sender_slot=1 if send_fr else 0
recipient_slot=0 if send_fr else 1
send_lang='fr' if send_fr else 'en'
return_lang='en' if send_fr else 'fr'
payment_label='Identifiant du paiement' if send_fr else 'Payment ID'
verify_label='Vérifier les reçus localement' if send_fr else 'Verify receipts locally'
send_copy=('Paiement vérifié sur cet appareil au bloc ' if send_fr else 'Verified on this device at block ')+height
return_copy=('Verified on this device at block ' if send_fr else 'Paiement vérifié sur cet appareil au bloc ')+height
def req(kind,payload=None):
    print(json.dumps([kind,payload]),flush=True)
    if kind!='log': assert sys.stdin.readline().strip()=='ok'
def wallet(p): return p.locator('#walletCandidate')
def btn(p,label): return wallet(p).get_by_role('button',name=label,exact=True)
def password(p): return wallet(p).locator('input[type=password]')
def wait(p,tx): expect(wallet(p).get_by_role('status')).to_contain_text(tx,timeout=180000)
def go(p,origin,path,language):
    p.goto(origin+path,wait_until='domcontentloaded')
    expect(wallet(p).get_by_role('heading',name='My TEST wallet' if language=='en' else 'Mon portefeuille TEST')).to_be_visible()
def recover(p,code,lang):
    if named:
        btn(p,'Recover a wallet' if lang=='en' else 'Récupérer un portefeuille').click()
    else:
        btn(p,'Find approved NODEs' if lang=='en' else 'Trouver les NŒUDS approuvés').click()
    expect(password(p)).to_be_enabled(timeout=180000)
    password(p).fill(code)
    label=('Recover my wallet' if lang=='en' else 'Récupérer mon portefeuille') if named else ('Open or recover' if lang=='en' else 'Ouvrir ou récupérer')
    btn(p,label).click()
    account=wallet(p).locator('p').filter(has_text=re.compile(r'^wallet-[a-f0-9]{40} · ')).first
    expect(account).to_be_visible(timeout=180000)
    return account.inner_text()
def errors(p):
    p.on('pageerror',lambda e:print('pageerror '+str(e),file=sys.stderr))
    p.on('console',lambda msg: print('console '+msg.text,file=sys.stderr) if msg.type=='error' else None)
with sync_playwright() as p:
    chrome=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_EXECUTABLE', '/usr/bin/google-chrome'),headless=True,args=['--ignore-certificate-errors-spki-list='+Path('tls.spki').read_text().strip()])
    c0=chrome.new_context(); q=c0.new_page(); errors(q)
    for lang,path in [('en','/index.html'),('fr','/fr.html')]:
        go(q,closed,path,lang)
        assert wallet(q).locator('button:not([disabled])').count()==0
        expect(q.locator('header .eyebrow')).to_have_text('READ-ONLY PREVIEW' if lang=='en' else 'APERÇU EN LECTURE SEULE')
    c0.close()
    req('log','Exact closed EN/FR pages rendered over pinned loopback HTTPS; every wallet action disabled as designed.')
    contexts=[chrome.new_context() for _ in range(1 if named else (3 if dynamic else 2))]
    pages=[c.new_page() for c in contexts]
    codes=[]; accounts=[]
    for q,lang,path in zip(pages,[send_lang] if named else ['en','fr','en'],['/fr.html' if send_fr else '/index.html'] if named else ['/index.html','/fr.html','/index.html']):
        errors(q)
        go(q,primary,path,lang)
        assert q.evaluate('isSecureContext && !!navigator.locks')
        if named:
            expect(password(q)).to_be_hidden()
            btn(q,'Create a TEST wallet' if lang=='en' else 'Créer un portefeuille TEST').click()
            recovery=wallet(q).locator('code')
            expect(recovery).to_be_visible(timeout=180000)
            assert re.fullmatch('[a-f0-9]{64}',recovery.inner_text())
            codes.append(recovery.inner_text())
            expect(password(q)).to_be_hidden()
            continue
        btn(q,'Find approved NODEs' if lang=='en' else 'Trouver les NŒUDS approuvés').click()
        b=btn(q,'Create a wallet code' if lang=='en' else 'Créer un code de portefeuille')
        expect(b).to_be_enabled(timeout=180000); b.click()
        code=wallet(q).locator('code').inner_text()
        assert re.fullmatch('[0-9a-f]{64}',code)
        codes.append(code)
        name=recover(q,code,lang).split(' · ')[0]
        # Disposable out-of-band roster enrollment only; never published or applied to live.
        if dynamic:
            accounts.append(name)
            continue
        pub=q.evaluate("""async ([code,chain])=> {
          const {inWorker}=await import('/wallet.mjs');
          return await inWorker(Uint8Array.from(code.match(/../g), x=>parseInt(x,16)),chain,{kind:'identify'})
        }""",[code,chain])
        assert name==pub['account']; accounts.append(name)
        req('enroll',[name,pub['policy']])
    req('log','Local creation and certified history verification complete.')
    for q,lang,code in zip(pages,[send_lang] if named else ['en','fr','en'],codes):
        if not dynamic: q.evaluate('x=>globalThis.disposableRoster=x',accounts)
        if named:
            btn(q,'I saved my code · Request 100 TEST' if lang=='en' else 'Code sauvegardé · Demander 100 TEST').click()
        else:
            password(q).fill(code)
            btn(q,'Request TEST once' if lang=='en' else 'Demander des TEST une fois').click()
        account=wallet(q).locator('p').filter(has_text=re.compile(r'^wallet-[a-f0-9]{40} · 100 TEST$')).first
        expect(account).to_be_visible(timeout=180000)
    req('log',f"{len(pages)} browsers produced possession proofs and obtained 100 TEST from native disposable sponsor ({'unrostered' if dynamic else 'pinned two-slot'}).")
    if named: sender_slot=0
    q=pages[sender_slot]
    to_field=wallet(q).get_by_label('Portefeuille destinataire' if send_fr else 'Receiving wallet')
    amount_field=wallet(q).get_by_label('Montant en TEST' if send_fr else 'Amount in TEST')
    amount_field.fill('7')
    if named:
        expect(to_field).to_have_value('alice')
        assert to_field.evaluate('el=>el.readOnly')
    else: to_field.fill(accounts[recipient_slot])
    btn(q,'Examiner le paiement' if send_fr else 'Review payment').click()
    send=btn(q,'Signer et envoyer une fois' if send_fr else 'Sign and send once')
    expect(send).to_be_enabled(timeout=180000);password(q).fill(codes[sender_slot]);send.click()
    id_field=wallet(q).get_by_label(payment_label,exact=True)
    expect(id_field).to_have_value(re.compile('[a-f0-9]{64}'),timeout=180000)
    txid=id_field.input_value()
    expect(send).to_be_disabled()
    req('log',f'{send_lang.upper()} browser signed and sent once; lost acknowledgement left pending transaction ID.')
    if not single: req('withdraw')
    btn(q,verify_label).click()
    wait(q,send_copy)
    expect(wallet(q).locator('p').filter(has_text=txid).first).to_be_visible(timeout=180000)
    q.reload(wait_until='domcontentloaded')
    state=recover(q,codes[sender_slot],send_lang)
    assert state.endswith('84 TEST')
    saved=wallet(q).get_by_label(payment_label,exact=True).input_value()
    assert not saved or saved==txid
    req('log','Same-origin reopen '+('automatically recalled the exact ID.' if saved else 'did not recall the old ID automatically.'))
    wallet(q).get_by_label(payment_label,exact=True).fill(txid)
    btn(q,verify_label).click();wait(q,send_copy)
    expect(wallet(q).locator('p').filter(has_text=txid).first).to_be_visible(timeout=180000)
    clean=chrome.new_context(); q=clean.new_page(); errors(q)
    go(q,alternate,'/index.html' if send_fr else '/fr.html',return_lang)
    assert recover(q,codes[sender_slot],return_lang).endswith('84 TEST')
    wallet(q).get_by_label('Payment ID' if send_fr else 'Identifiant du paiement',exact=True).fill(txid)
    btn(q,'Verify receipts locally' if send_fr else 'Vérifier les reçus localement').click();wait(q,return_copy)
    expect(wallet(q).locator('p').filter(has_text=txid).first).to_be_visible(timeout=180000)
    if single:
        req('log',f'Single HTTPS route: reopened and clean {return_lang.upper()} profile independently verified the same native receipt by exact ID. No failover claim.')
    else:
        req('log',f'Verified through alternate NODE after first withdrew; clean {return_lang.upper()} second origin recovered wallet and receipt by exact public transaction ID.')
    req('evidence')
    chrome.close()

