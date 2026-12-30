'use strict';
// Closed TEST preflight. Only a trusted verifier may populate the snapshot.
// This module neither verifies signatures nor emits a permit, vote or transaction.
require('./rules.js');
const R = globalThis.OmegaRules;
const edition = 'ec014c285cc6d027032bebac26a2057db791bb56eba25cd7014383c3a7e3b843';
const routes = {
  strategy: ['W01','7.2 7.7 7.9 7.10'],
  createOffice: ['W02','7.12 7.13 8.7 17.8'],
  addSeat: ['W03','7.11 8.6 9.4'],
  veto: ['W07','7.3 7.8'],
  suspend: ['W07','7.4 12.3'],
  sameHolder: ['W14','9.13 9.14 9.18 D5.5 D5.7 D5.9'],
  restoreBody: ['W11','8.1 9.4 9.5 9.6 9.7 9.8 9.9 9.10 9.11 9.12 9.13 9.14 9.17 Q26 R317-01'],
  firstBook: ['W04','D2.1 D2.2 D2.3 13.2 21.3'],
  renewal: ['W10','D2.3 D2.4 D9.3'],
  repair: ['W10','D5.9 D9.2 D9.3'],
  accession: ['W04','D2.4 D3.1 D3.2 D3.3 D5.9 D9.1'],
  stewardshipDebit: ['W06','D4.1 D4.2'],
  hold: ['W12','10.2 9.18'],
  continuityHold: ['W13','D6.1 D6.5 D6.6 D6.9 D6.10 D6.11'],
  disposition: ['W13','D6.2 D6.3 D6.6 D6.12'],
  hearing: ['W12','10.3 10.4 D6.2'],
  appeal: ['W12','10.3 10.4 D6.2'],
  ratification: ['W18','17.4 18.1 18.2 18.3 18.5 18.6 18.7'],
  activation: ['W18','18.2 18.4 18.7 18.8 18.9 18.10 18.13']
};
const safe = n => Number.isSafeInteger(n) && n >= 0;
const id = x => typeof x==='string' && x.trim().length>0;
const pin = x => typeof x==='string' && /^[a-f0-9]{64}$/.test(x);
const {createHash}=require('node:crypto');
function bindingFor(request,contextPin) {
  if(!pin(contextPin))throw new Error('Missing verified context commitment');
  const terms=Object.keys(request).filter(k=>k!=='binding').sort().map(k=>[k,request[k]]);
  if(!terms.every(([,v])=>id(v)))throw new Error('Use exact nonempty strings');
  return createHash('sha256').update(JSON.stringify(['prerequisites/1',edition,R.version,contextPin,terms])).digest('hex');
}
const result = {edition,version:R.version,authority:false,finality:false};
function inspect(request, snapshot) {
  try { return examine(request,snapshot); }
  catch { return {...result,status:'HOLD',reasons:['MALFORMED_FACTS']}; }
}
function examine(x,s) {
  if(!x || !s || !Object.hasOwn(routes,x.kind) || typeof x.kind!=='string')
    return {...result,status:'HOLD',reasons:['UNSUPPORTED_ACTION']};
  const [workflow,refs]=routes[x.kind], w=R.workflows.find(row=>row.id===workflow);
  const checks=new Set(), bodies=new Set(), reasons=new Set(), tallies={};
  const check=names=>names.split(' ').forEach(v=>checks.add(v));
  const group=(...names)=>names.forEach(n=>bodies.add(n));
  const need=(yes,code)=>{ if(yes!==true) reasons.add(code); };
  const phase=s.phase, pre=['gap','founding'].includes(phase);
  const route=R.authorityRoute(phase);
  const gov=()=>{group('governors'); need(route==='governors','FUNCTIONING_GOVERNORS_REQUIRED');};
  const pair=()=>{group('certification','confirmation');check('panelsEnrolled disjointPanels affectedMembersExcluded');};
  const scoped=scope=>{
    need(phase==='founding' && Array.isArray(s.foundingScopes) && s.foundingScopes.includes(scope),
         'OUTSIDE_FOUNDING_SCOPE');
    check('activeUndisputedFounder distinctFoundingApproval independentBenefitFinding');
    need(s.founderInterested===false && s.relatedBenefit===false,'FOUNDER_INTEREST');
  };
  const continuity=scope=>{
    if(!pre) return gov();
    need(Array.isArray(s.planScopes) && s.planScopes.includes(scope),'PLAN_SCOPE_REQUIRED');
    need(safe(s.planFrom) && safe(s.planThrough) && s.planFrom<=s.height && s.height<=s.planThrough,
         'PLAN_OUT_OF_FORCE');
    pair();
    check('originBoundPlan approvedBeforeNeed independentReviewAvailable');
  };
  const book=()=>{
    check('completeBook separateRecovery separateSteward orderedPlans termsAndClocks qualifiedAlternates '+
          'everyRecipientAcceptance everyWitnessAcceptance possession timelyRenewal');
    if(pre)check('gapProtection fiveAllocationPolicies');
    for(const event of ['retirement','death','permanentIncapacity']){
      const list=s.successors?.[event];
      need(Array.isArray(list)&&list.every(id)&&new Set(list).size>=2,'INSUFFICIENT_SUCCESSORS_'+event);
    }
  };
  need(s.edition===edition && pin(x.binding) && s.binding===x.binding && s.kind===x.kind && bindingFor(x,s.contextPin)===s.binding,'RECORD_MISMATCH');
  need(safe(s.height)&&safe(s.through)&&s.height<=s.through,'EXPIRED_OR_UNKNOWN_HEIGHT');
  need(pre||['ordinary','first','lost'].includes(phase),'UNKNOWN_PHASE');
  need(pre ? s.first===null : safe(s.first)&&s.first<=s.height,'INCONSISTENT_HISTORY');
  need(phase==='founding' ? s.retired===null : safe(s.retired)&&s.retired<=s.height,'RETIREMENT_UNPROVEN');
  if(!pre)need(s.retired<=s.first && (phase!=='first'||s.height===s.first),'INCONSISTENT_HISTORY');
  check('verifiedOrigin exactPredecessor currentGeneration scopeAndTerms evidenceVerified '+
        'conflictFinding rightsAndStricterConsents noContradictoryCertificates');
  const fields=x.kind==='restoreBody'?['body','fill','basis']:
    ['strategy','createOffice','addSeat','veto','suspend','sameHolder'].includes(x.kind)?['reference']:
    x.kind==='stewardshipDebit'?['account','recipient','reference','amount','fee']:
    ['accession','continuityHold'].includes(x.kind)?['event']:
    ['ratification','activation'].includes(x.kind)?['classId']:[];
  need(Object.keys(x).every(k=>['kind','binding',...fields].includes(k)) &&
       fields.every(k=>Object.hasOwn(x,k)&&id(x[k])),'UNSUPPORTED_TERMS');
  let exposure=null,restoration=null;
  switch(x.kind){
    case 'strategy':
      check('activeUndisputedFounder authenticDirection accessToInformation noImplicitPower noFinancialEffect');
      break;
    case 'createOffice':
      check('activeUndisputedFounder distinctEstablishment properClass permittedCompetence lawfulAuthority '+
            'rightsConsents noAppointmentOrActivation noDisplacement existingFinality');
      group('review');
      if(pre)scoped('createOffice');else gov();
      break;
    case 'addSeat':
      check('activeUndisputedFounder eligibleAddition incomingAcceptance incomingPossession distinctControl '+
            'competenceAndTerms fundingIfAny independentExamination previousAndFutureRosters updatedThreshold '+
            'prospectiveBoundary renewAffectedVotes ownerOperatorApprovals noCircumvention existingFinality');
      need(s.pureAddition===true && s.outcomeTargeted===false,'STRICTER_PROCEDURE_REQUIRED');
      group('review');
      break;
    case 'veto':
    case 'suspend':
      check('activeUndisputedFounder exactReach coveredDiscretion existingFinality unaffectedRights');
      need(s.vestedOrIndependent===false,'RIGHTS_PRESERVED');
      if(x.kind==='suspend')check('unusedPermitsInvalidated freshResumptionOnly');
      else check('survivesSuccessionUntilLawfullyCleared');
      break;
    case 'sameHolder':
      check('sameHolder identityEvidence independentEventWitness separatePreenrollment incomingPossession '+
            'exclusiveReplacement retiredCredentials noticesAndAppeals noSuccession existingFinality');
      continuity('sameHolder');
      break;
    case 'restoreBody': {
      const result=require('./capacity.cjs').capacity(s.roster);
      // A review body has a distinct constitution record. A prior Governor body
      // cannot be inferred from that record, or vice versa.
      if(pre && x.body==='reviewers'){
        check('separatelyConstitutedReviewBody exactPreGovernorRestorationBasis');
        need(s.planRule==='9.7'&&s.planIndependent===true&&s.prequalified===true,'REVIEWER_PLAN_REQUIRED');
        need(s.foundingUsed===false&&s.selfApproval===false,'NO_SUBSTITUTION');
      }
      check('oneBodyOnly independentObjectionRoute impartialAppeal settledChallenges '+
            'noPendingAuthority protectionsAndClocksPreserved samePhaseOrRefreshed');
      need(s.roster.body===x.body && result.trigger===true && s.roster.constituted===true &&
           (x.body!=='governors'||phase==='lost'),'NO_EXCEPTIONAL_TRIGGER');
      // Permanent vacancies govern the candidate count. A repair is separate
      // from the eligibility and fresh votes required for the underlying act.
      const count=result.shortfall;
      need(safe(count)&&count>0&&count<=result.qualified&&String(count)===x.fill,
           'INSUFFICIENT_OR_EXCESS_FILL');
      if(result.trigger){
        const after=result.available+count;
        restoration={full:result.full,threshold:result.threshold,structural:result.structural,
          shortfall:count,availableBefore:result.available,availableIfRepaired:after,votesSupplied:0,
          dependent:after<result.threshold?'CAPACITY_SHORT':'FRESH_VOTES_REQUIRED'};
      }
      pair();
      check('separatePriorPlan unexpiredPlan eligibleLossProof exactFormerRoster orderedSeats orderedPool '+
            'noIncompatibleMember conditionalAssents incomingAcceptance incomingPossession rightsConsents '+
            'operatorAndCustody unaffectedRestrictions timelyObjectionsResolved noMaterialChange '+
            'samePlanAndTransition currentPredecessor existingFinality retireOutgoing restartPendingVotes');
      if(x.basis==='current')check('activeUndisputedFounder freshAssent');
      else {
        need(x.basis==='advance'&&['vacant','establishedIncapacity','authenticationLoss','authenticationCompromise'].includes(s.holderEvent),
             'CURRENT_ASSENT_REQUIRED');
        check('holderGenerationMatched exactAdvanceAssent eventIndependentlyProven designatedWitness eligibilityResolved');
        need(s.revoked===false&&s.contradiction===false,'PRIOR_ASSENT_BLOCKED');
      }
      const firstDay=R.confirmationDay(s.published,s.notified);
      need(firstDay!==null&&safe(s.confirmationTime)&&BigInt(s.confirmationTime)>=
           BigInt(firstDay)*86400n,'NOTICE_UNPROVEN');
      break;
    }
    case 'firstBook':
      book();
      check('originalFounder preGenesisAuthority firstEffectiveBoundary independentExaminer examinerMandate '+
            'reasonedDetermination allFoundingSignatures');
      if(s.examinerForm==='body')group('examiners');
      else need(s.examinerForm==='individual','EXAMINER_ROUTE_UNKNOWN');
      if(pre) scoped('firstBook'); else gov();
      break;
    case 'renewal':
      book(); check('activeUndisputedFounder');
      if(pre){
        scoped('renewal');
        check('routineUnchangedProtection noContestedDisposition');
      } else gov();
      break;
    case 'repair':
      need(phase==='gap','GAP_ONLY');
      check('sameHolder noNewDesignation priorMaintenanceOnly freshPossession renewedCoverageOrRestrictedGap');
      continuity('repair');break;
    case 'accession':
      book();
      need(['retirement','death','permanentIncapacity'].includes(x.event),'UNSUPPORTED_EVENT');
      check('eventProven orderedRecipient eligibleSuccessor incomingConditionalAssent priorityVerified '+
            'nextBookAtomic predecessorCertifiable displacedPriorityEvidence incomingPossession noImplicitRevival retiredCredentials conflictResolved');
      if(x.event==='retirement')check('activeUndisputedFounder voluntaryRetirement');
      else check('eventWitness');
      continuity('accession');
      if(pre)need(s.planScopes?.includes('nextBook')===true,'NEXT_BOOK_NOT_ADMITTED');
      break;
    case 'stewardshipDebit': {
      gov();
      check('recognizedSteward activeStewardship ownerConsent currentCustody funded noVetoOrSuspension '+
            'priorityPreserved instructionUnspent');
      const t=s.instruction;
      need(t?.reserve===false,'NON_RESERVE_ONLY');
      need(t && ['account','recipient','reference','amount','fee'].every(k=>id(t[k])&&x[k]===t[k]),
           'UNLISTED_OR_CHANGED_PAYMENT');
      need(safe(t?.start)&&safe(t?.end)&&t.start<=s.height&&s.height<=t.end,'STEWARDSHIP_EXPIRED');
      need([s.limit,s.used,s.reserved].every(R.atoms),'INCOMPLETE_EXPOSURE');
      exposure=R.exposure({amount:x.amount,fee:x.fee,limit:s.limit,used:s.used,reserved:s.reserved});
      need(exposure.code==='OK',exposure.code);
      break;
    }
    case 'hold':
      group('review');continuity('hold');
      check('specificAct independentHold noSelfApproval protectedScope reviewAndExpiry');break;
    case 'continuityHold':
      check('eligibleEventWitness credibleDispute exactEventAndCase singlePause originalWindowRecorded '+
            'noSelfApproval preserveLowerPriorities');
      need(['sameHolder','accession'].includes(x.event),'INELIGIBLE_PAUSE_EVENT');
      need(safe(s.start)&&safe(s.last)&&s.start<=s.height&&s.height<=s.last,'UNTIMELY_PAUSE');
      if(phase!=='lost')continuity('continuityHold');
      else {
        pair();
        check('permanentLossEvidence alternatesExhausted priorPauseAssent separatePauseMandate '+
              'holderGenerationMatched noSeatOrSpendEffect');
        const list=s.losses;
        const n=s.governorSeats;
        const min=R.quorum(n);
        const threshold=s.governorThreshold;
        need(min!==null&&safe(threshold)&&threshold>=min&&threshold<=n &&
          Array.isArray(list)&&list.length<=n&&new Set(list.map(q=>q.seat)).size===list.length&&
          list.every(q=>id(q.seat)&&['death','permanentIncapacity','irrevocableResignation'].includes(q.cause))&&
          n-list.length<threshold,'PERMANENT_VACANCIES_INSUFFICIENT');
        check('exactFormerRoster');
      }
      break;
    case 'disposition':
      continuity('disposition');
      check('finalIndependentDecision resolutionWitness appealCompleteOrExpired originalClock '+
            'incompatibleRulingsResolved noAutomaticActivation');break;
    case 'hearing':
    case 'appeal':
      group(x.kind);
      check('priorJurisdiction fairProcess decisionMakersExcluded separateAppeal '+
            'hearingClockReviewed missedDeadlinesEscalated independentJudgment');break;
    case 'ratification':
    case 'activation': {
      group('review','ratifiers');
      check('activeUndisputedFounder unchangedMaterialTerms predecessorProcedure noticeOpportunity '+
            'priorRevisionAndProposal publishedSummary fullTermsAvailable successorProcedureTested '+
            'independentObjectionDisposition affectedOperators custodyAndCounterparties '+
            'guaranteesPreserved exactSuccessor authenticatedTime noSelfAdmission');
      if(pre){
        scoped('amendment');
        need(id(x.classId)&&Array.isArray(s.initialClasses)&&s.initialClasses.includes(x.classId),
             'UNLISTED_AMENDMENT');
        need(s.affectsFounding===false&&s.affectsProtected===false&&s.weakensSafeguards===false,
             'PROTECTED_CHANGE');
      } else gov();
      // Only full UTC-day predecessors are represented by this checklist.
      const n=s.noticeDays;
      need(s.measure==='fullUtcDays'&&safe(n)&&n>0&&typeof s.initialRules==='boolean'&&
           (!s.initialRules||n>=14)&&safe(s.published)&&safe(s.ratificationTime)&&
           BigInt(s.ratificationTime)>=(BigInt(s.published)/86400n+1n+BigInt(n))*86400n,
           'NOTICE_UNPROVEN');
      need(safe(s.activationHeight)&&(x.kind==='activation'?s.activationHeight===s.height:
           s.activationHeight>s.height),'ACTIVATION_BOUNDARY');
      if(x.kind==='activation')check('distinctRatification currentAssents noVetoOrHold uniqueSuccessor '+
          'qualifiedImplementation successorAcceptanceAndRefusal furtherChangeDemonstrated '+
          'atomicMigration obligationsReconciled');
      break;
    }
  }
  // The verifier must mark disqualification on the actual case, including
  // interested members and ineligible alternates. The full roster remains.
  const people=new Set(),controls=new Set();
  const incompatible=s.excludedControllers;
  need(Array.isArray(incompatible)&&incompatible.every(id),'CONTROL_REVIEW_MISSING');
  for(const name of bodies){
    const body=s.bodies?.[name], electorate=body?.seats;
    if(!Array.isArray(electorate)||!electorate.length){
      reasons.add('MISSING_BODY_'+name);continue;
    }
    const n=electorate.length, threshold=body.threshold;
    need(safe(threshold)&&threshold>=R.quorum(n)&&threshold<=n,'UNSUPPORTED_THRESHOLD_'+name);
    need(body.binding===x.binding && body.complete===true,'STALE_OR_INCOMPLETE_ROSTER_'+name);
    const ids=new Set();let yes=0, eligible=0;
    for(const seat of electorate){
      need(id(seat.id)&&!ids.has(seat.id),'DUPLICATE_SEAT');
      ids.add(seat.id);
      need(typeof seat.eligible==='boolean'&&typeof seat.yes==='boolean','UNKNOWN_VOTE');
      if(!seat.eligible||!id(seat.person)||!id(seat.control)||incompatible?.includes(seat.control)){
        if(seat.yes)reasons.add('INELIGIBLE_VOTE');
        continue;
      }
      // Separation of control is mandatory across the two emergency panels
      // and the collective checks represented in this test profile.
      need(!people.has(seat.person)&&!controls.has(seat.control),'SHARED_CONTROL');
      people.add(seat.person);controls.add(seat.control);eligible++;
      if(seat.yes){
        need(seat.binding===x.binding,'STALE_VOTE');yes++;
      }
    }
    tallies[name]={full:n,threshold,eligible,yes};
    if(eligible<threshold)reasons.add('INSUFFICIENT_CAPACITY_'+name);
    else if(yes<threshold)reasons.add('SHORTFALL_'+name);
  }
  for(const [name,body] of Object.entries(s.bodies??{})){
    if(!bodies.has(name)&&body?.seats?.some(seat=>seat.yes))reasons.add('UNREQUESTED_VOTE');
  }
  const missing=[...checks].filter(k=>!Object.hasOwn(s.checked??{},k)||s.checked[k]!==x.binding);
  if(missing.length)reasons.add('MISSING_CHECKS');
  return {...result, workflow, label:w.label, guidance:w.guidance,
    clauses:[...new Set([...refs.split(' '),'8.3','9.1','9.2','9.3'])],
    required:[...checks], missing, bodies:[...bodies], tallies, exposure, restoration, reasons:[...reasons],
    status:reasons.size?'HOLD':'REVIEW_ONLY'};
}
module.exports=Object.freeze({inspect,bindingFor,edition,window:R.decisionWindow});
