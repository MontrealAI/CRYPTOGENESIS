"""Signed native visitors through the same loopback TLS listener as Chromium."""
import asyncio
import ssl
import aiohttp
from edge import require, ORIGINS
import port


async def exercise(run, room, pair, rows, meter):
    tls=ssl.create_default_context(cafile=str(run/'server.pem'))
    origin=ORIGINS[0]
    async with aiohttp.ClientSession(headers={'Origin':origin},
            connector=aiohttp.TCPConnector(ssl=tls),timeout=aiohttp.ClientTimeout(total=60)) as client:
        async def post(path, *, lose=False, **options):
            async with client.post(origin+'/'+path+'/'+room,allow_redirects=False,**options) as r:
                if lose:
                    # Simulate acknowledgement loss before the client inspects the result.
                    r.close()
                    return None,None
                print('TLS',path,r.status)
                return r.status,await r.read()

        async def submit(keys,grant=False,deny=False):
            import json
            chain=pair.b.chain
            h=chain.height
            public=port.policy(keys)
            actor='guest-'+port.digest(public)[:20]
            if grant:
                body=chain.transaction('sponsor_account','sponsor',dict(account=actor,policy=public,amount=100))
                item=dict(public=public,body=body,proof=port.wallet.sign_message(port.c,keys,port.ledger.proof_message(body)))
                key='request'
                ident=port.digest(body)
            else:
                body=chain.transaction('transfer',actor,dict(to='bob',amount=1))
                item=port.ledger.envelope(body,port.wallet.sign_message(port.c,keys,port.ledger.tx_message(body)))
                key='intent'
                ident=port.transaction_id(item)
            code,data=await post('turn')
            require(code==200,'Reservation refused')
            headers={'X-TEST-Turn':json.loads(data)['turn']}
            print('SIGNED',h+1,key,ident)
            code,data=await post('submit',lose=(h==32),headers=headers,json=dict(key=key,item=item,id=ident))
            if deny:
                require(code==403 and len(rows())==h,'Unexpected grant admission')
                await post('turn',headers=headers)
                return
            if h!=32:
                require(code in (200,202) and json.loads(data).get('queued')==ident,'Uncertain admission')
            async with asyncio.timeout(180):
                while len(rows())==h or any((run/'spool/in').iterdir()):
                    await asyncio.sleep(.25)
            pair.update()
            require(pair.a.chain.height==pair.b.chain.height==h+1,'Replica mismatch')
            if not grant:
                require(pair.b.lookup(ident)[0]==h+1,'Payment mismatch')
            if h==32:
                require(sum(row['ids'].count(ident) for row in rows())==1,'Duplicate settlement')
                print('ACK DISCARDED, RECONCILED BY ID',ident)
            print('SETTLED',h+1,meter.inspect())
        for count in (9,9,7):
            keys=port.fresh()
            await submit(keys,grant=True)
            if count==7:
                require(meter.inspect()['available']==0,'Grant cap')
                await submit(port.fresh(),grant=True,deny=True)
            for _ in range(count):
                await submit(keys)
