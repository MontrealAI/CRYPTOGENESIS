"""A signed common-basis experiment and three controls. All disposable keys under one controller."""
import json,sys,shutil,tempfile,zipfile
from pathlib import Path
from rehearse import *

def short():
    return dict(ref='RISK',unavailable=1,notice='both-parties-TEST',
          remedy='article-10',priority='exclusive-first',arrears=1000000,external='exclusive-F16')
def cure(l):
    return dict(ref='RISK',notice=digest('arrears',short()),restored=1,through=l.tip,
         external='exclusive-F16',authority='competent-disposition-TEST')

def trace(home,mode,create):
    path=home/mode
    if create:
        path.mkdir()
        y=Lab(mode)
        save(path/'seal.json',y.seal)
        l=y.l
    else:
        l=Potential(read(path/'seal.json'),crypto())
    origin=l.chain_id
    require(l.state['potential']['market']==mode,'wrong book')
    rows=[record(l)]
    def nextblock(a,d,roles):
        target=path/f'{l.height+1:03}.json'
        if create:
            req=y.transfer(*d) if a=='transfer' else y.act(a,d,roles)
            pkt=y.packet(req)
            save(target,pkt)
        else:pkt=read(target)
        tx=pkt['block']['body']['transactions'][0]['body']
        if a!='transfer':require(tx==reqbody(l,a,d),'recorded action differs')
        else:require(tx['actor']==d[0] and tx['payload']['to']==d[1] and tx['payload']['amount']==d[2],'wrong transfer')
        l.commit(pkt)
        rows.append(record(l,pkt['block']['body']['transactions'][0]))
        return pkt
    rejected={}
    def reject(name,fn,expected=None):
        before=record(l)
        try:fn()
        except (ValueError,FileNotFoundError) as exc:
            detail=str(exc) if isinstance(exc,ValueError) else 'archive unavailable'
            require(expected is None or expected in detail,name+': '+detail)
            require(record(l)==before,'rejection changed state')
            rejected[name]=detail
        else:raise ValueError('unexpected success '+name)
    def signed(name,a,d,roles,reason):
        target=path/(name+'.json')
        if create:save(target,y.act(a,d,roles))
        item=read(target);msg=item['body']
        require(msg==reqbody(l,a,d),'stale test '+name)
        l._check(item['approvals'],'act',msg,roles)
        reject(name,lambda:l.prepare_block([item]),reason)
    def pin_recover(h):
        # Destroy the in-memory ledger. Recover from a surviving copy under the previously retained checkpoint.
        nonlocal l
        pin=l.tip
        if create:del y.l
        del l
        with tempfile.TemporaryDirectory() as folder:
            archive=Path(folder)
            files=['seal.json']+[f'{i:03}.json' for i in range(1,h+1)]
            for file in files:shutil.copyfile(path/file,archive/file)
            l=recover(archive,h,origin,pin,crypto())
            reject('truncated-'+str(h),lambda:recover(archive,h-1,origin,pin,crypto()),'last confirmed')
            (archive/'001.json').unlink()
            reject('missing-record-'+str(h),lambda:recover(archive,h,origin,pin,crypto()),'archive unavailable')
        if create:y.l=l
        require(record(l)['root']==rows[-1]['root'],'rebuilt checkpoint differs')
    if mode=='common':signed('premature','reserve',terms('RISK'),BORDER,'decision interval')
    nextblock('reserve',terms('SEC'),BORDER)
    nextblock('earn',delivery('SEC'),VERIFY)
    nextblock('settle',settle('SEC'),EXEC)
    nextblock('transfer',('Supplier','Buyer',2300),[])
    if mode!='common':
        signed('ineligible','reserve',terms('RISK',mode),BORDER,'necessity or coverage failed')
        signed('swapped-basis','reserve',terms('RISK'),BORDER,'different source')
        nextblock('stand-down',screening(mode),EXEC+['Buyer','Supplier'])
        signed('repeat','reserve',terms('RISK',mode),BORDER,'negative decision closed')
        require(l.state['potential']['issued']['FRONTIER']==0 and
            'RISK' not in l.state['potential']['claims'] and balance(l)['Buyer']==2300,'wrong stand-down')
    else:
        for name in ['missing-alternative','optimism','unrelated-exposure','wrong-unit','stale','same-controller',
                     'independent-challenge','double-pledge','unsealed-offset','recipient','reprice']:
            data=terms('RISK')
            e=data['publication']['evidence']
            reason='different source'
            if name=='missing-alternative':del e['book']['quotes'][3]
            if name=='optimism':e['book']['jobs'][3]['proceeds']+=1
            if name=='unrelated-exposure':e['realizations']['H']['terms']='not-F16'
            if name=='wrong-unit':e['realizations']['H']['unit']='other-point'
            if name=='stale':e['through']=12
            if name=='same-controller':e['related'].append('J and H')
            if name=='independent-challenge':e['contrary'].append('identical outside instrument')
            if name=='double-pledge':e['funding']['alreadyPledged']=1
            if name=='unsealed-offset':
                data['publication']['certificate']['offset']=9;reason='unproved economic choice'
            if name=='recipient':data['payee']='Carrier';reason='procurement register'
            if name=='reprice':data['winner']['atoms']+=1;reason='unproved economic choice'
            signed(name,'reserve',data,BORDER,reason)
        signed('incomplete-review','reserve',terms('RISK'),[r for r in BORDER if r!='R3'],'quorum absent')
        signed('silent-party','reserve',terms('RISK'),[r for r in BORDER if r!='Supplier'],'missing distinct approval')
        nextblock('reserve',terms('RISK'),BORDER)
        signed('no-proof','settle',settle('RISK'),EXEC,'settlement refused')
        wrong=delivery('RISK');wrong['prefix'][0]+=1
        signed('incomplete-work','earn',wrong,VERIFY,'performance unproved')
        nextblock('earn',delivery('RISK'),VERIFY)
        signed('earned-release','release',cancel('RISK'),BORDER,'release refused')
        nextblock('shortfall',short(),['Operator'])
        signed('unbacked','settle',settle('RISK'),EXEC,'settlement refused')
        signed('wrong-remedy','reconcile',dict(ref='RISK',decision='competent-disposition-fixture',
                         coveredThrough=l.tip),VERIFY+['Operator'],'discrepancy remains')
        signed('paper-cure','cure',dict(cure(l),restored=0),VERIFY+['Operator'],'coverage not restored')
        nextblock('end-B',{},['F'])
        signed('retired-grant','settle',settle('RISK'),EXEC,'permission no longer effective')
        if create:
            for person in OWNERS:del y.keys[person]
            del y.keys['B']
        pin_recover(8)
        for person in OWNERS:
            alt='Alternate'+person
            d=dict(owner=person,policy=dict(l.public[alt],version=2),basis='prior-consent-same-holder-uncontested-fixture')
            if person=='Owner':
                signed('wrong-holder','restore-owner',dict(d,policy=dict(l.public['AlternateSupplier'],version=2)),
                       EXEC+[alt],'alternate differs')
                signed('review-lost','restore-owner',d,EXEC[:-1]+[alt],'quorum absent')
            nextblock('restore-owner',d,EXEC+[alt])
            if create:y.keys[person]=y.keys[alt]
            require(balance(l)==rows[8]['owners'] and l.state['potential']['escrow']=={'RISK':1000},'holder loss')
        nextblock('transfer',('Buyer','Saver',7),[])
        signed('gap-debit','settle',settle('RISK'),EXEC,'permission no longer effective')
        nextblock('first-G',first(),['F']+GS+EXEC)
        signed('arrears','reapprove',approval('RISK'),GORDER,'new authorization inapplicable')
        nextblock('cure',cure(l),VERIFY+['Operator'])
        signed('no-new-authority','settle',settle('RISK'),EXEC,'permission no longer effective')
        signed('no-quorum','reapprove',approval('RISK'),GORDER[:-1],'quorum absent')
        signed('changed-terms','reapprove',dict(approval('RISK'),original='different'),GORDER,'new authorization inapplicable')
        nextblock('reapprove',approval('RISK'),GORDER)
        nextblock('migrate',dict(schema='receipts-index-v2',previous=l.state_commitment()),['F']+EXEC+OWNERS+G)
        lost=nextblock('settle',settle('RISK'),EXEC)
        pin_recover(19)
        require(l.state['potential']['settlements'][terms('RISK')['effect']]==19,'lost receipt')
        reject('lost-reply-retry',lambda:l.commit(lost))
        signed('repeat-payment','settle',settle('RISK'),EXEC,'absent or final obligation')
        signed('repeat-order','reserve',terms('RISK'),GORDER,'duplicate obligation')
        nextblock('destroy',dict(owner='Supplier',amount=1,consent='permanent-unencumbered-owner-only'),['Supplier'])
        require(balance(l)==dict(Owner=OPEN,Supplier=1002698,Buyer=1292,Carrier=2,Saver=7),'unexpected balances')
    result=dict(mode=mode,history=rows,origin=origin,head=l.tip,refused=rejected)
    if create:
        y.thread.shutdown()
        save(path/'index.json',result)
    require(canonical(read(path/'index.json'))==canonical(result),'wrong history')
    return dict(mode=mode,blocks=l.height,refusals=len(rejected),issued=l.state['potential']['issued'],
          available=rows[-1]['available'],live=rows[-1]['live'],end=balance(l),head=l.tip,origin=origin)
def generate(folder):
    for mode in MODES:
        x=trace(folder,mode,True)
        print(mode,x['blocks'],x['refusals'],flush=True)
if __name__=='__main__':
    out=ROOT/'histories.zip'
    require(not out.exists(),'destination exists')
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td)
        generate(tmp)
        with zipfile.ZipFile(out,'x',zipfile.ZIP_DEFLATED) as z:
            for f in sorted(tmp.rglob('*.json')):z.write(f,f.relative_to(tmp))
