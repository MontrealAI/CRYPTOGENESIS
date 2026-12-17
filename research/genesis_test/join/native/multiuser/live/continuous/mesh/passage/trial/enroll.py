"""Create an actual private TEST wallet at height one and save an encrypted backup before claiming."""
from local import *

async def enroll(run,fronts,chromium):
    async with start(run,fronts,fronts/'web',chromium,False) as (f,b):
        p=await b.new_page()
        observe(p)
        try:
            await p.goto(f.url('en'))
            if not (run/'backup.json').exists():
                await p.click('#create')
                await p.wait_for_selector('#get:enabled')
                await p.locator('#recovery summary').click()
                password=secrets.token_urlsafe(27)
                (run/'pass').write_text(password)
                await p.fill('#savePass',password)
                async with p.expect_download() as expected:
                    await p.click('#backup')
                await (await expected.value).save_as(run/'backup.json')
            else:
                await p.click('#restore')
                await p.set_input_files('#file',run/'backup.json')
                await p.fill('#pass',(run/'pass').read_text())
                await p.click('#importNow')
            await p.wait_for_selector('#get:enabled')
            print('encrypted backup ready',await p.text_content('#origin'),flush=True)
            async with p.expect_response(lambda r:'/submit/' in r.url) as ack:
                await p.click('#get')
            assert (await ack.value).status==200
            print('one grant request submitted')
        finally:
            print(await p.text_content('#status'),flush=True)

if __name__=='__main__':
    os.umask(0o077)
    asyncio.run(enroll(*map(Path,sys.argv[1:])))
