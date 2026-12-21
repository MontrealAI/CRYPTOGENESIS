from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import os,sys,re,time
origin=sys.argv[1];code=sys.stdin.readline().strip()
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_EXECUTABLE','/usr/bin/google-chrome'),headless=True,args=['--ignore-certificate-errors-spki-list='+Path('tls.spki').read_text().strip()])
    page=browser.new_page(viewport={"width":390,"height":844})
    page.goto(origin+'/start/fr#'+code)
    page.wait_for_url(origin+'/fr.html',timeout=30000)
    box=page.locator('#walletCandidate');btn=lambda s: box.get_by_role('button',name=s,exact=True);pw=box.locator('input[type=password]')
    assert page.evaluate('isSecureContext')
    expect(page.locator('header .eyebrow')).to_have_text('TEST COMMUNAUTAIRE PRIVÉ')
    expect(page.locator('#flow')).to_be_hidden()
    expect(pw).to_be_hidden()
    btn('Créer un portefeuille TEST').click()
    expect(box.locator('code')).to_be_visible(timeout=180000)
    recovery=box.locator('code').inner_text(); assert re.fullmatch('[a-f0-9]{64}',recovery)
    expect(pw).to_be_hidden()
    expect(box.locator('p').filter(has_text='Inscription non vérifiée')).to_be_visible(timeout=180000)
    btn('Code sauvegardé · Demander 100 TEST').click()
    expect(box.locator('p').filter(has_text=re.compile(r'^wallet-[a-f0-9]{40} · 100 TEST$'))).to_be_visible(timeout=180000)
    expect(box.locator('code')).to_be_empty(timeout=180000)
    expect(pw).to_be_visible(timeout=180000)
    box.get_by_label('Montant en TEST').fill('7')
    expect(box.get_by_label('Portefeuille destinataire')).to_have_value('alice')
    btn('Examiner le paiement').click()
    send=btn('Signer et envoyer une fois')
    expect(send).to_be_enabled(timeout=180000);pw.fill(recovery);send.click()
    idfield=box.get_by_label('Identifiant du paiement',exact=True)
    expect(idfield).to_have_value(re.compile('[a-f0-9]{64}'),timeout=180000)
    txid=idfield.input_value()
    # Only the controller publishes Finalized after advancing the independent feed.
    # The subsequent UI verification independently checks native consensus, not this status.
    end=time.monotonic()+180
    while time.monotonic()<end:
        observed=page.evaluate("""async id=>{
          const r=await fetch('/operations/status/'+id,{cache:'no-store'});
          if (!r.ok || (await r.json()).status!=='Finalized')return false;
          const v=await fetch('/feed/'+'e'.repeat(64),{cache:'no-store'});
          if (!v.ok)return false; const f=(await v.json()).entries[0];
          return f.height===4 && f.ids.includes(id);
        }""",txid)
        if observed is True:break
        time.sleep(.3)
    else:raise AssertionError('The exact disposable H4 receipt ID did not arrive')
    print('Disposable H4 exact payment ID found in the feed before browser Verify.',flush=True)
    btn('Vérifier les reçus localement').click()
    expect(box.get_by_role('status')).to_contain_text('Paiement vérifié sur cet appareil au bloc 4',timeout=180000)
    browser.close()
