"""Cold, interrupted, returning and conflicting TEST histories in actual workers."""
from kit import *
import asyncio,os,tempfile
from aiohttp import web as http
from playwright.async_api import async_playwright
from history_fixture import put


async def serve(app):
    runner=http.AppRunner(app)
    await runner.setup()
    site=http.TCPSite(runner,'127.0.0.1',0)
    await site.start()
    return runner,'http://127.0.0.1:'+str(runner.addresses[0][1])


async def launch(p,engine):
    if engine=='webkit':
        return await p.webkit.launch()
    return await p.chromium.launch(executable_path=os.environ['CHROMIUM'],args=['--no-sandbox','--disable-dev-shm-usage'])


async def test(folder,kit,engine):
    index=json.loads((folder/'index.json').read_text())
    assert len(index)>=96, "Wait for both replacements and final history"
    blocks=folder/'blocks'
    app=http.Application()
    manifest=json.loads((blocks/index[-1]['cid']).read_text())
    bad=dict(manifest,receipts=manifest['receipts'][:])
    bad['receipts'][0]=manifest['receipts'][1]
    wrong=put(blocks,bad)
    deny=set()
    async def get(req):
        cid=req.match_info['cid']
        if cid in deny:
            raise http.HTTPServiceUnavailable()
        return http.FileResponse(blocks/cid)
    app.router.add_get('/ipfs/{cid:bafkrei[a-z2-7]+}',get)
    app.router.add_static('/',kit)
    runner,url=await serve(app)
    results=dict(engine=engine,pins=index[0],blocks=len(index),root=index[-1]['cid'])
    async with async_playwright() as p:
        browser=await launch(p,engine)
        results['version']=browser.version
        async def fresh():
            page=await browser.new_page()
            await page.goto(url+'/runtime.js')
            for js in ['runtime','network','mesh','stream']:
                await page.add_script_tag(url=url+'/'+js+'.js')
            await page.evaluate('cfg=>{window.cfg=cfg;window.actor=role();window.state=cursor()}',dict(pins=index[0],providers=[url]))
            return page
        async def read(page,k,prior=None,cid=None):
            row=index[k-1]
            result=await page.evaluate("""async ([cid,prior,selected])=>{
             try{
              const v=await streamTo(actor,state,cfg,cid,{prior,selected})
              return {...v,metrics:state}
             }catch(e){return {error:String(e),metrics:state}}
            }""",[cid or row['cid'],prior,index[4]['id']])
            print(engine,k,result.get('error','OK'),result['metrics'],flush=True)
            if 'error' not in result:
                assert all(row[f]==result[f] for f in ['height','head','tip','nonce','balance'])
                assert result['found']['settlement']==index[4]['settlement'] and result['seen']==k
            return result
        page=await fresh()
        deny.add(manifest['checkpoints'][46])
        cut=results['cut']=await read(page,64)
        assert cut.get('error')=='Error: Provider failed' and cut['metrics']['height']==46
        deny.clear()
        mid=results['resumed']=await read(page,64)
        prior={f:mid[f] for f in ['height','head','tip','address','balance','nonce']}
        end=results['extended']=await read(page,len(index),prior)
        assert end['metrics']['requests']-mid['metrics']['requests']==1+3*(len(index)-64)
        assert end['validators']!=mid['validators']
        assert (await read(page,64))['error']=='Error: Manifest or rollback'
        assert (await read(page,len(index),cid=wrong))['error']=='Error: Certified prefix conflict'
        await page.close()
        page=await fresh()
        assert 'Settlement mismatch' in (await read(page,len(index),cid=wrong))['error']
        await page.close()
        page=await fresh()
        cold=results['cold']=await read(page,len(index),prior)
        assert cold['found']==end['found'] and cold['tip']==end['tip']
        results['refused']=['rollback','different prefix','wrong receipt with valid raw CID']
        for item in (mid,end,cold):
            item.pop('activity')
            item.pop('accounts')
        await browser.close()
    await runner.cleanup()
    return results


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        bundle=build(tmp)
        results=asyncio.run(test(Path(sys.argv[1]),Path(tmp),sys.argv[2]))
        results['bundle']=hashlib.sha256(json.dumps(bundle,sort_keys=True).encode()).hexdigest()
        Path(sys.argv[3]).write_text(json.dumps(results,indent=2)+'\n')
