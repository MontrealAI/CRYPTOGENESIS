"""Exercise the actual encrypted file on an isolated, disposable HTTPS origin."""
from pathlib import Path
from secrets import token_urlsafe

PIN = "e64cb94bd17724d957c0cde9ec2ca814f506a7f2c01a38e3ccbce39152b1e851"
ENTRY = "e33d93ea60601e9503d53c43a1b0b16467a058ed12982e967b4456a71ce37e9c"


def need(ok):
    if not ok:
        raise AssertionError("LIGHT encrypted recovery refused")


def snapshot(page, code, finished):
    page.set_viewport_size({"width": 375, "height": 812})
    panel = page.locator('[data-light="recovery"] details').first
    panel.locator("summary").click()
    password = token_urlsafe(24)
    page.locator("input").first.fill(code)
    for field in panel.locator("input").all():
        field.fill(password)
    with page.expect_download(timeout=60000) as event:
        panel.locator("button").click()
    finished(page)
    blob = Path(event.value.path()).read_bytes()
    need(len(blob) == 84 and blob.startswith(b"LIGHT001") and bytes.fromhex(code) not in blob)
    need(all(not f.input_value() for f in page.locator('input[type=password]').all()))
    need(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
    print("PASS mobile EN encrypted backup before registration")
    return blob, password


def recover(page, backup, account, ref, balance, code, finished):
    page.set_viewport_size({"width": 360, "height": 800})
    panel = page.locator('[data-light="recovery"] details').last
    panel.locator("summary").click()
    blob, password = backup
    changed = bytearray(blob)
    changed[-1] ^= 1
    owner = page.locator("section section").nth(2).locator("p").nth(1)
    for packet, phrase, valid in [(blob, password+"!", False), (bytes(changed), password, False),
                                  (blob, password, True)]:
        panel.locator('input[type=file]').set_input_files(
            dict(name="test.wallet", mimeType="application/octet-stream", buffer=packet))
        panel.locator('input[type=password]').fill(phrase)
        panel.locator("button").click()
        status = finished(page)
        need(not panel.locator('input[type=password]').input_value())
        need(page.get_by_role("status").count()==1)
        secret = panel.locator('[data-recovery-code][aria-live="off"]')
        need(secret.count()==1 and not secret.text_content())
        if not valid:
            need(not owner.text_content() and status.startswith("Ouverture impossible."))
            continue
        need(status.startswith("Lecture seule.") and ref in status and "bloc 7" in status)
        need(owner.text_content() == account+" · "+str(balance)+" TEST")
        need(all(page.locator("button").nth(i).is_disabled() for i in (3, 4, 5, 6)))
        need(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
        need(page.evaluate("""([pw,code])=>[localStorage,sessionStorage].every(store=>
          !JSON.stringify(store).includes(pw) && !JSON.stringify(store).includes(code) &&
          !Object.keys(store).some(k=>k.startsWith('test-grant')||k.startsWith('sovereign-test-outgoing')))""",
                           [password, code]))
    page.get_by_role("button", name="Verrouiller le portefeuille").click()
    finished(page)
    need(not owner.text_content() and ref not in page.locator("main").text_content())
    print("PASS FR fresh store H7 balance and native receipt, wrong phrase and changed file refused, locked")


def engines(p, backup, code, chain):
    # Test transport for the JS module only. No network or wallet RPC, no TLS claims.
    vault = Path(__file__).with_name("vault.mjs").read_bytes()
    blob, password = backup
    for engine in (p.firefox, p.webkit):
        browser = engine.launch()
        try:
            page = browser.new_page(viewport={"width": 360, "height": 800})
            def route(r):
                url = r.request.url
                if url == "https://light.invalid/":
                    return r.fulfill(content_type="text/html", body="<html lang=fr></html>")
                if url == "https://light.invalid/vault.mjs":
                    return r.fulfill(content_type="text/javascript", body=vault)
                return r.abort()
            page.route("**/*", route)
            page.goto("https://light.invalid/")
            ok = page.evaluate("""async ([bytes,password,chain,code])=>{
              const {sealRecovery,openRecovery}=await import('/vault.mjs')
              const result=await openRecovery(Uint8Array.from(bytes),password,chain)
              const hex=x=>Array.from(x,b=>b.toString(16).padStart(2,'0')).join('')
              if(hex(result)!==code) return false
              const next=await sealRecovery(result,password,chain)
              if(hex(await openRecovery(next,password,chain))!==code) return false
              next[36]^=1
              try {await openRecovery(next,password,chain)} catch {return true}
              return false
            }""", [list(blob), password, chain, code])
            need(ok)
            print("PASS", engine.name, browser.version, "Chromium file interop and refusal, codec only")
        finally:
            browser.close()
