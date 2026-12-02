"""Reproduce a stock-count service with native delegated, holder-signed and conventional settlement."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from cryptogenesis import ledger, sdk, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.submission import transaction_id
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import agent, economic_delegation as mandates, economic_workflow
from sovereign_compute import native_sdk, omega_assets, omega_capital, omega_commerce, service_order

BUYER, PROCUREMENT, PROVIDER, OPERATOR = "sponsor-0", "sponsor-1", "worker-0", "worker-1"
ALTERNATE, CHECKER, ARBITER = "worker-2", "reviewer-2", "arbiter"
COUNT, STAGE_SIZE = 34, 13
JOB = "stock-count-verification"
DOCUMENT = {"schema": omega_assets.SCHEMA, "type":"stock-count", "version":"sample-v1", "capabilities":["recount"],
            "implementation":digest("stock-count-method", "compare book stock with physical count"),
            "rights":digest("sample-stock-count-right", "permission to reconcile stock quantities")}


def sample_work():
    """A public deterministic fixture with shortages, surpluses and balanced item records."""
    rows, outputs, checks = [], [], []
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE stock (item INTEGER PRIMARY KEY, opening INTEGER, inbound INTEGER, issued INTEGER, counted INTEGER)")
        for i in range(COUNT):
            opening, inbound, issued = 21+i%11, (3*i)%17, (2*i)%9
            counted = opening + inbound - issued + (i%5)-2
            rows.append([i,opening,inbound,issued,counted])
            outputs.append(counted - (opening + inbound - issued))
        db.executemany("INSERT INTO stock VALUES (?,?,?,?,?)",rows)
        checks = [x[0] for x in db.execute("SELECT counted-opening-inbound+issued FROM stock ORDER BY item")]
    assert outputs == checks
    return rows,outputs


def terms():
    rows,outputs = sample_work()
    return ([digest("public-stock-row",r) for r in rows], [digest("public-stock-output",v) for v in outputs],
            digest("public-stock-spec",{"method":DOCUMENT,"rows":rows}))


def successor_report():
    """Produce the paid successor's actionable recount queue, sorted by shortage and then item ID."""
    rows, differences = sample_work()
    priority = sorted(([row[0], -d] for row,d in zip(rows,differences,strict=True) if d<0),
                      key=lambda item: (-item[1],item[0]))
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE observation(item INTEGER, book INTEGER, observed INTEGER)")
        db.executemany("INSERT INTO observation VALUES(?,?,?)",
                       [(i,opening+inbound-issued,counted) for i,opening,inbound,issued,counted in rows])
        expected = [list(row) for row in db.execute(
            "SELECT item,book-observed AS shortage FROM observation WHERE observed<book ORDER BY shortage DESC,item")]
    if priority != expected or not priority:
        raise ValueError("recount queue differs from the independent database result")
    spec = digest("public-recount-queue-spec",{"rows":rows,"criterion":"positive shortages, descending, tie by item ID"})
    return spec,digest("public-recount-queue",priority),priority


def genesis_material():
    from qualification import institution_fixture as fixture
    from sovereign_compute import omega_campaign
    crypto,validators,keys,genesis = fixture.material()
    omega_campaign.policies(genesis)
    genesis["native_compute"]["omega_commerce"] = omega_commerce.PROFILE
    genesis[mandates.FIELD] = mandates.PROFILE
    genesis[omega_capital.FIELD] = omega_capital.PROFILE
    return crypto,validators,keys,genesis


def pins(chain):
    return {"chain_id":chain.chain_id,"height":chain.height,"tip":chain.tip,"root":chain.state_commitment()}


def include(net, keys, proposal):
    from qualification import institution_fixture as fixture
    chain = net.ledger
    packet = fixture.signed(chain,keys,"compute",proposal["actor"],proposal["payload"])
    net.include(packet)
    if net.ledger.state["compute"]["receipts"][transaction_id(packet)]["status"] != "committed":
        raise ValueError("native service intent reverted")
    return packet


def grant(net, keys, owner, delegate, reference, scope, *limits, **options):
    include(net,keys,mandates.grant(net.ledger,owner,delegate,reference,scope,*limits,**options))
    return mandates.grant_id(net.ledger.chain_id,owner,reference)


def settle(net,keys,job,worker,sponsor,spec,evidence,delegated=None):
    packet = (mandates.act(net.ledger,delegated[0],delegated[1],{"job":job,"evidence":evidence}) if delegated else
              native_sdk.proposal(net.ledger,worker,"job_submit",{"job":job,"spec":spec,"evidence":evidence}))
    include(net,keys,packet)
    verdict = {"job":job,"spec":spec,"evidence":evidence,"verdict":digest("stock-count-verified",evidence)}
    for actor,phase,inputs in [(CHECKER,"job_review",{**verdict,"approve":True}), (sponsor,"job_accept",verdict),
                               (worker,"job_settle",{"job":job})]:
        include(net,keys,native_sdk.proposal(net.ledger,actor,phase,inputs))


def run(directory, *, stage_size=STAGE_SIZE):
    """Only public verification material is written; signing keys live in this process."""
    from qualification import institution_fixture as fixture
    directory.mkdir(parents=True,exist_ok=False)
    crypto,validators,keys,genesis = genesis_material()
    net = SealingFixture(StandardNativeLedger(genesis,crypto),validators,keys)
    history = NativeHistory(genesis,net.ledger.chain_id,lambda h:net.seals[h-1])
    inputs,outputs,spec = terms()
    evidence = digest("stock-count-batch",outputs)
    for source,payer in [("sponsor-2",BUYER),("sponsor-3",BUYER),("worker-2",PROCUREMENT),("worker-3",PROCUREMENT)]:
        net.include(fixture.signed(net.ledger,keys,"transfer",source,{"to":payer,"amount":14_000}))
    def asset(actor,action,fields):
        return include(net,keys,omega_assets.prepare(net.ledger,actor,action,1,fields)["proposal"])
    registration = asset(PROVIDER,"register",{"description":DOCUMENT})
    quote = asset(PROVIDER,"quote-licence",{"recipient":BUYER,"rights":["operate"],"until":300,"deadline":90,
                                         "exclusive":False,"revocable":True,"price":3157})
    paid = omega_assets.inspect(net.ledger,1,DOCUMENT,account=BUYER)["principal"]["paid_quote"]
    purchase = asset(BUYER,"buy-licence",{"quote":paid})
    queue_spec,queue_evidence,_ = successor_report()
    successor = {"worker":ALTERNATE,"reviewer":CHECKER,"arbiter":ARBITER,"amount":61,"spec":queue_spec,"expires":200}
    capital = omega_capital.prepare(net.ledger,PROVIDER,purchase,successor,
        expense_receipts=[transaction_id(registration),transaction_id(quote)],refund_units=7,refund_reserve_units=11)
    include(net,keys,capital)
    successor_job = omega_capital.job_id(purchase)
    settle(net,keys,successor_job,ALTERNATE,PROVIDER,queue_spec,queue_evidence)

    scope = {"kind":"hire","jobs":[JOB],"spec":spec,"service":"stock-count","input_commitment":digest("stock-service-inputs",inputs),
             "providers":sorted([PROVIDER,ALTERNATE]),"reviewer":CHECKER,"arbiter":ARBITER,"until":220}
    authority = grant(net,keys,BUYER,PROCUREMENT,"stock-order",scope,225,240,200,max_uses=1)
    bids = []
    for supplier,amount in [(PROVIDER,187),(ALTERNATE,211)]:
        offer = {"schema":service_order.OFFER,"chain":net.ledger.chain_id,"buyer":BUYER,"provider":supplier,"job":JOB,
                 "spec":spec,"service":"stock-count","amount":amount,"expires":190,"input_commitment":scope["input_commitment"]}
        bids.append({"offer":offer,"signatures":wallet.sign_message(crypto,keys[supplier],service_order.message("offer-v1",offer))})
    buy = mandates.choose_offer(net.ledger,PROCUREMENT,authority,bids)
    if buy["selected"] != PROVIDER:
        raise AssertionError("buyer's affordable supplier selection differs")
    include(net,keys,buy["proposal"])
    delivery = grant(net,keys,PROVIDER,OPERATOR,"stock-delivery",{"kind":"submit","jobs":[JOB],"spec":spec},3,9,200,max_uses=1)
    settle(net,keys,JOB,PROVIDER,BUYER,spec,evidence,(OPERATOR,delivery))

    record = net.ledger.state["compute"]["contracts"]["1"]
    cursor = mandates.work_end()
    steps = []
    for position in reversed(range(COUNT)):
        steps.append({"sequence":position+1,"input":inputs[position],"output":outputs[position],"remaining":cursor})
        cursor = digest("sov-mission-input-v1",[inputs[position],cursor])
    steps.reverse()
    scope = {"kind":"operate","contract":1,"code":record["code"],"epoch":record["epoch"],"revision":1,
             "asset":omega_assets.metadata_commitment(DOCUMENT),"capability":1,"work_root":cursor}
    base = net.ledger.height
    direct = SealingFixture(net.ledger.fork(),validators,keys)
    op_fee = omega_assets.prepare(net.ledger,BUYER,"operate",1,{"capability":1})["proposal"]["payload"]["fee"]
    base_fee = net.ledger.compute_config()["base_fee"]
    mission = grant(net,keys,BUYER,PROCUREMENT,"stock-ledger",scope,op_fee,COUNT*op_fee+2*base_fee,300,
                    max_uses=COUNT,stage_size=stage_size,stage_limit=stage_size*op_fee,description=DOCUMENT)
    with TemporaryDirectory() as tmp:
        for step in steps:
            history.advance(net.ledger.height,net.ledger.tip)
            with agent.Journal(tmp,net.ledger.chain_id) as journal:
                next_step = economic_workflow.advance(journal,history,mission,step)
            include(net,keys,next_step)
            include(direct,keys,omega_assets.prepare(direct.ledger,BUYER,"operate",1,{"capability":1})["proposal"])
    include(net,keys,mandates.revoke(net.ledger,BUYER,mission))
    ordinary = {"job":JOB,"buyer":BUYER,"provider":PROVIDER,"spec":spec,"units":buy["amount"],"results":evidence}
    message = service_order.message("public-stock-invoice",ordinary)
    signatures = {a:wallet.sign_message(crypto,keys[a],message) for a in (BUYER,PROVIDER,CHECKER)}
    wallet.write_json(directory/"comparison.json",{"quotes":bids,"invoice":ordinary,"signatures":signatures,"mission":mission,
        "successor":successor_job,"common_height":base})
    wallet.write_json(directory/"genesis.json",genesis)
    trusted = {"primary":pins(net.ledger),"direct":pins(direct.ledger)}
    wallet.write_json(directory/"pins.json",trusted)
    for folder,net,first in [("seals",net,1),("direct",direct,base+1)]:
        (directory/folder).mkdir()
        for n,seal in enumerate(net.seals,first):
            wallet.write_json(directory/folder/f"{n:08d}.json",seal)
    return trusted


def verify(directory,trusted, *, stage_size=STAGE_SIZE):
    inputs,outputs,spec = terms()
    evidence = digest("stock-count-batch",outputs)
    data = wallet.read_json(directory/"comparison.json")
    genesis = wallet.read_json(directory/"genesis.json")
    primary,secondary = seal_reader(directory/"seals"),seal_reader(directory/"direct")
    observed, direct_cost = [], 0
    primary_costs = {}
    for arm in ("primary","direct"):
        pin = trusted[arm]
        read = primary if arm == "primary" else lambda h: primary(h) if h <= data["common_height"] else secondary(h)
        history = NativeHistory(genesis,pin["chain_id"],read,retain_blocks=False)
        history.advance(pin["height"],pin["tip"])
        chain = history.ledger
        if pins(chain) != pin:
            raise ValueError("archive differs from externally retained terminal pins")
        if omega_assets.inspect(chain,1,DOCUMENT,account=BUYER)["principal"]["operation_sequence"] != COUNT:
            raise ValueError("wrong number of certified licensed uses")
        for height in range(1,chain.height+1):
            for packet in history.blocks[height-1]["body"]["transactions"]:
                tx = packet["body"]
                payload = tx["payload"]
                action = payload.get("action",tx["kind"])
                if arm == "primary":
                    primary_costs[action] = primary_costs.get(action,0) + payload.get("fee",0)
                    if action == mandates.ACT and payload["input"]["grant"] == data["mission"]:
                        step = payload["input"]["request"]
                        observed.append((step["sequence"],step["input"],step["output"]))
                elif height > data["common_height"]:
                    if action != "invoke" or tx["actor"] != BUYER:
                        raise ValueError("direct arm requires a holder-signed operation")
                    direct_cost += payload["fee"]
        if arm == "primary":
            with TemporaryDirectory() as tmp, agent.Journal(tmp,chain.chain_id) as journal:
                status = economic_workflow.recover(journal,history,data["mission"])
                stages = []
                while len(stages) < COUNT:
                    page = economic_workflow.stages(journal,history,data["mission"],stages[-1]["stage"] if stages else 0)
                    if not page:
                        break
                    stages.extend(page)
            if (status["status"] != "revoked" or status["remaining"] != 0 or
                    [s["uses"] for s in stages] != [*range(stage_size, COUNT, stage_size), COUNT] or any(s["tip"] != history.tip_at(s["height"]) for s in stages)):
                raise ValueError("scheduled work or cumulative budget differs from the authentic stages")
            if observed != [(i+1,inputs[i],outputs[i]) for i in range(COUNT)]:
                raise ValueError("signed native results differ from independent stock reconciliation")
            invoice = data["invoice"]
            offers = [service_order.validate_offer(chain,q,BUYER) for q in data["quotes"]]
            job = chain.state["compute"]["jobs"][JOB]
            successor = chain.state["compute"]["jobs"][data["successor"]]
            queue_spec,queue_evidence,priority = successor_report()
            if (job["status"] != "settled" or job["escrow"] or job["evidence"] != evidence or job["sponsor"] != BUYER or
                    job["worker"] != PROVIDER or job["amount"] != min(o["amount"] for o in offers) or
                    successor["status"] != "settled" or successor["spec"] != queue_spec or successor["evidence"] != queue_evidence or
                    successor["sponsor"] != PROVIDER or successor["worker"] != ALTERNATE):
                raise ValueError("Job, destination or net proceeds settlement differs")
            if invoice != {"job":JOB,"buyer":BUYER,"provider":PROVIDER,"spec":spec,"units":job["amount"],"results":evidence}:
                raise ValueError("invoice differs from the accepted native work")
            for signer in (BUYER,PROVIDER,CHECKER):
                service_order._authorize(chain,signer,data["signatures"][signer],service_order.message("public-stock-invoice",invoice))
            basis = omega_capital.inspect(chain,successor["capital"]["purchase"])
            supply = sdk.native_supply(chain)
    if direct_cost != status["spent"] - 2*genesis["native_compute"]["base_fee"]:
        raise ValueError("direct and delegated arms charge different prices for the licensed service")
    return {"synthetic_stock_rows":COUNT,"successor_recount_queue_items":len(priority),"source":"deterministic public stock-count exercise","third_party_customer_receipts":0,
            "pins":trusted,"supply":supply,"native_fees_whole_history":primary_costs,
            "direct_rights_use_fee_atoms":direct_cost,"delegated_rights_fee_atoms":status["spent"],"stages":stages,
            "native_service_price_atoms":invoice["units"],"conventional_signed_invoice_atoms":invoice["units"],
            "ordinary_native_fee":0,"external_processor_cost":None,"capital":basis}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("run","verify"))
    parser.add_argument("directory",type=Path)
    parser.add_argument("--pins",type=Path)
    parser.add_argument("--stage-size", type=int, choices=range(1, agent.LIMIT + 1), default=STAGE_SIZE)
    args = parser.parse_args()
    if args.action == "verify" and not args.pins:
        parser.error("verification requires independently retained terminal pins")
    if args.action == "run":
        trusted = run(args.directory, stage_size=args.stage_size)
        if args.pins:
            wallet.write_json(args.pins, trusted)
    else:
        trusted = wallet.read_json(args.pins)
    print(canonical(verify(args.directory, trusted, stage_size=args.stage_size)).decode())


if __name__ == "__main__":
    main()
