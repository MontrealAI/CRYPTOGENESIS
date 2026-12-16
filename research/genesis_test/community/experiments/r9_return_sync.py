"""Local only. Compare unmodified r9 full reads with an experimental browser cache.

No installation or field credit. Cache Storage holds untrusted public pages only.
Wallet verification still covers every signature from genesis at each check.
Run this script from outside the tree. Put the community directory from
Wallet a24e644e01b0eb3cf062651b919af52cfe4346a4 on PYTHONPATH and use
its test_long_history.py prerequisites. Pass the r9 app.js and --chromium
PATH. Do not use another release. Both simulated witness keys and replay
are local. The browser does not choose its own trust anchor. The runner
retains the signed checkpoint before serving and authenticates it separately.
Content-Length counts exclude response headers and transport costs.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile

from playwright.sync_api import sync_playwright
from cryptogenesis import codec, history, submission, wallet
from test_edge import check, servers
from test_intake import exercise
from test_long_history import fill

# Inject only in the disposable experimental browser. The control loads the same
# installed JS without any injection. A cache miss always requires the real edge.
CACHE = r"""(() => {
  const original = window.fetch.bind(window)
  const name = 'test-only-' + '__PIN__'
  window.localHits = 0
  window.fetch = async (url, options) => {
    const u = new URL(url, location.href)
    const page = /^\/bodies\/([1-9][0-9]*)\/4$/.exec(u.pathname)
    if (!page || u.search !== '?certified=1' || (options.method || 'GET') !== 'GET')
      return original(url,options)
    const key = location.origin + '/public-prefix' + u.pathname
    let cache
    try {
      cache = await caches.open(name)
      const end = Number(page[1])
      if (end <= Number(sessionStorage.getItem('testedFloor'))) {
        const data = await cache.match(key)
        if (data) {
          window.localHits++
          return data
        }
      }
    } catch {}
    const res = await original(url,options)
    if (cache && res.ok) {
      try { await cache.put(key,res.clone()) } catch {}
    }
    return res
  }
})()"""

def compare(srv,feed,chromium,pin):
    local, _, site, primary, pins, *_ = srv
    _, alternate, _ = local.other
    def cp(h):
        return wallet.read_json(feed/f'{h}.json')
    def publish(h):
        wallet.write_json(feed/'head.json',cp(h),replace=True)
        # Each worker refreshes in its ordinary serialized request path.
        # Never invoke refresh concurrently from the test thread.
    def tx(h):
        return submission.transaction_id(wallet.read_json(feed/f'block-{h}.json')['body']['transactions'][0])
    check(sha256(codec.canonical(cp(644))).hexdigest()==pin,'wrong separate checkpoint pin')
    profile=wallet.read_json(feed/'profile.json')
    statement,_=history.authenticate(profile['witness_policy'],profile['witness_pin'],
        cp(644),at_unix=cp(644)['statement']['issued_at'],minimum_height=644)
    check(statement['height']==644 and statement['chain_id']==profile['chain_id'],'wrong floor')
    check(wallet.read_json(feed/'head.json')==cp(644),'start from the retained floor')
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=chromium,args=[
            '--ignore-certificate-errors-spki-list='+','.join(pins)])
        experiment=browser.new_page()
        control=browser.new_page()
        experiment.add_init_script(script=CACHE.replace('__PIN__',pin))
        clients=(experiment,control)
        requests={p:[] for p in clients}
        for p in clients:
            p.add_init_script(script="""new MutationObserver(() => {
              if (!window.receiptTime && document.querySelector('#receipt')?.hidden === false &&
                  document.querySelector('#state')?.dataset.kind === 'verified')
                window.receiptTime=performance.now()
            }).observe(document,{attributes:true,subtree:true})""")
            p.set_default_timeout(360000)
            def record(res,p=p):
                if res.url.startswith((primary+'/',alternate+'/')):
                    requests[p].append((res.url,res.status,int(res.headers.get('content-length',0))))
            p.on('response',record)
        def block_a(route):
            route.abort()
        def open_pair(h,proof,backup,advance=None):
            for p in clients:
                p.goto('about:blank')
                p.unroute(primary+'/**')
                if (p==experiment)==backup:
                    p.route(primary+'/**',block_a)
                requests[p].clear()
                p.goto(site+('/fr.html#' if p==experiment else '/index.html#')+tx(proof))
            # Change the actual signed tip after both readers have selected
            # their target. Neither may claim the next tip before verifying it.
            if advance:
                for p in clients:
                    p.wait_for_function("() => document.querySelector('#state').textContent.includes(' / '+"
                                        +str(h)+")")
                publish(advance)
            for p in clients:
                p.wait_for_function("""() => !document.querySelector('#receipt').hidden ||
                    document.querySelector('#state').dataset.kind==='error'""")
                check(p.is_visible('#receipt'),(p.inner_text('#state'),requests[p][-1:]))
                elapsed=p.evaluate("window.receiptTime")
                saved=p.evaluate("""() => JSON.parse(localStorage.getItem(
                    Object.keys(localStorage).find(k=>k.startsWith('sovereign-test:head:')))).bundle""")
                check(saved==cp(h) and tx(proof) in p.text_content('#block') and
                      str(h) in p.inner_text('#progress'),'full replay diverged or overclaimed')
                api=alternate if (p==experiment)==backup else primary
                floor=p.evaluate("Number(sessionStorage.getItem('testedFloor'))") if p==experiment else 0
                pages=[(u,s,b) for u,s,b in requests[p] if '/bodies/' in u]
                expected=[(api+f'/bodies/{i}/4?certified=1',200) for i in range(floor+4,h+1,4)]
                check([(u,s) for u,s,b in pages]==expected,'gap, retry, or wrong path')
                hits=p.evaluate("window.localHits || 0")
                check(hits==floor//4,'cache accounting')
                print(json.dumps(dict(height=h,proof=proof,arm='cache' if p==experiment else 'full',
                    gateway='B' if api==alternate else 'A',network_pages=len(pages),local_pages=hits,
                    body_bytes=sum(b for u,s,b in pages),api_bytes=sum(b for u,s,b in requests[p]),
                    observed_ms=round(elapsed))),flush=True)
            # Promote only once both readers and the retained signed input agree.
            experiment.evaluate("h=>sessionStorage.setItem('testedFloor',String(h))",h)
        open_pair(644,1,False)
        for p in clients:
            p.context.set_offline(True)
            p.wait_for_selector('#receipt',state='hidden')
            p.context.set_offline(False)
        publish(648)
        open_pair(648,1,True,advance=652)
        open_pair(652,652,False)
        # Freshly signed but older head must fail against the retained floor.
        stale=[]
        def older(route):
            stale.append(route.request.url)
            route.fulfill(body=codec.canonical(cp(644)),content_type='application/json',
                          headers={'Access-Control-Allow-Origin':site})
        experiment.route('**/head',older)
        experiment.goto('about:blank')
        experiment.goto(site+'/fr.html#'+tx(1))
        experiment.wait_for_function("() => document.querySelector('#state').dataset.kind==='error'")
        check(stale==[primary+'/head'] and not experiment.is_visible('#receipt'),'rollback test')
        experiment.unroute('**/head')
        # A changed cached parent is never authoritative, even with a fresh head.
        experiment.evaluate("""async () => {
            const c=await caches.open((await caches.keys())[0])
            const k=location.origin+'/public-prefix/bodies/4/4'
            const page=await (await c.match(k)).json()
            page[0].body.parent_hash=page[1].body.parent_hash
            await c.put(k,new Response(JSON.stringify(page)))
        }""")
        requests[experiment].clear()
        experiment.reload()
        experiment.wait_for_function("() => document.querySelector('#state').dataset.kind==='error'")
        check(not experiment.is_visible('#receipt') and experiment.evaluate('window.localHits')==1
              and (primary+'/head',200) in [(u,s) for u,s,_ in requests[experiment]],'corrupt cache test')
        print('PASS disconnected state, reconnect, A-B-A, moving signed tip, stale head and corrupt prefix refusal')
        browser.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('js',type=Path)
    parser.add_argument('--chromium',required=True)
    a=parser.parse_args()
    import edge, worker
    for file,expected in (
        (a.js,'7ece55802f873e3b46cc4e396aed556fd8eeba790136175ca56a15df4947c964'),
        (Path(worker.__file__),'a7f2e254a547a747f8be120fc488edc1a2cf41a7ed5fe90b9a17d081b4dc0002'),
        (Path(edge.__file__),'bcf7fadfb44f4a719294a2fb88582bf9c2f1eed8001e5f1138e83308a05a5e68')):
        check(sha256(file.read_bytes()).hexdigest()==expected,'requires matched r9 inputs')
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as path:
        d=Path(path)
        (d/'generation').mkdir()
        exercise(d/'generation',a.js,fill)
        feed=d/'generation/feed'
        pin=sha256(codec.canonical(wallet.read_json(feed/'644.json'))).hexdigest()
        print('retained floor',pin,flush=True)
        wallet.write_json(feed/'head.json',wallet.read_json(feed/'644.json'),replace=True)
        with servers(d,feed,a.js,'a'*64,other_feed=feed) as srv:
            compare(srv,feed,a.chromium,pin)
