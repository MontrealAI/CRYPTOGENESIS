"""Isolated TEST. Signed procedural records. No private evidence or external power."""
from copy import deepcopy
from . import founder_continuity as fc, panel_recovery_test as panel
from .opening_restoration import require, plan
from .codec import canonical, digest
from .ledger import _object, _integer

def message(body,role):
    return b'SOVEREIGN/TEST/r31/v1\0'+canonical([body,role])

def wallet_consent(chain,state,body,votes):
    r=plan(chain._genesis['opening_continuity'])
    record=state['r31']
    require(record.get('held') and record['owner']==state['accounts']['founder']['policy']
            and record['standing']==body['payload']['assent'],'prior owner appointment mandate')
    panel._vote(chain,state,r['custody'],votes,body,'appointment-only')

def admit(chain,state,item,height):
    body=item['body']
    q=body['payload']
    d=q.get('decision')
    a=state['founder_authority']
    c=a['continuity']
    cfg=chain._genesis['opening_continuity']
    r=plan(cfg)
    log=state.setdefault('r31',dict(petitions={},held=False,stopped=False))
    require(not log['stopped'],'retired TEST experiment')
    if log['held'] and body['kind']=='transfer' and body['actor']!='founder' and 'fee_sponsor' not in q:
        return False
    if log['held']:
        require(body['kind']=='founder_decision' and d in (panel.REVIEW,panel.NOTICE,panel.INSTALL,
                panel.CANCEL,'r31-finding','resolve_contingency','activate_contingency','r31-wallet','r31-petition'),
                'pending independent recovery')
        if d in (panel.NOTICE,panel.INSTALL):
            require(not log.get('conflict'),'contested recovery')
        if d in ('resolve_contingency','activate_contingency'):
            require(q.get('designation')==log['designation'] and not log.get('conflict'),'wrong frozen claim')
    if body['kind']!='founder_decision':return False
    owner=state['accounts']['founder']
    if d==panel.ENROLL:
        require(owner['policy']==chain._genesis['accounts']['founder']['policy'] and 'founder' in cfg['procedure_admission']['owners'],'prior owner required')
        log['owner']=deepcopy(owner['policy'])
        log['standing']=digest(r['profile'],item)
    if d==panel.HOLD:
        require(log.get('owner')==owner['policy'] and log.get('standing')==q.get('assent') and
                c.get('standing_plan') and not log['held'],'unrevoked prior owner and holder')
        require(q.get('evidence') in log['petitions'],'authenticated petition required')
        require(log.get('finding')==q['evidence'] and not log.get('conflict'),'identity or conflict')
        log.update(held=True,designation=q['designation'],vetoes=deepcopy(a['vetoes']),incumbent=a['identity'])
    if type(d)!=str or not d.startswith('r31-'):return False
    require((body['actor'],body['nonce'],body['policy_version'])==(a['identity'],a['nonce'],a['generation'])
            and body['valid_until']==height and q.get('parent')==chain.tip and q.get('scope')=='SOVEREIGN-TEST',
            'wrong scope, term or authority')
    common={'decision','parent','scope','evidence'}
    fc._evidence(q.get('evidence'))
    evidence=q['evidence']
    proof=item['proof']
    def sign(policy,sigs,role):
        fc._authorize(chain,state,policy,sigs,message(body,role),possession=True)
    def votes(group,sigs,role):
        panel._vote(chain,state,group,sigs,body,role)
    def governors():
        chain._quorum(state,item['approvals'],message(body,'governors'),governance=True)
    def holder():
        require(not fc.restricted(a) and not a['suspended'] and not c['coverage_gap'],'restricted office')
        sign(a['policy'],item['signatures'],'holder')
    def timely():
        require(state['certified_time']['timestamp']+chain._genesis['certified_time']['max_staleness']<cfg['legal_expiry'],'expiry')
    if d=='r31-petition':
        _object(q,common|{'sender'})
        require(type(q['sender'])==str and q['sender'] in state['accounts'] and evidence not in log['petitions']
                and not item['approvals'],'unknown or duplicate petition')
        sign(state['accounts'][q['sender']]['policy'],item['signatures'],'request')
        votes(r['identity'],proof,'receipt')
        log['petitions'][evidence]=digest('authenticated-receipt',item)
        return True
    timely()
    if d=='r31-finding':
        _object(q,common|{'finding','identity','independent'})
        require(evidence in log['petitions'] and q['finding'] in ('same-holder','contested') and
                q['identity']==a['identity'] and q['independent'] is True and not item['signatures']
                and a['generation']==1 and (c.get('standing_plan') or log.get('held')),'independent evidence required')
        votes(r['identity'],item['approvals'],'identity')
        votes(r['custody'],proof,'custody-review')
        if q['finding']=='contested' or log.get('finding',evidence)!=evidence: log['conflict']=True
        else: log['finding']=evidence
        return True
    if d=='r31-wallet':
        _object(q,common|{'replacement'})
        require(log['held'] and log['finding']==evidence and not log.get('conflict') and
                a['identity']==log['incumbent'] and a['generation']==2 and not c['dispute']
                and a['vetoes']==log['vetoes'] and owner['policy']==log['owner'] and 'recovery' not in owner,
                'separate custody conditions')
        _object(proof,{'possession','custody','identity'})
        holder()
        governors()
        for role in ('custody','identity'):votes(r[role],proof[role],'wallet-'+role)
        new=q['replacement']
        chain._policy(new,state['retired_families'],expected_version=owner['policy']['version']+1,
                      admitted=chain._admitted_algorithms(state))
        require(new['threshold']==owner['policy']['threshold'] and set(new['keys'])==set(owner['policy']['keys'])
                and set(new['keys'].values()).isdisjoint(owner['policy']['keys'].values()),'fresh equivalent policy')
        chain._ensure_distinct_keys(state,new)
        sign(new,proof['possession'],'wallet-possession')
        owner['policy']=deepcopy(new)
        log.update(held=False,retired=digest('obsolete-policy',log.pop('owner')))
        a['nonce']+=1
        return True
    if d in ('r31-delegate','r31-use','r31-revoke'):
        # Nontransferable TEST service units. Never an authorization to debit an account.
        common.add('principal')
        require(q.get('principal')=='founder' and not proof and not item['approvals'],'wrong principal')
        grant=log.get('grant')
        if d=='r31-delegate':
            _object(q,common|{'agents','units','until'})
            require(not grant and q['agents']==['worker','reviewer'],'role assignment')
            sign(owner['policy'],item['signatures'],'grant')
            _integer(q['units'],1,8,'service capacity')
            _integer(q['until'],height+1,height+20,'term')
            log['grant']=dict(left=q['units'],until=q['until'],policy=digest('owner',owner['policy']),
                              agents={k:digest('agent',state['accounts'][k]['policy']) for k in q['agents']})
        elif d=='r31-revoke':
            _object(q,common)
            require(grant,'no active delegation')
            sign(owner['policy'],item['signatures'],'revoke')
            del log['grant']
        else:
            _object(q,common|{'agent','units','claim','purpose'})
            require(grant and height<=grant['until'] and grant['policy']==digest('owner',owner['policy']),'inactive delegation')
            who=q['agent']
            require(type(who)==str and who in grant['agents'] and q['purpose']=='test-computation','authority scope')
            policy=state['accounts'][who]['policy']
            require(grant['agents'][who]==digest('agent',policy),'agent changed')
            sign(policy,item['signatures'],'usage')
            fc._evidence(q['claim'])
            claims=log.setdefault('receipts',{})
            require(q['claim'] not in claims,'duplicate service claim')
            grant['left']-=_integer(q['units'],1,grant['left'],'cumulative budget')
            claims[q['claim']]=digest('service-receipt',item)
        return True
    if d=='r31-withdraw':
        _object(q,common)
        require(log.get('support')==evidence and not proof and not item['approvals'],'consent record')
        sign(owner['policy'],item['signatures'],'withdraw')
        log.pop('support')
        log.setdefault('withdrawn',[]).append(evidence)
        return True
    holder()
    governors()
    reviewers=panel_reviewers(cfg,c)
    electorate=proof.get('reviewers',{}) if d=='r31-support' else proof
    require(not set(_object(electorate)).intersection(c.get('absent_reviewers',[])),'vacant reviewer')
    if d=='r31-support':
        _object(q,common|{'purpose','payer','limit','consent','private','review'})
        _object(proof,{'owner','reviewers','payer'})
        sign(state['accounts']['treasury']['policy'],proof['payer'],'voluntary-budget')
        require(q['purpose']=='voluntary-support' and q['payer']=='treasury' and q['consent'] is True
                and q['private'] is True and not log.get('support') and evidence not in log.get('withdrawn',[]),
                'consent or privacy')
        checks={'ethics','qualified','independent','conflicts','risk','beneficiary','authority'}
        _object(q['review'],checks)
        for x in q['review'].values():fc._evidence(x)
        _integer(q['limit'],1,state['accounts']['treasury']['balance'],'budget')
        sign(owner['policy'],proof['owner'],'consent')
        votes(reviewers,proof['reviewers'],'support-review')
        log['support']=evidence  # record only, never a transfer authorization
    elif d=='r31-stop':
        _object(q,common|{'archive','reconciliation'})
        require(not log.get('support') and not log.get('grant') and not c['pending'] and not c['dispute'] and not log.get('held')
                and q['archive']==chain.tip and q['reconciliation']==chain.state_commitment(),'unreconciled')
        votes(reviewers,proof,'stop')
        log['stopped']=True
    else:require(False,'unadmitted act')
    a['nonce']+=1
    return True

def panel_reviewers(cfg,c):
    from .opening_restoration import reviewers
    current=reviewers(c,cfg['panel_recovery']['review']['authorities'])
    require(not c.get('absent_reviewers') or len(current)==4,'full denominator')
    return current
