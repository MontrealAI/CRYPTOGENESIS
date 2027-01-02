"""Measured local open-offer burst, no external networking or signing service."""
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread,Barrier
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
from types import SimpleNamespace
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError
from collections import Counter
from statistics import median
import json,socket,sqlite3
from cryptogenesis import ledger,wallet,submission,wallet_sdk,wallet_enrollment,enrollment_gateway
from cryptogenesis.codec import canonical,loads
from qualification.wallet_journey import JourneyNetwork
from qualification.sovereign_key_recovery.reference import candidate_account_id

with ExitStack() as stack:
    root=Path(stack.enter_context(TemporaryDirectory()))
    j=JourneyNetwork(root,stack,in_process=True)
    c=j.crypto;chain=j.ledger
    issuer=wallet.new_keys(c,ledger.PQ_ONLY_ALGORITHMS)
    policy={"schema":wallet_enrollment.POLICY,"chain_id":chain.chain_id,"sponsor":"sponsor",
            "issuer":ledger.make_policy(issuer.values()),"amount":100,
            "fee_limit":chain.genesis["native_fees"]["registration"],"budget":100+chain.genesis["native_fees"]["registration"],
            "valid_until":chain.height+20}
    pin=wallet_enrollment.policy_pin(policy)
    authority_statement=wallet_enrollment.open_authority_statement(chain,policy)
    auth={"statement":authority_statement,"signatures":wallet.sign_message(c,issuer,wallet_enrollment.open_authority_message(authority_statement))}
    del issuer
    sponsor_signs=[]
    def forbid_sign(*a):
        sponsor_signs.append(1);raise AssertionError("open offer reached sponsor signer")
    b=wallet_enrollment.SponsoredEnrollment(root/"burst-enrollment",policy,pin,j.pool,forbid_sign,open_test_authority=auth)
    gateway=stack.enter_context(enrollment_gateway.EnrollmentGateway(0,SimpleNamespace(current=lambda:j.ledger),b,submission.PublicSync(bundle=j.bundle_path),open_offer_parallelism=4))
    server=Thread(target=gateway.serve_forever,daemon=True);server.start();stack.callback(gateway.shutdown)
    origin=f"http://127.0.0.1:{gateway.server_port}"
    cards=[]
    for _ in range(4):
        keys=wallet.new_keys(c,ledger.PQ_ONLY_ALGORITHMS)
        cards.append(wallet_sdk.receive_card(chain.chain_id,candidate_account_id(chain.chain_id,keys),ledger.make_policy(keys.values())))
        del keys
    head=(chain.height,chain.tip,chain.state_commitment())
    def perform(i,barrier=None):
        if barrier:barrier.wait()
        card=cards[i%len(cards)]
        path=enrollment_gateway.OPEN_PATH if i%2==0 else enrollment_gateway.OFFER_PATH
        pkt={"card":card} if i%2==0 else {"card":card,"grant":auth}
        req=Request(origin+path,method="POST",headers={"Content-Type":"application/json"},data=canonical(pkt))
        start=perf_counter()
        try:
            with urlopen(req,timeout=10) as response:
                data=loads(response.read());status=response.status
            if path==enrollment_gateway.OPEN_PATH:
                assert data["grant"]==auth and data["offer"]["schema"]==enrollment_gateway.OFFER
            else:assert data["schema"]==enrollment_gateway.OFFER
        except HTTPError as exc:status=exc.code
        except (URLError,ConnectionError,socket.timeout):status="transport-backpressure"
        return status,perf_counter()-start
    # Warm up and verify both ordinary and legacy-static routes.
    assert perform(0)[0]==200 and perform(1)[0]==200
    barrier=Barrier(24);start=perf_counter()
    with ThreadPoolExecutor(max_workers=24) as ex:rows=list(ex.map(lambda i:perform(i,barrier),range(24)))
    total=perf_counter()-start
    counts=Counter(str(x[0]) for x in rows);ok=[x[1] for x in rows if x[0]==200]
    assert ok and (counts.get("429",0)+counts.get("transport-backpressure",0))>0,counts
    assert set(counts)<={"200","429","transport-backpressure"},counts
    assert perform(0)[0]==200  # temporary backpressure, not permanent participant exclusion
    assert sponsor_signs==[] and (j.ledger.height,j.ledger.tip,j.ledger.state_commitment())==head
    with b._connect() as conn:assert conn.execute("SELECT count(*) FROM enrollment").fetchone()[0]==0
    assert len({canonical(b.open_test_grant(j.ledger,card)) for card in cards})==1
    print(json.dumps({"scope":"local loopback HTTP actual native witness gateway; not Internet DDoS benchmark","parallel_offer_workers":4,"max_gateway_workers":submission.MAX_ACTIVE,"request_count":24,"distinct_valid_cards":4,"statuses":dict(counts),"elapsed_seconds":round(total,3),"successful_median_ms":round(median(ok)*1000,2),"issuer_signatures_during_requests":0,"sponsor_signatures":0,"enrollment_rows":0,"native_state_unchanged":True,"recovery_after_backpressure":True},sort_keys=True))
