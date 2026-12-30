'use strict';
// Replay only. The supplying verifier authenticates the roster, alternates,
// findings and contiguous certified time observations. No votes or authority.
require('./rules.js');
const {quorum,decisionWindow} = globalThis.OmegaRules;
const absences = new Set(['unavailable','expired','vacant','unproved']);
const permanent = new Set(['death','permanent-incapacity','irrevocable-resignation']);
const count = n => Number.isSafeInteger(n) && n >= 0;
function capacity({body,constituted,alternatesExhausted,seats,stricter=0}) {
  const invalid = {code:'INSUFFICIENT_ROSTER_EVIDENCE',authority:false};
  if(!['governors','reviewers'].includes(body) || !Array.isArray(seats) ||
     typeof constituted!=='boolean' || typeof alternatesExhausted!=='boolean' ||
     !count(stricter) || stricter>seats.length) return invalid;
  if(!constituted) return {code:'NEVER_CONSTITUTED',authority:false,trigger:false};
  if(!seats.length) return invalid;
  const threshold=Math.max(quorum(seats.length),stricter);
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
  const trigger=alternatesExhausted && seats.length-qualified<threshold;
  return {body,full:seats.length,threshold,available,qualified,trigger,authority:false,
          code:available>=threshold?'THRESHOLD_POSSIBLE':!alternatesExhausted?'CHECK_ALTERNATES':
               trigger?'EXAMINE_EXCEPTIONAL_ROUTE':'DEPENDENT_DECISIONS_HELD'};
}
// Bind observations to a single opportunity. An append cannot reset, replace
// or omit a certified boundary. No activation request is required to close it.
function windowReader(terms) {
  const fixed=Object.freeze({...terms});
  const samples=[];
  let last=decisionWindow({...fixed,observations:samples});
  if(last.code==='INVALID_WINDOW')throw new Error('INVALID_WINDOW');
  return function step(height,elapsed) {
    if(!count(height)||height!==fixed.ruling+samples.length+1)throw new Error('NONCONTIGUOUS_HEIGHT');
    samples.push(elapsed);
    if(['LAST_ELIGIBLE','CLOSED','DENIED','LEGAL_EXPIRY','TIME_UNPROVEN'].includes(last.code)){
      if(last.code==='LAST_ELIGIBLE')last={code:'CLOSED',close:last.close};
    } else last=decisionWindow({...fixed,observations:samples});
    return Object.freeze({...last,height,authority:false});
  };
}
module.exports={capacity,windowReader};
