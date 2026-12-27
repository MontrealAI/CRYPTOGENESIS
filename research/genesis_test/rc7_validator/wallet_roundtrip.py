"""Full disposable TEST wallet ↔ four local peers. No input credentials or remote destinations."""
from base64 import b64encode
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path
import sys, time, secrets, tempfile, json
from threading import Thread

def run(home):
    from cryptogenesis import wallet, wallet_sdk, wallet_app, history_renewal, archive, backup, codec
    from qualification.live_admission_campaign import LiveNetwork
    from qualification.live_admission import submit
    from rehearsal import create, Witness, SEATS, pay
    from node import need
    initial, keys = create()
    witness = Witness(home, initial)
    phrase = secrets.token_hex(32)
    secret = backup._seal(codec.canonical(wallet.wallet_document(keys.pop("founder"))),phrase)
    vault=wallet_sdk.Vault(home/"vault",initial.crypto)
    vault.restore("owner",secret,phrase)
    delivered=[]
    class LocalIntake:
        def __init__(self,n,seat,drop):
            self.net,self.seat,self.drop=n,seat,drop
        def submit(self,envelope):
            identity=wallet_sdk.transaction_id(envelope)
            accepted=submit(self.net.root/self.seat,envelope,standard=True,governed=True)
            need(accepted.get("accepted") and not accepted["duplicate"],"native intake")
            delivered.append((identity,self.seat))
            if self.drop: raise OSError("disposable lost ACK")
            return {"state":"pending"}
        def receipt(self,identity):
            return {"state":"unknown"}
    @contextmanager
    def desktop(adapter):
        hist=wallet_app.WalletHistory(initial.genesis,home/"seals",home/"trust",initial.chain_id)
        opened=wallet_sdk.Vault(home/"vault",initial.crypto)
        app=wallet_app.WalletApplication(hist,opened,adapter)
        with wallet_app.WalletServer(app) as server:
            def post(route,data,expected=200):
                conn=HTTPConnection("127.0.0.1",server.server_port,timeout=20)
                try:
                    conn.request("POST","/api/"+route,codec.canonical(data),
                        headers={"Origin":server.origin,"Content-Type":"application/json","Authorization":"Bearer "+server.token})
                    response=conn.getresponse()
                    raw=response.read()
                    need(response.status==expected,route+" · HTTP "+str(response.status))
                    return json.loads(raw)
                finally: conn.close()
            thread=Thread(target=server.serve_forever)
            thread.start()
            try: yield post
            finally:
                server.shutdown()
                thread.join()
                hist.history.close()
    def approve(post,amount):
        plan=post("prepare",dict(operation="transfer",actor="founder",input=dict(
            to=wallet_sdk.address(initial.chain_id,"ecosystem"),amount=str(amount))))
        review=plan["review"]
        need(review["recipient"]=="ecosystem" and review["amount"]==str(amount) and review["fee"]=="9"
             and review["chain_id"]==initial.chain_id,"disposable payment intent")
        args=dict(request=plan["request"],approval=review["approval"])
        part=post("sign",dict(**args,credentials=[dict(vault="owner",purpose="authorize",
             password=b64encode(phrase.encode()).decode())]))
        return post("assemble",dict(**args,fragments=[part["fragments"]]))
    def sync():
        h=n.ledger.height
        witness.attest(n.ledger)
        wallet.write_json(home/"seals"/f"{h:08d}.json",n.seals[-1])
        a=home/f"{h}.jsonl"
        archive.write_archive(a,initial.genesis,[s["native_block"] for s in n.seals],crypto=initial.crypto)
        if h==1:
            history_renewal.bootstrap(home/"trust",a,witness.policy,witness.pin,witness.bundle,at_unix=int(time.time()),minimum_height=h)
        else:
            history_renewal.advance(home/"trust",a,witness.bundle,at_unix=int(time.time()),minimum_height=h)
    with LiveNetwork(home/"fleet",initial,{s:keys[s] for s in SEATS},tls=True,governed=True) as n:
        n.start(SEATS)
        from types import SimpleNamespace
        first=pay(SimpleNamespace(chain=initial),vault,phrase,1)
        need(submit(n.root/SEATS[0],first["envelope"],standard=True,governed=True)["accepted"],"seed")
        n.collect(1,SEATS)
        sync()
        old={s:n.stop(s) for s in SEATS}
        need(not n.members,"full stop")
        n.start(SEATS)
        for s in SEATS:
            state=n.status(s,1)
            need(old[s]!=state["pid"] and state["store_height"]==1 and state["tip"]==n.ledger.tip,"reopen")
        with desktop(LocalIntake(n,SEATS[0],True)) as post:
            second=approve(post,7)
            result=post("submit",dict(envelope=second["envelope"]))
            need(result["id"]==second["id"] and result["delivery"]=="unknown","expected lost ACK")
        with desktop(LocalIntake(n,SEATS[1],False)) as post:
            post("submit",dict(envelope=second["envelope"]),400)
            need(len(delivered)==1,"second dispatch")
            seal=n.collect(2,SEATS)
            need(seal["native_block"]["body"]["transactions"]==[codec.loads(second["envelope"])],"wrong transaction")
            sync()
            need(post("verify",dict(chain_id=initial.chain_id,id=second["id"]))["certificate"]["height"]==2,"failed to recover")
            third=approve(post,11)
            need(post("submit",dict(envelope=third["envelope"]))["delivery"]=="reported","replacement")
            n.collect(3,SEATS)
            sync()
        with desktop(None) as post:
            for h,item in enumerate((first,second,third),1):
                proof=post("verify",dict(chain_id=initial.chain_id,id=item["id"]))["certificate"]
                need(proof["height"]==h,"missing certificate")
        balances=n.ledger.state["accounts"]
        need(len(delivered)==2 and delivered==[(second["id"],SEATS[0]),(third["id"],SEATS[1])]
             and sum(a["balance"] for a in balances.values())==10**18
             and balances["ecosystem"]["balance"]-initial.state["accounts"]["ecosystem"]["balance"]==19,
             "uniqueness or conservation")
        return dict(result="PASS",scope="loopback native TEST · software fixture keys only",cold_peer_processes=len(old),
            mTLS=True,desktop_http_sessions=3,ingress_seats=[s for _,s in delivered],
            lost_ack=True,duplicate_held=True,observer_only_receipt_heights=[1,2,3],
            payment_id=second["id"],height=n.ledger.height,tip=n.ledger.tip,atoms=10**18,live_hours=0)
if __name__=="__main__":
    installed=Path(__file__).resolve().parent
    sys.path.insert(0,str(installed))
    import node
    node.integrity()
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(run(Path(tmp)),sort_keys=True))
