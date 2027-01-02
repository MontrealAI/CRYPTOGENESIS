"""Render actual wallet review code in a fresh Chromium DOM; synthetic inputs only."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "cryptogenesis/wallet_web/wallet.js"
PRELUDE = "let lang='en'; const en={},fr={}; const latest={native_symbol:'TEST'},get=id=>document.getElementById(id);\nconst translate=v=>(lang==='en'?en:fr)[v]||v,number=String,units=String,nativeRights=String,yesNo=String;\nlet draft;\n"
CHECKS = "const r={operation:'compute',actor:'DISPOSABLE',amount:null,fee:'7',total:null,expires:'2',chain_id:'fixture',tip:'tip',approval:'approval',compute:'exact raw input',evm_action:'evm_call',evm_runtime:'fixture-runtime',evm_method:'Enrolled.approve(address,uint256)',evm_arguments:'recipient = <tag>\\namount = 340282366920938463463374607431768211455',evm_address:'ab'.repeat(20),evm_code:'fixture-code',evm_selector:'095ea7b3',evm_input:'fixture-input',evm_bytes:'68',evm_gas:'10000',evm_value:'0',evm_native_debit:'7'};\nlet n=0; const assert=(x)=>{if(!x)throw Error('failed control '+n);n++};\nfunction facts(){return Object.fromEntries([...get('review-facts').children].map(x=>[x.firstChild.textContent,x.lastChild.textContent]));}\ntry{\ndraft={review:r};reviewFields();let a=facts();\nassert(a[en.evmMethod]===r.evm_method);assert(a[en.evmArguments]===r.evm_arguments);assert(a[en.evmAddress]==='0x'+r.evm_address);assert(a[en.evmDebit]==='7');assert(!document.querySelector('tag'));\nassert(a[en.evmReviewCaution]===en.evmDecoded);\ndelete r.evm_method;delete r.evm_arguments;reviewFields();a=facts();assert(a[en.evmReviewCaution]===en.evmOpaque);assert(a[en.evmInput]===r.evm_input);assert(!(en.evmMethod in a));\nlang='fr';reviewFields();a=facts();assert(a[fr.evmReviewCaution]===fr.evmOpaque);assert(a[fr.evmDebit]==='7');\ndraft={review:{operation:'transfer',actor:'DISPOSABLE',amount:'2',fee:'7',total:'9',chain_id:'fixture',tip:'tip',approval:'approval'}};reviewFields();assert(!(fr.evmReviewCaution in facts()));assert(facts().total==='9');\nget('result').textContent='BROWSER CHECK PASS '+n+'/13';\n}catch(e){get('result').textContent='BROWSER CHECK FAIL '+e.message;}\n"

def main():
    source = SOURCE.read_text()
    translations_start = source.index("Object.assign(en, {evmAction:")
    translations_end = source.index("en.reviewQueued =", translations_start)
    start = source.index("function reviewFields() {")
    end = source.index("\nfunction openReview(", start)
    html = '<!doctype html><meta charset="utf-8"><dl id="review-facts"></dl><pre id="result">NOT RUN</pre><script>' + PRELUDE + source[translations_start:translations_end] + source[start:end] + CHECKS + '</script>'
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.set_content(html)
        observed = page.locator("#result").inner_text()
        assert not errors, errors
        assert observed == "BROWSER CHECK PASS 13/13", observed
        print(observed)
        browser.close()

if __name__ == "__main__":
    main()
