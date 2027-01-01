"""Open both offline languages at phone and desktop widths. Run from the kit."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import os,json,sys,subprocess,shutil
root=Path(__file__).resolve().parent.parent
prefix=root.joinpath('Millennium-12.html').as_uri()
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.getenv('CHROMIUM',shutil.which('chromium')),args=['--no-sandbox','--disable-dev-shm-usage'])
 for width,h in [(1440,900),(390,844),(320,710)]:
  page=b.new_page(viewport={'width':width,'height':h},reduced_motion='reduce',offline=True)
  errs=[]
  page.on('pageerror',lambda e:errs.append(str(e)))
  page.on('request',lambda req:errs.append(req.url) if req.url.startswith('http') else None)
  page.goto(prefix,timeout=90000)
  page.wait_for_function("document.querySelector('#status').hidden",timeout=90000)
  page.evaluate('document.fonts.ready')
  for lang in ['en','fr']:
   if lang=='fr':page.locator('#lang').focus();page.keyboard.press('Enter')
   assert page.locator('html').get_attribute('lang').startswith(lang)
   page.evaluate('window.scrollTo(0,0)');page.screenshot(path=f'/tmp/new-mill-{width}-{lang}.png')
   page.evaluate('document.querySelector(".panel").scrollIntoView()')
   page.screenshot(path=f'/tmp/new-charts-{width}-{lang}.png')
   print(width,lang,page.locator('#readout').inner_text(),page.evaluate('document.documentElement.scrollWidth'),errs,flush=True)
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),page.evaluate('[...document.querySelectorAll("body *")].filter(e=>e.getBoundingClientRect().right>innerWidth).map(e=>[e.tagName,e.id,e.className,e.getBoundingClientRect().right]).slice(0,6)')
   assert page.evaluate('document.querySelectorAll("select:not(label select),input:not([aria-label],label input)").length===0')
   page.locator('#scrub').focus();page.keyboard.press('ArrowRight');assert page.evaluate('t===48')
   page.locator('#year').fill('3026');page.locator('#year').press('Tab');page.select_option('#month','11')
   assert page.evaluate('t===11999')
   page.select_option('#scenario','loss');page.select_option('#metric','onchain')
   assert page.inner_text('#readout')=='0'
   page.select_option('#scenario','fast');page.select_option('#metric','net')
   page.select_option('#base','1');page.select_option('#light','-2')
   assert page.evaluate('document.querySelector("#ratio").textContent.includes("%")')
   page.locator('#loss').click();assert page.evaluate('t===3126 && key==="loss" && compare==="fast" && dataset.fast.onchain[t]>0')
   page.locator('#wire-go').click()
   assert page.evaluate('t===107&&key==="monthly"&&compare==="fast"&&dataset.monthly.onchain[t]===0&&dataset.fast.onchain[t]>0')
   assert page.evaluate('dataset.monthly.q[t]===77 && dataset.monthly.cum[11999]===5731469820543 && dataset.persistent.cum[11999]===132282029909')
   page.locator('#study-title').evaluate("el=>el.parentNode.scrollIntoView()")
   page.screenshot(path=f'/tmp/bytes-{width}-{lang}.png')
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
   assert page.evaluate('''()=>{for(let d of Object.values(dataset))for(let i=0;i<12000;i++){
    if(d.net[i]!==d.collections[i]-d.capex[i]-d.opex[i] || d.cum[i]!==d.net[i]+(d.cum[i-1]||0)||d.onchain[i]>d.accepted[i])return false
    } return Object.keys(names).every(k=>Object.values(dataset).every(d=>d[k]?.length===12000))}''')
   page.evaluate('key="fast";compare="slow";span=120;t=47;metric="accepted";translate()')
  if width==1440:
   print(page.evaluate('''()=>{for(const k in names){metric=k;move(4160);if($("readout").textContent.trim()!==[fmt(dataset[key][k][t]),unit(k)].join(" ").trim())throw Error(k)}
     for(const k in naming){key=k;span=12000;move(11999);if(Number($("scrub").value)!==11999)throw Error(k)}
     return [Object.keys(names).length,Object.keys(naming).length]}'''))
  assert not errs,errs
  page.close()
 b.close()
