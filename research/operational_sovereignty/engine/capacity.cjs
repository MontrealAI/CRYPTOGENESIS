'use strict';
// Replay only. The supplying verifier authenticates the roster, alternates,
// findings and contiguous certified time observations. No votes or authority.
require('./rules.js');
const {capacity,counts,illustration,decisionWindow} = globalThis.OmegaRules;
const count = n => Number.isSafeInteger(n) && n >= 0;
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
module.exports={capacity,counts,illustration,windowReader};
