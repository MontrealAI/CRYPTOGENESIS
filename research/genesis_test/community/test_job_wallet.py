"""Verify a completed TEST exercise through the read-only gateway and offline browser."""
from datetime import datetime,timezone
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from playwright.sync_api import sync_playwright
from cryptogenesis import codec, submission, wallet
from test_edge import check, packet, save_payment, servers


def exercise(feed,js,chromium,out):
    t=wallet.read_json(feed/'head.json')['statement']['issued_at']+1
    out.mkdir()
    with TemporaryDirectory() as tmp, patch('time.time',return_value=t), servers(
            Path(tmp),feed,js,'0'*64) as hooks, sync_playwright() as pw:
        local,_,site,gateway,pins,leaf,_,_,restart=hooks
        browser=pw.chromium.launch(executable_path=str(chromium),
            args=['--ignore-certificate-errors-spki-list='+','.join(pins)])
        for h,phase,amount in [(1,'open',15),(6,'settled',0),(11,'settled',0),(12,None,None)]:
            fr=h in (1,11)
            tx=wallet.read_json(feed/f'block-{h}.json')['body']['transactions'][0]
            ident=submission.transaction_id(tx)
            response=packet(gateway,leaf,'/proof/'+ident)
            check(response[0]==200,'missing proof')
            if h in (6,11):
                restart()
                check(packet(gateway,leaf,'/proof/'+ident)==response,'changed original')
            p=browser.new_page(viewport={'width':390 if fr else 1300,'height':870})
            p.clock.set_fixed_time(datetime.fromtimestamp(t,timezone.utc))
            p.goto(site+('/fr.html#' if fr else '/index.html#')+ident)
            p.wait_for_function("""() => !document.querySelector('#receipt').hidden ||
              /Could not verify|Vérification impossible/.test(document.querySelector('#state').textContent)""",timeout=90000)
            check(p.is_visible('#receipt'),(h,p.inner_text('#state')))
            if phase:
                check(tx['body']['payload']['action'] in p.inner_text('#result') and
                      phase in p.inner_text('#summary'),'action at inclusion')
            dest=out/str(h)
            saved=save_payment(p,dest)
            p.close()
            page=browser.new_page(offline=True,locale='fr-CA' if fr else 'en-CA',viewport={'width':390,'height':820})
            page.goto((dest/'verify-payment.html').resolve().as_uri())
            def verify(path,expected):
                page.set_input_files('#anchor',dest/'trust.json')
                page.set_input_files('#proof',path)
                page.click('#verify')
                page.wait_for_selector('#state[data-state=verified],#state[data-state=failed]',timeout=120000)
                check(page.is_visible('#receipt')==expected,(h,page.inner_text('#state')))
            verify(saved,True)
            text=page.inner_text('#receipt')
            check(ident in text and page.evaluate('document.body.scrollWidth<=innerWidth'),'receipt layout')
            if phase:
                check(phase in text and ('Séquestre ' if fr else 'Escrow ')+str(amount)+' TEST' in text
                      and ('Frais de mission ' if fr else 'Job fees ')+('3' if h==1 else '15')+' TEST' in text,
                      'Job economics')
                if h!=1:
                    check(tx['body']['payload']['input']['job'] in text,'wrong job')
                header,rest=saved.read_bytes().split(b'\n',1)
                bad=dict(codec.loads(header),format='sovereign.test.payment.v1',verifier='payment-v1')
                (Path(tmp)/'wrong.jsonl').write_bytes(codec.canonical(bad)+b'\n'+rest)
                verify(Path(tmp)/'wrong.jsonl',False)
            else:
                check('7 TEST' in text and '9 TEST' in text,'prior jobs broke transfer')
            page.close()
            print('PASS',h,phase or 'transfer',ident,flush=True)
        browser.close()


if __name__=='__main__':
    exercise(*map(Path,sys.argv[1:]))
