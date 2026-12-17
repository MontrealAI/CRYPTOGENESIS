"""Participant TEST only. Drive the shipped browser controls with isolated local wallets."""
import asyncio
import json
import os
from pathlib import Path
import sys
from contextlib import asynccontextmanager
from playwright.async_api import async_playwright

ORIGIN='https://localhost:8765'
ROLES=('sponsor','worker','reviewer','arbiter')
JOB='fee-audit'
SPEC='Count grants and sum their TEST value and fees through block 5.'
EVIDENCE='Four grants of 100 TEST each. Total 400 TEST. Grant fees 56 TEST.'
VERDICT='All four receipts match the grant sum and fee total.'


class Trial:
    def __init__(self,home,chrome,room,driver):
        self.home=home
        self.chrome=chrome
        self.url=ORIGIN+'/wallet.html'
        self.room=room
        self.driver=driver

    @asynccontextmanager
    async def wallet(self,role,create=False):
        index=ROLES.index(role)
        profile=self.home/role
        if create:
            profile.mkdir(mode=0o700)
        if not profile.is_dir():
            raise ValueError('Existing TEST profile required')
        ctx=await self.driver.chromium.launch_persistent_context(profile,
            executable_path=self.chrome,env={**os.environ,'HOME':str(self.home)},
            args=['--disable-gpu','--disk-cache-size=1048576','--js-flags=--optimize-for-size --no-wasm-tier-up'],
            viewport={'width':390 if index%2 else 1250,'height':844})
        try:
            p=ctx.pages[0]
            p.set_default_timeout(125000)
            lang='fr' if index%2 else 'en'
            await p.goto(self.url+'?'+lang+'#'+self.room)
            if create:
                await p.locator('#create').click()
                await p.locator('#get').click()
            await p.wait_for_function("!document.querySelector('#pay').disabled")
            who=await p.locator('#account').text_content()
            record=self.home/(role+'.address')
            if create:
                assert who.startswith('guest-') and await p.locator('#balance').text_content()=='100'
                with record.open('x') as f:
                    f.write(who)
            assert who==record.read_text()
            print(role,lang,await p.locator('#origin').inner_text(),await p.locator('#balance').inner_text(),flush=True)
            yield p
        finally:
            await ctx.close()

    async def enroll(self,roles):
        for role in roles:
            async with self.wallet(role,True):
                pass


    async def execute(self,action):
        if action=='complete':
            for step in ('job_submit','job_review','job_accept','job_settle'):
                await self.execute(step)
            return
        def address(role):
            return (self.home/(role+'.address')).read_text()
        params={
            'job_commission':('sponsor',6,dict(worker=address('worker'),reviewer=address('reviewer'),
                                    arbiter=address('arbiter'),amount=40,spec=SPEC,expires=35)),
            'job_submit':('worker',8,dict(evidence=EVIDENCE)),
            'job_review':('reviewer',9,dict(verdict=VERDICT,approve=True)),
            'job_accept':('sponsor',10,{}),
            'job_settle':('worker',11,{})}
        role,h,values=params[action]
        async with self.wallet(role) as p:
            assert (await p.locator('#origin').inner_text()).endswith('#'+str(h-1))
            if action=='job_submit':
                # A participant can inspect the sponsor grant in My wallet.
                await p.locator('#events button.row').last.click()
                await p.click('#check')
                await p.locator('#proof #link').wait_for(state='visible')
                assert await p.locator('#sum').text_content()=='100 TEST'
                assert 'Bloc 3 ' in await p.locator('#cert').text_content()
                print('Verified grant in French',await p.locator('#cert').text_content(),flush=True)
            await p.select_option('#action',action)
            await p.fill('#job-job',JOB)
            for k,v in values.items():
                if v is True:
                    await p.check('#job-'+k)
                else:
                    await p.fill('#job-'+k,str(v))
            await p.click('#previewJob')
            await p.wait_for_function("!document.querySelector('#previewJob').disabled")
            if not await p.locator('#signJob').is_visible():
                raise ValueError('Preview failed '+await p.locator('#status').inner_text())
            reviewed=await p.locator('#review').text_content()
            assert not any(s in reviewed for s in (SPEC,EVIDENCE,VERDICT))
            quote=json.loads(reviewed.split('\n',1)[1])
            assert quote['body']['payload']['action']==action
            assert quote['body']['payload']['input']['job']==JOB
            print(action,'fee',quote['body']['payload']['fee'],flush=True)
            async with p.expect_response(lambda r: '/submit/' in r.url) as event:
                await p.click('#signJob')
            response=await event.value
            assert response.status==200
            tx=(await response.json())['queued']
            await p.wait_for_function("id=>document.querySelector('#pendingid').textContent.includes(id)",arg=tx)
            print('Pending',tx,flush=True)
            await p.wait_for_function("id=>document.querySelector('#ref').textContent.startsWith(id)&&!document.querySelector('#refresh').disabled",arg=tx)
            await p.click('#check')
            await p.locator('#proof #link').wait_for(state='visible')
            assert (await p.locator('#ref').text_content()).startswith(tx)
            print('Verified',await p.locator('#cert').inner_text(),await p.locator('#balance').inner_text(),flush=True)
            if action=='job_settle':
                retry=await p.evaluate("""async body=>{
                    const r=await fetch('/submit/'+location.hash.slice(1),{method:'POST',
                      headers:{'Content-Type':'application/json'},body})
                    return [r.status,await r.json()]
                }""",response.request.post_data)
                assert retry==[200,{'known':tx}]
                await p.click('#refresh')
                await p.wait_for_function("!document.querySelector('#refresh').disabled")
                assert (await p.locator('#origin').inner_text()).endswith('#11')
                print('Identical settlement retry known',tx,flush=True)


async def main(home,chrome,room,action,*roles):
    if not __debug__:
        raise ValueError('Assertions required')
    async with async_playwright() as driver:
        trial=Trial(Path(home).resolve(),chrome,room,driver)
        if action=='enroll':
            await trial.enroll(roles or ROLES)
        else:
            await trial.execute(action)


if __name__=='__main__':
    asyncio.run(main(*sys.argv[1:]))
