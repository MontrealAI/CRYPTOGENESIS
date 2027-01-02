"""Scratch-only proof of concept for human/agent TEST enrollment and settlement.
No listener, transport or production authority. Every result is verified against
the exact native mixed R3.18 chain and dual-family witnessed checkpoint.
"""
from copy import deepcopy
from hashlib import sha256
from threading import RLock, BoundedSemaphore
from cryptogenesis import codec, ledger as L
from cryptogenesis.submission import MAX_ENVELOPE, MAX_ACTIVE, transaction_id
from public_read_poc import VerifiedView, Reject, need

def bounded(raw):
    need(type(raw) is bytes and len(raw)<=MAX_ENVELOPE,'REQUEST_LIMIT')
    return codec.loads(raw,max_bytes=MAX_ENVELOPE)

def participant_id(policy):
    return 'p-'+sha256(codec.canonical(policy)).hexdigest()[:62]

class Broker:
    # 'history' returns an authenticated live-like fixture head and records.
    # 'commit' and 'sign_sponsor' are private, deliberately narrow callbacks.
    def __init__(self, history, commit, sign_sponsor, sponsor, amount, grant_budget_atoms):
        self.history=history
        self.commit=commit
        self.sign_sponsor=sign_sponsor
        self.sponsor=sponsor
        self.amount=amount
        need(type(grant_budget_atoms) is int and grant_budget_atoms>0,"INVALID_APPROVED_BUDGET")
        self.grant_budget_atoms=grant_budget_atoms
        self.lock=RLock()
        self._cached=None
        self._slots=BoundedSemaphore(MAX_ACTIVE)
    def _view(self):
        profile,records,ledger,independent_pins=self.history()
        # Recheck full origin, exact native block/receipt/state & witness commits.
        cache_key=tuple(sorted(independent_pins.items()))
        if self._cached is not None and self._cached[0]==cache_key:
            view,index=self._cached[1:]
            need(ledger.height==view.head["height"] and ledger.tip==view.head["tip"] and ledger.chain_id==view.head["origin"] and ledger.state_commitment()==view.head["state"],"UNVERIFIED_COORDINATOR_HEAD")
            return ledger,view,index
        view=VerifiedView(profile,records,**independent_pins)
        need(ledger.height==view.head['height'] and ledger.tip==view.head['tip']
             and ledger.chain_id==view.head['origin']
             and ledger.state_commitment()==view.head['state'],'UNVERIFIED_COORDINATOR_HEAD')
        index={}
        for r in records:
            row=r['row']
            for i,t in enumerate(row['block']['body']['transactions']):
                ident=transaction_id(t)
                need(ident not in index,'DUPLICATE_TX')
                index[ident]={'id':ident,'height':row['receipt']['height'],'index':i,
                    'envelope':deepcopy(t),'native_receipt':deepcopy(row['receipt']),
                    'checkpoint':deepcopy(r['checkpoint']),'origin':view.head['origin']}
        self._cached=(cache_key,view,index)
        return ledger,view,index
    def _grant(self,index,account,policy):
        found=[r for r in index.values() if r['envelope']['body'].get('kind')=='sponsor_account'
            and r['envelope']['body'].get('actor')==self.sponsor
            and r['envelope']['body']['payload']['account']==account]
        need(len(found)<=1,'DUPLICATE_CERTIFIED_GRANT')
        if found:
            need(found[0]['envelope']['body']['payload']['policy']==policy,'ACCOUNT_COLLISION')
            return found[0]
    def _prepare(self,policy,ledger,index):
        retired=ledger.state['retired_families']
        ledger._policy(policy,retired,expected_version=1,admitted=L.PQ_ONLY_ALGORITHMS)
        account=participant_id(policy)
        known=self._grant(index,account,policy)
        if known: return known['envelope']['body'],known
        need(account not in ledger.state['accounts'],'ACCOUNT_EXISTS_WITHOUT_GRANT')
        ledger._ensure_distinct_keys(ledger.state,policy)
        ledger._fresh(deepcopy(ledger.state['operating']),policy,1)
        body=ledger.transaction('sponsor_account',self.sponsor,{'account':account,'amount':self.amount,'policy':policy})
        spent=sum(r['envelope']['body']['payload']['amount']+r['envelope']['body']['payload']['fee'] for r in index.values() if r['envelope']['body'].get('kind')=='sponsor_account' and r['envelope']['body'].get('actor')==self.sponsor)
        need(spent+self.amount+body['payload']['fee']<=self.grant_budget_atoms,'GRANT_BUDGET_EXHAUSTED')
        need(ledger.state['accounts'][self.sponsor]['balance']>=self.amount+body['payload']['fee'],'FUNDING_UNAVAILABLE')
        return body,None
    def prepare(self,raw):
        req=bounded(raw); L._object(req,{'origin','policy'})
        with self.lock:
            ledger,view,index=self._view()
            need(req['origin']==ledger.chain_id,'WRONG_CHAIN')
            body,known=self._prepare(req['policy'],ledger,index)
            return {'status':'already-funded' if known else 'sign-possession','body':deepcopy(body),
                'account':body['payload']['account'],'origin':ledger.chain_id,
                'proof_domain':'CRYPTOGENESIS/possession/v1','scope':'isolated TEST prototype'}
    def enroll(self,raw):
        req=bounded(raw); L._object(req,{'body','proof'})
        proposed=req['body']; need(type(proposed) is dict and proposed.get('kind')=='sponsor_account','ENROLL_KIND')
        with self.lock:
            ledger,view,index=self._view()
            need(proposed.get('chain_id')==ledger.chain_id,'WRONG_CHAIN')
            policy=proposed['payload']['policy'];body,known=self._prepare(policy,ledger,index)
            need(proposed==body,'STALE_OR_UNAPPROVED_FUNDING_BODY')
            ledger._authorize(policy,req['proof'],L.proof_message(body),ledger.state['retired_families'],all_keys=True)
            if known: return {'status':'finalized','receipt':deepcopy(known),'recovered':True}
            # Callback receives only a locally constructed, fully authorized,
            # exact sponsor account grant; no arbitrary sign/exec/key export.
            signed=L.envelope(body,self.sign_sponsor(body),req['proof'])
            ident=transaction_id(signed)
            ledger.prepare_block([signed])
            self.commit(signed)
            _,_,new_index=self._view()
            need(ident in new_index,'COMMIT_UNCERTAIN_RECOVER_BY_RECEIPT')
            return {'status':'finalized','receipt':deepcopy(new_index[ident]),'recovered':False}
    def submit(self,raw):
        item=bounded(raw);L._object(item,{'body','signatures','proof','approvals'})
        body=item['body']
        need(type(body) is dict and body.get('kind') in ('transfer','compute'),'PARTICIPANT_KIND')
        ident=transaction_id(item)
        with self.lock:
            ledger,view,index=self._view()
            need(body.get('chain_id')==ledger.chain_id,'WRONG_CHAIN')
            account=body.get('actor')
            need(type(account) is str and account.startswith('p-') and account in ledger.state['accounts'],'PARTICIPANT_SCOPE')
            policy=ledger.state['accounts'][account]['policy']
            need(account==participant_id(policy) and self._grant(index,account,policy) is not None,'PARTICIPANT_SCOPE')
            if ident in index: return {'status':'finalized','receipt':deepcopy(index[ident]),'recovered':True}
            ledger.prepare_block([item])
            self.commit(item)
            _,_,new_index=self._view()
            need(ident in new_index,'COMMIT_UNCERTAIN_RECOVER_BY_RECEIPT')
            return {'status':'finalized','receipt':deepcopy(new_index[ident]),'recovered':False}
    def receipt(self,ident):
        with self.lock:
            _,_,index=self._view()
            return {'status':'finalized','receipt':deepcopy(index[ident])} if ident in index else {'status':'not-found'}
    def contract(self,lang):
        with self.lock:
            _,v,_=self._view()
        french=lang=='fr'
        return {'status':'isolated-test-only','live_public':False,'origin':v.head['origin'],
            'scope':('Vérification native sur le serveur, pas dans le navigateur.' if french else
                     'Native verification on the server, not in the browser.'),
            'steps':(['Ouvrir','Découvrir','Créer ou récupérer un portefeuille local','Recevoir des TEST','Envoyer','Vérifier le reçu']
                     if french else ['Open','Discover','Create or recover a local wallet','Get TEST','Send','Verify receipt']),
            'actions':{'prepare':'POST /v1/enrollment/prepare','enroll':'POST /v1/enrollment/prove',
                'submit':'POST /v1/submit','receipt':'GET /v1/receipt/{transaction_id}'},
            'auth':'dual post-quantum possession and transaction signatures; no account, login or invitation',
            'private_keys':'client only','test_units':'valueless, no conversion'}
    def route(self,method,path,raw=b''):
        if not self._slots.acquire(blocking=False):
            return 429,{'status':'busy','message':'Retry shortly / Réessayer dans un instant'}
        try:
            return self._route(method,path,raw)
        finally:
            self._slots.release()
    def _route(self,method,path,raw):
        try:
            if method=='GET' and path in ('/v1/contract/en','/v1/contract/fr'):
                return 200,self.contract(path[-2:])
            if method=='POST' and path=='/v1/enrollment/prepare':return 200,self.prepare(raw)
            if method=='POST' and path=='/v1/enrollment/prove':return 200,self.enroll(raw)
            if method=='POST' and path=='/v1/submit':return 200,self.submit(raw)
            if method=='GET' and path.startswith('/v1/receipt/'):
                from public_read_poc import ID
                ident=path.removeprefix('/v1/receipt/')
                if ID.fullmatch(ident):
                    r=self.receipt(ident);return (200 if r['status']=='finalized' else 404),r
            return 404,{'status':'not-found'}
        except Reject as err:
            if str(err) in ('GRANT_BUDGET_EXHAUSTED','FUNDING_UNAVAILABLE'):
                return 409,{'status':'funding-unavailable','message':'Approved TEST grants exhausted / Budget de financement TEST épuisé'}
            return 400,{'status':'refused','message':'Invalid or unauthorized TEST operation / Opération TEST invalide ou non autorisée'}
        except (ValueError,KeyError,TypeError):
            # No raw exception, key bytes, stack, internal path, or signer detail.
            return 400,{'status':'refused','message':'Invalid or unauthorized TEST operation / Opération TEST invalide ou non autorisée'}

