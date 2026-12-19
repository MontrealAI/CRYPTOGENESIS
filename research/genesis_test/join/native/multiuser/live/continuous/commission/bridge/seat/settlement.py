"""Native TEST visitor. The packaged controller alone operates the signers."""
import asyncio,json
from edge import require
import port

async def payments(post,feed,pair,spool):
    keys=port.fresh()
    public=port.policy(keys)
    actor='guest-'+port.digest(public)[:20]

    async def send(packet,lose=False):
        status,data=await post('turn')
        require(status==200,'Turn refused')
        token=json.loads(data)['turn']
        response=await post('submit',headers={'X-TEST-Turn':token},json=packet)
        if lose:
            del response
            print('ACK discarded',packet['id'])
            return
        require(response[0]==200,'Submission refused')
        return json.loads(response[1])

    async def advance(grant=False,lose=False):
        chain=pair.b.chain
        h=chain.height
        if grant:
            body=chain.transaction('sponsor_account','sponsor',dict(account=actor,policy=public,amount=100))
            proof=port.wallet.sign_message(port.c,keys,port.ledger.proof_message(body))
            packet=dict(key='request',item=dict(public=public,body=body,proof=proof),id=port.digest(body))
        else:
            body=chain.transaction('transfer',actor,dict(to='bob',amount=1))
            item=port.ledger.envelope(body,port.wallet.sign_message(port.c,keys,port.ledger.tx_message(body)))
            packet=dict(key='intent',item=item,id=port.transaction_id(item))
        ident=packet['id']
        print('SIGNED',h+1,ident)
        ack=await send(packet,lose)
        require(lose or ack.get('queued')==ident,'Uncertain outcome')
        async with asyncio.timeout(240):
            while len(feed()['entries'])==h or feed()['pending'] or any((spool/'in').iterdir()):
                require(not feed()['closed'],'Publisher stopped')
                await asyncio.sleep(.4)
        pair.update()
        require(pair.a.chain.height==pair.b.chain.height==h+1,'Unexpected height')
        if not grant:
            require(pair.b.lookup(ident)[0]==h+1,'Unverified payment')
        print('SETTLED',h+1,feed()['entries'][-1]['cid'])
        return packet

    await advance(grant=True)
    first=await advance(lose=True)

    async def returned():
        ident=first['id']
        require(pair.b.lookup(ident)[0]==3 and sum(r['ids'].count(ident) for r in feed()['entries'])==1,
                'Original not reconciled')
        # A deliberate duplicate under test after lookup. Never replace a missing ID.
        require((await send(first)).get('known')==ident and not any((spool/'in').iterdir()),
                'Duplicate not recognized')
        print('RETRY known',ident)
        await advance()
        account=pair.a.chain.state['accounts'][actor]
        require(account['balance']==80 and account['nonce']==2 and
                sum(r['ids'].count(ident) for r in feed()['entries'])==1,'Double settlement')
    return returned
