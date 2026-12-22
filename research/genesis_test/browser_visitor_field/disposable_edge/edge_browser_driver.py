from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import os,sys,re,time
origin=sys.argv[1];code=sys.stdin.readline().strip()
starter=os.environ.get("DISPOSABLE_BROWSER_STARTER_25")=="1"
public_sim=os.environ.get("DISPOSABLE_BROWSER_PUBLIC_SIM")=="1"
assert not public_sim or (starter and not code)
amount=25 if starter else 100
def entry(lang):
    leaf={"fr":"/fr.html","en":"/index.html"}[lang]
    return origin+leaf if public_sim else origin+("/start/fr" if lang=="fr" else "/start")+"#"+code
session_posts=[]
def watch_session(req):
    if req.method=="POST" and req.url==origin+"/session": session_posts.append(True)
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_EXECUTABLE','/usr/bin/google-chrome'),headless=True,args=['--ignore-certificate-errors-spki-list='+Path('tls.spki').read_text().strip()])
    page=browser.new_page()
    page.on('request',watch_session)
    page.goto(entry('fr'))
    page.wait_for_url(origin+'/fr.html',timeout=30000)
    box=page.locator('#walletCandidate');btn=lambda s: box.get_by_role('button',name=s,exact=True);pw=box.locator('input[type=password]')
    assert page.evaluate('isSecureContext')
    btn('Trouver les NŒUDS approuvés').click()
    create=btn('Créer un code de portefeuille')
    expect(create).to_be_enabled(timeout=180000);create.click()
    recovery=box.locator('code').inner_text(); assert re.fullmatch('[a-f0-9]{64}',recovery)
    pw.fill(recovery);btn('Ouvrir ou récupérer').click()
    expect(box.locator('p').filter(has_text='Inscription non vérifiée')).to_be_visible(timeout=180000)
    pw.fill(recovery);btn('Demander des TEST une fois').click()
    expect(box.locator('p').filter(has_text=re.compile(r'^wallet-[a-f0-9]{40} · '+str(amount)+r' TEST$'))).to_be_visible(timeout=180000)
    box.get_by_label('Montant en TEST').fill('7')
    expect(box.get_by_label('Portefeuille destinataire')).to_have_value('alice')
    btn('Examiner le paiement').click()
    send=btn('Signer et envoyer une fois')
    expect(send).to_be_enabled(timeout=180000);pw.fill(recovery)
    if starter:
        with page.expect_event("requestfailed",lambda req: req.url.endswith('/operations/pay')
                                        and req.method=="POST",timeout=180000):
            send.click()
    else: send.click()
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
    if starter:
        returned=browser.new_context()
        page=returned.new_page()
        def no_resend(route):
            raise AssertionError("Returning wallet attempted a grant or payment")
        page.route("**/operations/grant",no_resend)
        page.route("**/operations/pay",no_resend)
        page.on('request',watch_session)
        page.goto(entry('en'))
        page.wait_for_url(origin+'/index.html',timeout=30000)
        box=page.locator('#walletCandidate')
        btn('Find approved NODEs').click()
        unlock=btn('Open or recover')
        expect(unlock).to_be_enabled(timeout=180000)
        box.locator('input[type=password]').fill(recovery)
        unlock.click()
        expect(box.locator('p').filter(has_text=re.compile(r'^wallet-[a-f0-9]{40} · 9 TEST$'))).to_be_visible(timeout=180000)
        box.get_by_label('Payment ID',exact=True).fill(txid)
        btn('Verify receipts locally').click()
        expect(box.get_by_role('status')).to_contain_text('Verified on this device at block 4',timeout=180000)
        returned.close()
    if public_sim: assert not session_posts
    browser.close()
