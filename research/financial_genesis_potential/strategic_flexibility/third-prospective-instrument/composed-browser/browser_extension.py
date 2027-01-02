"""Closed-loop real Chromium on fresh prospective H28 native research origin."""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from threading import Thread
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from subprocess import run
from time import time
import json,ssl
from cryptogenesis import archive,history,history_renewal,wallet,ledger,wallet_sdk,wallet_enrollment,enrollment_gateway,submission,sdk,browser_access
from cryptogenesis.codec import canonical,loads
from cryptogenesis.wallet_network import profile_pin,inspect_profile
from qualification.native_history import NativeHistory
from qualification.checkpoint_sync import state_head
from qualification.sovereign_key_recovery.reference import candidate_account_id,recover_keys
from playwright.sync_api import expect,sync_playwright

def input_(p,s,v):p.locator(s).set_input_files({"name":"public.json","mimeType":"application/json","buffer":canonical(v)})
def download(p,s):
 with p.expect_download() as event:p.locator(s).click()
 return loads(Path(event.value.path()).read_bytes())
def write(p,v):wallet.write_json(p,v)
def go(p,html,pin,profile,selector):
 p.goto(html.as_uri())
 if p.locator("#network").is_visible():
  input_(p,"#profile",profile);p.locator(selector).fill(pin);p.locator("#network button").click()

def exercise(f,keys,genesis,output,base,payee,recipient, personal, opening,field):
 c=f.ledger.crypto; start=f.ledger.height; assert start in (28,31)
 assert f.ledger.state[field]["retired_at"] is not None and len(f.ledger.state["governors"])==3
 original_supply=sdk.native_supply(f.ledger); original_governors=f.ledger.state["governors"]; original_capacity=f.ledger.state["evolution_registry"]
 print("browser extension begins",start,"sponsor balance",f.ledger.state["accounts"][payee]["balance"],flush=True)
 assert f.ledger.state["accounts"][payee]["balance"]>=101
 with TemporaryDirectory(prefix="composed-browser-") as tmp,ExitStack() as resources:
  root=Path(tmp);seals=root/"seals";seals.mkdir();bundle_path=root/"bundle.json"
  w,wkeys=history_renewal._fixture_policy(f.ledger.chain_id,1,ledger.PQ_ONLY_ALGORITHMS,c)
  wp=history.policy_digest(w);profile={"schema":"cryptogenesis.wallet.network.v1","chain_id":f.ledger.chain_id,"genesis":genesis,"witness_policy":w,"witness_pin":wp,"minimum_height":start}
  pin=profile_pin(profile)
  assert inspect_profile(profile,pin)=="research"
  def bundle():
   a=root/f"archive-{f.ledger.height}.jsonl"
   for n,s in enumerate(f.seals,1):
    p=seals/f"{n:08d}.json"
    if not p.exists():write(p,s)
   archive.write_archive(a,genesis,[s["native_block"] for s in f.seals])
   now=int(time());statement=history.create_statement(a,w,wp,expected_tip=f.ledger.tip,issued_at=now,valid_until=now+900,backend=c)
   b=history.assemble([history._sign(n,k,statement,w,c) for n,k in list(wkeys.items())[:w["witness_threshold"]]])
   wallet.write_json(bundle_path,b,replace=bundle_path.exists());return a,b
  bundle()
  # Bind exact local research profile into unchanged browser source; no manual profile import.
  pp=root/"profile.json";write(pp,profile);release=root/"release"
  browser_src=base/"final-next/wallet-adapters/browser"
  run(["node","build.mjs",str(release),"--profile",str(pp),"--profile-pin",pin],cwd=browser_src,check=True)
  local=next(release.glob("*-browser.html"));relay=next(release.glob("*-browser-relay.html"))
  print("browser build",sha256(local.read_bytes()).hexdigest(),sha256(relay.read_bytes()).hexdigest(),flush=True)
  pool=submission.TransactionPool(root/"pool",f.ledger.chain_id)
  issuer=wallet.new_keys(c,ledger.PQ_ONLY_ALGORITHMS)
  policy={"schema":wallet_enrollment.POLICY,"chain_id":f.ledger.chain_id,"sponsor":payee,"issuer":ledger.make_policy(issuer.values()),"amount":100,"fee_limit":1,"budget":101,"valid_until":start+20}
  epin=wallet_enrollment.policy_pin(policy);st=wallet_enrollment.open_authority_statement(f.ledger,policy)
  authority={"statement":st,"signatures":wallet.sign_message(c,issuer,wallet_enrollment.open_authority_message(st))}
  issuer.clear()
  signs=[]
  def sponsor_fragments(chain,request,approved):
   signs.append(1)
   return [wallet_sdk._fragment(chain,request,approved,key,"authorize") for key in keys[payee].values()]
  broker=wallet_enrollment.SponsoredEnrollment(root/"journal",policy,epin,pool,sponsor_fragments,open_test_authority=authority)
  assert broker.activate_open_test_authority(f.ledger)==policy["valid_until"]
  server=resources.enter_context(enrollment_gateway.EnrollmentGateway(0,SimpleNamespace(current=lambda:f.ledger),broker,submission.PublicSync(bundle=bundle_path,seals=seals)))
  cert,key=root/"cert.pem",root/"key.pem"
  run(["openssl","req","-x509","-newkey","rsa:2048","-sha256","-days","1","-nodes","-subj","/CN=127.0.0.1","-addext","subjectAltName=IP:127.0.0.1","-keyout",str(key),"-out",str(cert)],check=True,capture_output=True)
  tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True)
  worker=Thread(target=server.serve_forever,daemon=True);worker.start();resources.callback(server.shutdown)
  origin=f"https://127.0.0.1:{server.server_port}"
  def certify(id):
   # Sole local relay advances only the exact native queued intent and reconciles
   # through the ordinary pool. No browser response stands in for certification.
   assert pool.receipt(id)["state"]=="queued"
   blocks=[s["native_block"] for s in f.seals]
   plan=pool._plans(f.ledger,blocks,reserve=False,count=1)
   assert len(plan)==1 and plan[0][0]==id
   tx=plan[0][1]["transactions"][0];assert submission.transaction_id(tx)==id
   f.include(tx,timestamp=f.ledger.state["certified_time"]["timestamp"]+1)
   pool._plans(f.ledger,[s["native_block"] for s in f.seals],reserve=False,count=1)
   receipt=pool.receipt(id);assert receipt["state"]=="certified"
   bundle();return receipt
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=str(base/"browser-43df/chrome/chrome-headless-shell-linux64/chrome-headless-shell"))
   offline=browser.new_context(locale="en-CA",offline=True)
   online=browser.new_context(locale="fr-CA",ignore_https_errors=True)
   net=[];payments=[]
   offline.on("request",lambda r:net.append(r.url))
   def request(r):
    if r.url==origin+"/v1/transactions" and r.method=="POST":payments.append(sha256(r.post_data_buffer).hexdigest())
   online.on("request",request)
   p=offline.new_page();go(p,local,pin,profile,"#profile-pin");expect(p.locator("#network")).to_be_hidden();expect(p.locator("#create")).to_be_visible()
   p.locator("#create").click();phrase=" ".join(p.locator("#words-display li").all_text_contents());assert len(phrase.split())==24
   secret="Prospective TEST local fixture secret";p.locator("#create-secret").fill(secret) if p.locator("#create-secret").count() else None
   p.locator("#create-confirm").fill(secret)
   p.locator("#backed-up").check();p.locator("#create-form button").click()
   card=download(p,"#receive-card");acct=card["account"]
   derived=recover_keys(c,phrase,secret,f.ledger.chain_id);assert candidate_account_id(f.ledger.chain_id,derived)==acct;derived.clear()
   q=online.new_page();go(q,relay,pin,profile,"#pin");expect(q.locator("#network")).to_be_hidden()
   q.locator("#gateway").fill(origin);input_(q,"#enrollment-card",card)
   expect(q.locator("#get-enrollment")).to_have_text("Recevoir des TEST");assert not issuer
   offer=download(q,"#get-enrollment");input_(p,"#registration-file",offer);p.locator("#registration button[type=submit]").click();proof=download(p,"#registration-sign")
   input_(q,"#enrollment-proof",proof);q.locator("#enrollment-complete button").click();expect(q.locator("#receipt-id")).to_be_visible()
   registration=certify(q.locator("#receipt-id").text_content());assert registration["included_height"]==start+1
   assert f.ledger.state["accounts"][acct]["balance"]==100 and signs==[1]
   print("native browser registration certified H",registration["included_height"],flush=True)
   with q.expect_response(lambda r:r.url.endswith(enrollment_gateway.OPEN_PATH)) as retry:
    q.locator("#get-enrollment").click()
   assert retry.value.status==200
   expect(q.locator("#receipt-id")).to_have_text(registration["id"]);assert signs==[1]
   q.locator("#accounts").fill(acct+" "+recipient);checkpoints=download(q,"#proof button")
   input_(p,"#checkpoint-file",checkpoints);p.locator("#checkpoint button").click();expect(p.locator("#balance")).to_have_text("0.0000001 TEST")
   p.locator("#recipient").fill(recipient);p.locator("#amount").fill("0.000000031");p.locator("#transfer button").click()
   expect(p.locator("#review-total")).to_have_text("0.000000032 TEST")
   item=download(p,"#sign");identity=submission.transaction_id(item)
   input_(q,"#envelope",item);q.locator("#payment button").click()
   with q.expect_response(lambda r:r.url==origin+"/v1/transactions") as submitted:
    q.locator("#submit").click()
   response=submitted.value
   assert response.status==202,(response.status,response.json())
   print("native browser payment accepted",response.status,flush=True)
   expect(q.locator("#receipt-id")).to_have_text(identity);receipt=certify(identity)
   assert receipt["included_height"]==start+2 and f.ledger.state["accounts"][acct]["balance"]==68
   print("native browser payment certified H",receipt["included_height"],flush=True)
   q.locator("#settlement-id").fill(identity);witnessed=download(q,"#settlement button");expect(q.locator("#status")).to_have_text("Inclusion de la transaction attestée et vérifiée.")
   # Fresh independent French signer recovers exact participant and verifies certified receipt.
   fresh=browser.new_context(locale="fr-CA",offline=True);fresh.on("request",lambda r:net.append(r.url))
   r=fresh.new_page();go(r,local,pin,profile,"#profile-pin");r.locator("#recover").click();r.locator("#words-input").fill(phrase);r.locator("#recover-secret").fill(secret);r.locator("#recover-form button").click()
   assert download(r,"#receive-card")==card
   r.locator("#settlement-id").fill(identity);input_(r,"#settlement-file",witnessed);r.locator("#settlement button").click()
   expect(r.locator("#wallet-status")).to_have_text("Inclusion de la transaction attestée et vérifiée.")
   assert all(x.startswith(("file:","blob:","data:")) for x in net) and payments==[identity]
   browser.close()
  assert f.ledger.state["governors"]==original_governors and f.ledger.state["evolution_registry"]==original_capacity
  assert sdk.native_supply(f.ledger)==original_supply and f.ledger.state["accounts"][personal]["balance"]==opening
  a=root/f"archive-{f.ledger.height}.jsonl";b=loads(bundle_path.read_bytes());out=output;out.mkdir(exist_ok=False)
  write(out/"profile.json",profile);write(out/"registration.json",registration);write(out/"receipt.json",receipt)
  write(out/"settlement.json",witnessed);write(out/"checkpoint.json",b)
  (out/"archive.jsonl").write_bytes(a.read_bytes());(out/"rounds").mkdir()
  for n,s in enumerate(f.seals,1):write(out/"rounds"/f"{n:08d}.json",s)
  h=state_head(f.ledger);history_=NativeHistory(genesis,h["chain_id"],lambda n:json.loads((out/"rounds"/f"{n:08d}.json").read_bytes()))
  verified,_=history_.advance(h["height"],h["block_id"],checkpoint=h);assert verified.state_commitment()==f.ledger.state_commitment()
  result={"source_pins":genesis[field]["instrument"]["source_sha256"],"height":f.ledger.height,"first_height":start,"registration_height":registration["included_height"],"payment_height":receipt["included_height"],"payment_id":identity,"balance_atoms":68,"native_supply":original_supply,"governors_and_capacity_unchanged":True,"participant_nonce":1,"source_profile":genesis[field]["instrument"]["profile"],"profile_pin":pin,"wallet_sha256":sha256(local.read_bytes()).hexdigest(),"relay_sha256":sha256(relay.read_bytes()).hexdigest(),"detached_native_replay":True,"signer_http_requests":0,"issuer_per_request_signing":0,"sponsor_signer_invocations":len(signs),"payment_posts":len(payments),"source_scope":"Prospective local synthetic TEST; actual native dual-PQ certified rounds constructed by one in-process fixture, real Chromium direct loopback TLS; no public ingress, no adopted instrument, no external operator or elapsed next day."}
  write(out/"browser-result.json",result);print(json.dumps(result,indent=2),flush=True)
