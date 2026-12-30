/* Isolated TEST decision support. No keys, signature requests or network access. */
(function(root){
  'use strict';
  const VERSION = 'operating-test/7';
  // Each row carries the stable workflow number, references and purpose. The
  // numeric position is immaterial. A route is a prerequisite, never a grant.
  const rows = [
    ['W01','strategy','2.3 2.4 7.9 7.10 15.4','T01',
      'Decide strategy','Choisir une orientation',
      'Compare costs, liabilities and credible alternatives. Review the exact effect and evidence before personal assent.',
      'Comparez les coûts, les engagements et les autres options crédibles. Vérifiez l’effet précis et les preuves avant de consentir.'],
    ['W02','consequential','7.12 7.13 8.7 8.10 17.8','T03 T04',
      'Create an office','Créer une fonction',
      'Check whether an existing office can serve. Separate creation, appointment and activation. A title alone carries no vote.',
      'Vérifiez si une fonction existante suffit. Distinguez la création, la nomination et l’activation. Un titre seul ne donne aucun vote.'],
    ['W03','addition','7.11 8.6 9.3 9.4','T03',
      'Appoint a Governor','Nommer un gouverneur',
      'Verify a prospective addition, consent, eligibility, possession and independence. Reopen affected votes. Route any linked policy change separately.',
      'Vérifiez l’ajout prospectif, le consentement, l’admissibilité, la possession et l’indépendance. Rouvrez les votes touchés. Traitez à part tout changement de politique lié.'],
    ['W04','initial','9.18 13.2 21.3 D2.1 D2.3 D5.9','T08',
      'Verify the opening continuity plan','Vérifier le plan de continuité initial',
      'Check the prior instrument, all owners, accepted successors, independent panels, witnesses, custody and possession before relying on the plan.',
      'Vérifiez l’acte antérieur, tous les propriétaires, les successeurs consentants, les comités indépendants, les témoins, la garde et la possession avant de vous fier au plan.'],
    ['W05','consequential','9.15 12.2 12.6 17.3','T05',
      'Change a spending limit','Modifier un plafond de dépenses',
      'Show funded exposure across mandates including fees. Obtain distinct assent, independent review and all affected operator, custody and rights approvals.',
      'Montrez les engagements financés de tous les mandats, frais compris. Obtenez les accords distincts, l’examen indépendant et les autorisations d’exploitation, de garde et des titulaires touchés.'],
    ['W06','debit','6.3 9.16 9.17 12.2 12.3 12.6 D7.4','T02 T05 T06 T14',
      'Settle an earned claim','Régler une créance acquise',
      'Match the original claim, installment, fee, reservation and current custody. When a vote is unavailable, only an explicitly preserved, still-valid ministerial effect may proceed. Check the original receipt first.',
      'Vérifiez la créance, le versement, les frais, la provision et la garde. Si le vote est impossible, seul un acte d’exécution explicitement préservé et toujours valide peut suivre son cours. Vérifiez d’abord le reçu initial.'],
    ['W07','strategy','7.3 7.4 10.4','T19',
      'Veto or suspend','Opposer un veto ou suspendre',
      'Identify the precise act. Preserve unrelated rights and debts. Resumption after suspension needs fresh authority and permits.',
      'Identifiez l’acte précis. Préservez les droits et les dettes sans rapport. Après suspension, exigez une nouvelle autorisation et de nouveaux permis.'],
    ['W08','vote','8.3 8.11 9.1 9.2 9.3','T03 T04',
      'Vote or recuse','Voter ou se récuser',
      'Check the current full roster and each conflict. Count only one eligible vote per seat. Recheck terms, evidence and expiry.',
      'Vérifiez la liste complète en vigueur et chaque conflit. Comptez au plus un vote admissible par siège. Revérifiez les modalités, les preuves et l’échéance.'],
    ['W09','activate','9.16 9.17 19.2','T06',
      'Constitute the first Governor body','Constituer le premier collège des gouverneurs',
      'Verify the opening roster and capacity to act. At one certified boundary retire any temporary authorization, cancel unused permits and carry claims forward.',
      'Vérifiez la composition initiale et la capacité d’agir. Au même point certifié, retirez toute autorisation temporaire, annulez les permis inutilisés et reportez les créances.'],
    ['W10','gap','9.5 9.16 9.17 9.18 D2.3 D5.9 D9.3','T07',
      'Maintain continuity before the first quorum','Maintenir la continuité avant le premier quorum',
      'Check the surviving independent plan and its expiry. Restoration cannot renew spending powers. No Governor body has yet been constituted.',
      'Vérifiez le plan indépendant encore valide et son échéance. Le rétablissement ne renouvelle aucun pouvoir de dépenser. Le collège n’a jamais été constitué.'],
    ['W11','restore','8.1 9.4 9.5 9.6 9.7 9.8 9.9 9.10 9.11 9.12 9.13 9.14 9.17 Q26 R317-01','T11',
      'Restore seats and recheck capacity','Rétablir des sièges et revérifier la capacité',
      'After ordinary alternates, replace only the number of permanent losses needed to reach the full threshold. Recheck the plan, Founder assent, both panels and independent findings. Count availability and fresh votes separately.',
      'Après les suppléances ordinaires, ne comblez que les vacances permanentes nécessaires au seuil complet. Revérifiez le plan, l’accord du fondateur, les deux comités et les conclusions indépendantes. Distinguez disponibilité et nouveaux votes.'],
    ['W12','intake','10.1 10.2 10.3 10.4 12.3 D5.6','T09',
      'Report a loss or challenge a decision','Signaler une perte ou contester une décision',
      'Use protected intake without missing credentials. Request a case reference and assignment within seven days, weekly updates and reasons or escalation within thirty days. Intake grants no power.',
      'Utilisez la voie protégée sans les justificatifs perdus. Demandez une référence et une attribution sous sept jours, des nouvelles hebdomadaires et des motifs ou un renvoi sous trente jours. Le dépôt ne donne aucun pouvoir.'],
    ['W13','hold','D6.1 D6.3 D6.5 D6.6 D6.7 D6.8','T10',
      'Review a disputed recovery','Examiner un rétablissement contesté',
      'Check the event, generation, single pause, ruling, certified height count, elapsed time and earlier legal deadline. Only independent bodies decide the dispute.',
      'Vérifiez l’événement, la génération, la pause unique, la décision, les hauteurs certifiées, le temps écoulé et l’échéance légale antérieure. Seules les instances indépendantes tranchent.'],
    ['W14','owner','4.4 5.1 D5.5 D5.7 D9.2','T08 T11',
      'Restore account access','Rétablir l’accès au compte',
      'Check the owner’s policy, independent proof and replacement credentials. Retire old access and renew recovery coverage. Keep office and account separate.',
      'Vérifiez la politique du propriétaire, la preuve indépendante et les justificatifs de remplacement. Révoquez l’ancien accès et renouvelez la protection. Distinguez fonction et compte.'],
    ['W15','owner','5.2 5.5 6.3 19.4','T12 T13 T14 T15',
      'Pay and verify','Payer et vérifier',
      'Check network, recipient, amount, fees and terms before local approval. Retain the reference and verify finality independently. Reconcile any uncertain outcome.',
      'Vérifiez réseau, bénéficiaire, montant, frais et modalités avant tout accord local. Gardez la référence et vérifiez la finalité indépendamment. Rapprochez tout résultat incertain.'],
    ['W16','owner','12.7 15.1 15.3 15.5 15.6','T16 T17',
      'Delegate to an agent','Déléguer à un agent',
      'Limit tasks, recipients, expiry, revocation and downstream effects. All copies share one fee-inclusive limit.',
      'Limitez les tâches, les bénéficiaires, la durée et les effets indirects. Prévoyez la révocation. Toutes les copies partagent un plafond unique, frais compris.'],
    ['W17','technical','8.4 15.6 19.4 19.5','T18',
      'Replace a host or signer','Remplacer un hôte ou un signataire',
      'Verify seat identity, exclusive control, prior history, witness freshness, costs and shutdown responsibility. Escalate any membership change.',
      'Vérifiez l’identité du siège, le contrôle exclusif, l’historique, la validité des témoins, les coûts et la responsabilité d’arrêt. Soumettez tout changement de composition à la procédure applicable.'],
    ['W18','amend','9.15 17.4 17.5 18.2 18.4 18.7 18.11','T19',
      'Assess an amendment','Examiner une modification',
      'Use the predecessor’s full notice and ratification rules. Check protected rights, independent review, validator ratifiers, all affected consents and the exact activation boundary.',
      'Appliquez toutes les règles antérieures de préavis et de ratification. Vérifiez les droits protégés, l’examen indépendant, les validateurs ratificateurs, les consentements concernés et le point d’activation exact.'],
    ['W19','technical','20.2 20.3 21.1 21.2 21.6','T20',
      'Assess release readiness','Évaluer la préparation de la version',
      'Match exact sources, register, origin, installed software, dependencies and independent evidence. Keep adoption, commissioning and opening separate.',
      'Faites correspondre sources exactes, registre, origine, logiciel installé, dépendances et preuves indépendantes. Distinguez adoption, mise en service et ouverture.']
  ];
  const workflows=rows.map(([id,route,refs,trials,en,fr,req,exigence])=>Object.freeze({
    id,route,clauses:Object.freeze(refs.split(' ')),trials:Object.freeze(trials.split(' ')),
    label:Object.freeze([en,fr]),guidance:Object.freeze([req,exigence])
  }));
  function count(n){return Number.isSafeInteger(n)&&n>=0}
  function quorum(n){return count(n)&&n>0 ? Number(2n*BigInt(n)/3n+1n) : null}
  function atoms(x){return typeof x==='string' && /^(0|[1-9][0-9]*)$/.test(x)}
  function exposure({amount,fee,limit,used='0',reserved='0'}={}){
    if(![amount,fee,limit,used,reserved].every(atoms)||amount==='0')
      return {total:null,remaining:null,code:'INVALID_AMOUNT'};
    const total=BigInt(amount)+BigInt(fee), left=BigInt(limit)-BigInt(used)-BigInt(reserved)-total;
    return {total:String(total),remaining:String(left),code:left<0n?'EXCEEDS_LIMIT':'OK'};
  }
  // Permanent losses can trigger exceptional restoration. Recusals and
  // temporary exclusions constrain today's decision, never the fill count.
  function counts({full,stricter=0,permanent,alternates=0,excluded=0}={}){
    if(![full,stricter,permanent,alternates,excluded].every(count)||full===0||
       stricter>full||permanent>full||alternates>permanent)return null;
    const threshold=Math.max(quorum(full),stricter);
    const structural=full-(permanent-alternates);
    if(excluded>structural)return null;
    return {threshold,structural,shortfall:Math.max(0,threshold-structural),available:structural-excluded};
  }
  // Illustrative recheck only. A valid condition stipulates every otherwise
  // required fact. No return, panel approval or appointment supplies a vote.
  function illustration(facts){
    const invalid={code:'INVALID_ROSTER',authority:false,finality:false};
    if(!facts||typeof facts!=='object')return invalid;
    const x=counts(facts);
    const {requested,condition,returned=0,yes=0,excluded=0}=facts;
    if(!x||![requested,returned,yes].every(count)||requested>facts.full||returned>excluded)return invalid;
    const recognized=['never','first_G','disproved','combined','pool_missing','common_loss',
      'revive_B','valid','rechecked','gap','post_G_fresh','single_G','single_reviewers'];
    if(!recognized.includes(condition))return invalid;
    let disposition;
    if(condition==='never')disposition='no_prior_body';
    else if(condition==='first_G'||condition==='disproved')disposition='reassess';
    else if(!x.shortfall)disposition='no_trigger';
    else if(requested!==x.shortfall)disposition='wrong_count';
    else if(condition==='combined')disposition='one_body_only';
    else if(['pool_missing','common_loss','revive_B'].includes(condition))disposition='safeguard_hold';
    else disposition='repaired';
    const filled=disposition==='repaired'?x.shortfall:0;
    const availableNow=x.available+filled+returned;
    if(yes>availableNow)return invalid;
    const voteTest=availableNow<x.threshold?'capacity_short':yes<x.threshold?'votes_short':'votes_met';
    return {...x,disposition,filled,availableNow,voteTest,authority:false,finality:false};
  }
  const absences = new Set(['unavailable','expired','vacant','unproved','recused','suspended']);
  const permanent = new Set(['death','permanent-incapacity','irrevocable-resignation']);
  function capacity({body,constituted,alternatesExhausted,seats,stricter=0}) {
    const invalid = {code:'INSUFFICIENT_ROSTER_EVIDENCE',authority:false};
    if(!['governors','reviewers'].includes(body) || !Array.isArray(seats) ||
       typeof constituted!=='boolean' || typeof alternatesExhausted!=='boolean' ||
       !count(stricter) || stricter>seats.length) return invalid;
    if(!constituted) return {code:'NEVER_CONSTITUTED',authority:false,trigger:false};
    if(!seats.length) return invalid;
    const ids=new Set();
    let available=0, qualified=0;
    for(const r of seats){
      if(!r || typeof r.id!=='string'||!r.id.trim()||ids.has(r.id)||r.id!==r.id.trim())return invalid;
      ids.add(r.id);
      if(r.state==='serving')available++;
      else if(permanent.has(r.state)){
        if(typeof r.established!=='boolean')return invalid;
        if(r.established)qualified++;
      } else if(!absences.has(r.state)) return invalid;
    }
    const {threshold,structural,shortfall}=counts({full:seats.length,stricter,permanent:qualified,
      excluded:seats.length-qualified-available});
    const trigger=alternatesExhausted && shortfall>0;
    return {body,full:seats.length,threshold,structural,shortfall,available,qualified,trigger,authority:false,
            code:available>=threshold?'THRESHOLD_POSSIBLE':!alternatesExhausted?'CHECK_ALTERNATES':
                 trigger?'EXAMINE_EXCEPTIONAL_ROUTE':'DEPENDENT_DECISIONS_HELD'};
  }
  function confirmationDay(published,notified){
    if(!count(published)||!count(notified))return null;
    return Math.floor(Math.max(published,notified)/86400)+15;
  }
  // Compare each cap and the aggregate. A covered amount confers no authority.
  function installment({amount,fee,principal,feeRoom}={}){
    const reasons=[];
    if(![amount,fee,principal,feeRoom].every(atoms)||amount==='0')reasons.push('INVALID_AMOUNT');
    else{
      if(BigInt(amount)>BigInt(principal))reasons.push('PRINCIPAL_EXCEEDED');
      if(BigInt(fee)>BigInt(feeRoom))reasons.push('FEE_EXCEEDED');
      if(BigInt(amount)+BigInt(fee)>BigInt(principal)+BigInt(feeRoom))reasons.push('GROSS_EXCEEDED');
    }
    return {reasons,authority:false};
  }
  const phases={
    founding:['Founding authorization within its admitted scope','Autorisation fondatrice dans son champ admis'],
    gap:['Founding authority ended before the first quorum','Autorisation fondatrice échue avant le premier quorum'],
    first:['First certified handoff to Governors','Premier transfert certifié aux gouverneurs'],
    ordinary:['Ordinary Governor authority','Pouvoir ordinaire des gouverneurs'],
    lost:['Previously constituted quorum unavailable','Quorum constitué auparavant, désormais indisponible']
  };
  function authorityRoute(phase){
    return phase==='founding'?'founding':phase==='first'||phase==='ordinary'?'governors':'unavailable';
  }
  function explain(id,{phase,seats=0,conflicted=0,yes=0,lang='en',prior=false,preserved=false,body='governors'}={}){
    const f=lang==='fr'?1:0,w=workflows.find(x=>x.id===id),holds=[],codes=[];
    const stop=(code,en,fr)=>{codes.push(code);holds.push(f?fr:en)};
    if(!w)throw new RangeError('UNKNOWN_WORKFLOW');
    const {route}=w, inst=authorityRoute(phase), first=['gap','founding'].includes(phase);
    let threshold=null;
    const requirements=[w.guidance[f]];
    if(!Object.hasOwn(phases,phase))stop('UNKNOWN_PHASE','Unknown authority state.','État d’autorité inconnu.');
    if(![seats,conflicted,yes].every(count)||conflicted>seats||yes>seats-conflicted)
      stop('INVALID_ROSTER','Recheck seats, conflicts and eligible votes.','Revérifiez les sièges, les conflits et les votes admissibles.');
    if(['consequential','debit','vote','amend'].includes(route)){
      if(route==='debit'&&prior===true&&(['ordinary','first','founding'].includes(phase)||(phase==='lost'&&preserved===true))){
        requirements.push(f?'Vérifiez la portée exacte, la validité et le justificatif de la permission antérieure.':'Check scope, current validity and evidence for the original authority.');
      }else if(inst==='unavailable'||(route==='vote'&&first))
        stop('NO_AUTHORITY','No valid ongoing authority for this institutional act.','Aucune autorisation en vigueur pour cet acte institutionnel.');
      else if(inst==='governors'){
        threshold=quorum(seats);
        if(!threshold||yes<threshold)stop('QUORUM_MISSING','Full-body threshold unmet.','Seuil du collège complet non atteint.');
      }else{
        requirements.push(f?'Retrouvez l’autorisation antérieure exacte. Aucun vote fictif.':'Verify the exact prior authorization. No assumed votes.');
        if(route==='amend')stop('PRIOR_RULE_REQUIRED','Only an express, narrowly scoped predecessor route could permit this.','Seule une voie antérieure explicite et précise pourrait le permettre.');
      }
    }
    if(route==='activate' && (!first||!quorum(seats)||seats-conflicted<quorum(seats)))
      stop('FIRST_BODY_UNAVAILABLE','Verify first constitution and genuine operational capacity.','Vérifiez la première constitution et la capacité réelle d’agir.');
    if((route==='initial'&&phase!=='founding')||(route==='gap'&&phase!=='gap')||(route==='restore'&&!(body==='reviewers'||(body==='governors'&&phase==='lost'))))
      stop('WRONG_PHASE','This route belongs to a different phase.','Cette voie relève d’une autre phase.');
    if(route==='restore'&&body==='reviewers'){
      requirements.push(f?'Seul le plan propre aux examinateurs déjà constitués peut rétablir leurs sièges. Aucun vote des gouverneurs ou des examinateurs visés ne compte.':'Use only the previously constituted reviewers’ own seat restoration plan. Count no Governor or affected reviewer vote.');
      if(yes!==0)stop('UNREQUESTED_VOTE','Record the two independent panels separately.','Consignez les deux comités indépendants séparément.');
    }
    const authority=Object.hasOwn(phases,phase)?phases[phase][f]:'—';
    return {title:w.label[f],requirements,holds,codes,clauses:w.clauses,trials:w.trials,threshold,status:codes.length?'HOLD':'REVIEW',authority};
  }
  // Bounded fixture profiles only. The ledger derives these inputs from its
  // certified predecessor. The web interface has no signing capability.
  const actions={
    // The signed restoration extension derives the actual roster and
    // signers from the predecessor. None are inferred from ordinary roles.
    ...Object.fromEntries(['reviewplan','reviewrevoke','reviewqueue','reviewnotice','reviewchallenge',
      'reviewjudgment','reviewappeal','reviewinstall','reviewrestart',
      'reviewavailability','reviewreturn','reviewrecuse','reviewalternate','reviewdissent'].map(action=>
      [action,['reviewer-restoration','W11','separate-review-plan','','']])),
    open:['origin','W04','Founder+founding','review','founder operator witness identity hearing appeal'],
    appoint:['addition','W03','Founder','review','founder incoming'],
    terminate:['retire','W09','Founder','','founder'],
    mandate:['consequential','W05','institution','review','operator payer provider'],
    reuse:['consequential','W05','institution','review','operator payer provider'],
    reissue:['consequential','W05','institution','review','operator payer provider'],
    authorize:['consequential','W05','institution','review','operator payer provider'],
    revoke:['consequential','W05','institution','review','operator payer'],
    intervene:['reserved','W07','Founder','','founder'],
    earn:['routine','W06','standing','','operator provider examiner'],
    settle:['routine','W06','standing','','operator payer'],
    discharge:['consequential','W06','institution','review','operator payer'],
    // One named provider is the subject. The protected record remains off ledger.
    casecontest:['verification','W12','scoped-referral','','operator'],
    casewithhold:['consent','W12','custody-objection','','payer'],
    caseconsent:['consent','W12','withdraw-objection','','payer'],
    casereconcile:['verification','W12','original-receipt','','examiner'],
    casenotice:['notice','W12','delivery','','witness'],
    casefile:['intake','W12','receipt','','witness'],
    caseassign:['assignment','W12','assignment','','witness'],
    casestatus:['status','W12','status','','witness'],
    casehold:['protection','W12','effect-hold','review',''],
    casehearing:['finding','W12','hearing','','hearing'],
    caseappeal:['resolution','W12','appeal','','appeal'],
    freeze:['protection','W12','continuity','review','witness identity'],
    restore:['continuity','W14','continuity','review','identity witness incoming'],
    renew:['continuity','W10','continuity','review','founder witness identity'],
    governorvacancies:['availability','W11','evidence','','witness identity examiner'],
    loss:['availability','W11','evidence','review','witness identity'],
    return:['availability','W11','evidence','review','witness identity'],
    owner:['routine','W15','owner','','personal'],
    grant:['delegation','W16','owner','','personal agent1 agent2'],
    delegated:['routine','W16','agent','','agent'],
    withdraw:['revocation','W16','owner','','personal'],
    publish:['proposal','W18','Founder','','founder operator witness'],
    ratify:['constitutional','W18','amendment','review ratifiers','founder operator witness'],
    activate:['constitutional','W18','amendment','review ratifiers','founder operator witness'],
    strategy:['reserved','W01','Founder','','founder'],
    observe:['technical','W19','evidence','','operator']
  };
  function requirements({action,phase,counts,payer,target,agent,amounts,opens,mirrored,preserved,reused,cases=[]}){
    if(action==='settle'||action==='discharge'){
      const reasons=paymentReasons(cases);
      if(reasons.length)return {code:reasons.join('+'),reasons};
    }
    if(!Object.hasOwn(actions,action)||!Object.hasOwn(phases,phase))return {code:'UNKNOWN_RULE'};
    const [kind,workflow,mode,bodies,people]=actions[action], route=authorityRoute(phase);
    const roles=people.split(' ').filter(Boolean).map(x=>x==='payer'?payer:x==='agent'?agent:x);
    const groups=bodies.split(' ').filter(Boolean);
    let capacity=mode;
    if(action==='open'){
      const seats=counts.governors??0;
      if(phase==='ordinary'&&seats===4){
        groups.push('governors');
        capacity='Founder+governors';
      }else if(phase!=='founding'||![0,2].includes(seats))return {code:'INVALID_OPENING'};
    }
    if(['caseconsent','casewithhold'].includes(action)&&!['treasury','frontier','security','ecosystem'].includes(payer))
      return {code:'NO_CUSTODY_ROUTE'};
    if(action==='appoint' && opens){
      roles.push('operator','witness');
      capacity='appointment+automatic-handoff';
    }
    if(action==='publish' && mirrored)roles.push('examiner');
    if(mode==='institution'||mode==='amendment'){
      if(route==='unavailable')return {code:'NO_AUTHORITY'};
      if(mode==='amendment'&&route!=='governors')return {code:'PRIOR_RULE_REQUIRED'};
      if(route==='governors')groups.push('governors');
      if(action==='reuse'){
        if(!reused||route!=='governors')return {code:'NO_MATCHING_ASSENT'};
      }else if(!roles.includes('founder'))roles.push('founder');
      capacity='Founder+'+route;
    }
    if(mode==='effect-hold'){
      if(route==='governors')groups.push('governors');
      else if(['gap','founding'].includes(phase))groups.push('cert','confirm');
      else return {code:'NO_AUTHORITY'};
      capacity=route==='governors'?'ordinary-effect-hold':'initial-effect-hold';
    }
    if(mode==='continuity'){
      if(action==='restore' && target!=='founder'){
        roles.push('backup-'+target);
        roles.push('operator');
      }
      if(['gap','founding'].includes(phase)){
        groups.push('cert','confirm');
        capacity='initial-continuity';
      }else if(route==='governors'){
        groups.push('governors');
        capacity='ordinary-continuity';
      }else return {code:'NO_AUTHORITY'};
    }
    if(mode==='standing'&&route==='unavailable'){
      if(phase!=='lost'||action!=='settle'||preserved!==true)return {code:'NO_AUTHORITY'};
      capacity='prior-independent-execution';
    }
    const thresholds={};
    for(const group of groups){
      thresholds[group]=quorum(counts[group]);
      if(!thresholds[group])return {code:'NO_ELECTORATE'};
    }
    if(amounts){
      const r=exposure(amounts);
      if(r.code!=='OK')return {code:r.code};
    }
    return {code:'OK',kind,workflow,capacity,roles:roles.sort(),thresholds};
  }
  // A previous closing height is terminal. The first satisfying height
  // is inclusive. The caller supplies authenticated, contiguous observations.
  function decisionWindow({before,last,ruling,minimum,interval,deadline,upheld,observations}){
    if(![before,last,ruling,minimum,interval,deadline].every(count)||before>last||ruling<before||
       !minimum||!interval||!Array.isArray(observations)||typeof upheld!=='boolean')
      return {code:'INVALID_WINDOW'};
    if(!upheld)return {code:'DENIED',close:null};
    let prev=0,close=null;
    for(let i=0;i<observations.length;i++){
      const elapsed=observations[i],height=ruling+i+1;
      if(!count(elapsed)||elapsed<prev||!count(height))return {code:'TIME_UNPROVEN',close:null};
      if(elapsed>deadline)return {code:'LEGAL_EXPIRY',close:height-1};
      if(i+1>=Math.max(minimum,last-before)&&elapsed>=interval){
        close=height;
        return {code:i===observations.length-1?'LAST_ELIGIBLE':'CLOSED',close};
      }
      prev=elapsed;
    }
    return {code:observations.length?'OPEN':'AWAIT_NEXT_HEIGHT',close};
  }
  // The caller provides the certified cases for the selected effect. Missing
  // evidence cannot be read as clearance. No output supplies a debit permit.
  function paymentReasons(rows){
    if(!Array.isArray(rows))return ['UNKNOWN_CASE_STATE'];
    const reasons=new Set();
    for(const row of rows){
      if(!row||!Array.isArray(row.material)||typeof row.withheld!=='boolean'||
         typeof row.held!=='boolean'||!(row.prior===null||typeof row.prior==='string'&&row.prior.length))
        return ['UNKNOWN_CASE_STATE'];
      if(row.withheld)reasons.add('CUSTODY_CONSENT_WITHHELD');
      if(row.material.length)reasons.add('MATERIAL_DISPUTE');
      if(row.prior)reasons.add('PRIOR_EFFECT_UNCERTAIN');
      if(row.held)reasons.add('EFFECT_UNDER_REVIEW');
    }
    return Array.from(reasons).sort();
  }
  root.OmegaRules=Object.freeze({version:VERSION,counts,illustration,capacity,confirmationDay,installment,paymentReasons,workflows:Object.freeze(workflows),quorum,atoms,exposure,authorityRoute,explain,requirements,decisionWindow});
})(globalThis);
