"""Two distinct service processes with a fresh, isolated browser wallet each time."""
import asyncio
from contextlib import asynccontextmanager
import json
import secrets
import sys
from pathlib import Path
from playwright.async_api import async_playwright

from drill import HERE, client
from intake import request_id
from service import authenticate, raw, rebuild, require, write


async def submit(folder, kind, item):
    key=request_id(kind,item)
    request=dict(id=key,key=kind,item=item)
    require(not (folder/'inbox').exists(),'Pending request')
    write(folder/'inbox',raw(request))
    async with asyncio.timeout(240):
        while (folder/'inbox').exists():
            await asyncio.sleep(.5)
    result=json.loads((folder/'response').read_bytes())
    require(result['id']==key and result['status']=='verified','No verified result')
    return result


@asynccontextmanager
async def restarted(kit, folder, browser):
    proc=await asyncio.create_subprocess_exec(sys.executable,'-u',str(HERE/'service.py'),
             'resume',kit,folder,browser, stdout=asyncio.subprocess.PIPE)
    try:
        async with asyncio.timeout(300):
            while True:
                line=await proc.stdout.readline()
                require(line,'Failed to restart')
                print(line.decode().strip(),flush=True)
                if line.startswith(b'Renewed '):
                    break
        yield
    finally:
        if proc.returncode is None:
            proc.terminate()
        tail,_=await asyncio.wait_for(proc.communicate(),300)
        print(tail.decode().strip(),flush=True)
        require(proc.returncode==0,'No clean shutdown')


async def run(kit, folder, browser):
    state=authenticate(folder)
    require(rebuild(state['saved'])[1]['height']==6,'Use only the six-block private fixture')
    identity=state['identity']
    url=f"http://127.0.0.1:{identity['port']}/lab.html"
    pins=identity['pins']
    password=secrets.token_hex(24)
    async with async_playwright() as p:
        for restore in (False,True):
            async with restarted(kit,folder,browser):
                b=await p.chromium.launch(executable_path=browser)
                try:
                    holder=await client(b,url)
                    inputs=dict(anchor=pins,holder=True)
                    if restore:
                        inputs.update(backup=backup,passphrase=password,selected=first['tx'])
                    start=await holder.evaluate('openClient',inputs)
                    if not restore:
                        grant=await submit(folder,'request',await holder.evaluate("w('grant')"))
                        approved=await holder.evaluate('observe()')
                        require(approved['holder']['balance']==100 and approved['height']==7,'Grant')
                        print('Grant',grant,flush=True)
                    else:
                        require(start['holder']==verified['holder'] and start['proof']==verified['last'],'Wallet continuity')
                        require(await submit(folder,'intent',original)==first,'Changed duplicate receipt')
                        require(not (await holder.evaluate('observe()'))['added'],'Duplicate effect')
                        print('Restored old receipt and recognized identical retry',first['tx'],flush=True)
                    payment=await holder.evaluate("n=>w('send','bob',n)",5 if restore else 7)
                    result=await submit(folder,'intent',payment)
                    current=await holder.evaluate('observe()')
                    expected=70 if restore else 84
                    require(current['holder']['balance']==expected and current['added']==[result['tx']],'Balance')
                    print('Payment',result,expected,flush=True)
                    if not restore:
                        verified,original,first=current,payment,result
                        backup=await holder.evaluate('v=>exportHolder(...v)',[pins,result['tx'],password])
                finally:
                    await b.close()
            after=authenticate(folder)
            require(after['identity']==identity,'Changed origin')
            require(rebuild(after['saved'])[1]['height']==(9 if restore else 8),'Wrong history')


if __name__=='__main__':
    asyncio.run(run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]))
