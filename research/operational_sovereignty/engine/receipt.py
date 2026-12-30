"""Read only. Reconcile a known installment under an independently authenticated checkpoint."""
from argparse import ArgumentParser
import json
from pathlib import Path
from .exercise import check, check_effect, manifest, read, replay
from .model import PROFILES


def lookup(folder, pin, expected, other=()):
    """A caller authenticates the checkpoints and the original expected terms separately."""
    check(set(expected)=={'effect','claim','recipient','amount','fee'}
          and all(type(expected[k]) is str and expected[k] for k in ('claim','effect','recipient'))
          and type(expected['amount']) is int and expected['amount']>0
          and type(expected['fee']) is int and expected['fee']>=0, 'EXPECTED_TERMS_REQUIRED')
    check(type(pin['height']) is int and pin['height']>0 and pin['profile'] in PROFILES,'INVALID_PIN')
    required=('origin','edition','profile')
    # A conflicting observation is never resolved by preferring a longer history.
    for p in other:
        check(all(p[k]==pin[k] for k in required),'WRONG_ORIGIN_OR_EDITION')
        check(type(p['height']) is int and 0<p['height']<=pin['height'],'INCOMPLETE_HISTORY')
        check(p['tip']==read(folder/str(p['height']))['receipt']['block_hash'],'CHECKPOINT_CONFLICT')
    chain=replay(folder,pin['edition'],pin['profile'],pin['origin'],pin['height'],pin['tip'])
    pd=chain.state['operating']
    ref=expected['effect']
    if ref not in pd['effects']:
        return dict(status='UNRESOLVED',code='NO_CERTIFIED_EFFECT_AT_PIN',effect=ref,
                    next='RECONCILE_ORIGINAL_REFERENCE',permission=False,checkpoint=pin)
    receipt=check_effect(chain,folder,expected)
    item=pd['effects'][ref]
    c=pd['claims'][expected['claim']]
    check(item['reservation']==c['reservation'] and c['settled'].count(ref)==1,'RESERVATION_MISMATCH')
    return dict(status='VERIFIED_AT_PIN',permission=False,checkpoint=pin,effect=expected,
                originalReceipt=receipt,authority=item['permission'],reservation=c['reservation'],
                principalStillOwed=c['principalDue'],remainingFeeRoom=c['feeRoom'],
                remainingCoverage=c['principalDue']+c['feeRoom'],settledEffects=c['settled'],
                next='KEEP_RECEIPT_DO_NOT_REPEAT')


def main():
    p=ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('manifest',type=Path)
    p.add_argument('checkpoint',type=Path)
    p.add_argument('expectedTerms',type=Path)
    p.add_argument('--compare',type=Path,action='append',default=[])
    a=p.parse_args()
    try:
        pins=[json.loads(f.read_bytes()) for f in [a.checkpoint,*a.compare]]
        check(pins[0]['edition']==manifest(a.manifest),'WRONG_EDITION')
        result=lookup(a.folder,pins[0],json.loads(a.expectedTerms.read_bytes()),pins[1:])
    except Exception as err:
        # No payloads or confidential input appear in refusal output.
        safe={'EXPECTED_TERMS_REQUIRED','INVALID_PIN','WRONG_ORIGIN_OR_EDITION','INCOMPLETE_HISTORY',
              'CHECKPOINT_CONFLICT','WRONG_EDITION','EFFECT_DISCREPANCY','RESERVATION_MISMATCH'}
        result=dict(status='HOLD',permission=False,next='PRESERVE_EVIDENCE_REVIEW',
                    code=str(err) if str(err) in safe else 'UNVERIFIED_HISTORY')
    print(json.dumps(result,indent=2))
    return 0 if result['status']=='VERIFIED_AT_PIN' else 3


if __name__=='__main__':
    raise SystemExit(main())
