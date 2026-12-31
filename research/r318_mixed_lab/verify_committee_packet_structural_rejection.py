"""Reproduce false-negative risk on the exact real native OpenSSL backend.

One injected transient OpenSSL verification unavailability, no keys or
signing. Native backend/API itself converts the error to a false verification.
Structural preflight is conservative and not used to skip transport reads.
"""
import argparse,base64,json
from copy import deepcopy
from pathlib import Path
from hashlib import sha256
from cryptogenesis import codec
from cryptogenesis.crypto import CryptoError
from cryptogenesis.ledger import LedgerError
from qualification.distributed_peer import check_packet
from qualification.round_transcript import _Rules
from registry_group_native_lab import RegistryBound
from committee_record_frames import read_record
from committee_framed_transport import need,read_persisted
from verify_committee_packet_shared_cache import packets_from
from committee_packet_structural_rejection import structural_result,SnapshotStructuralMemo,context_token

def digest(p):return sha256(codec.canonical(p)).hexdigest()

def refusal(fn,p):
    try:fn(p)
    except (ValueError,TypeError,KeyError) as e:return str(e)
    raise ValueError('EXPECTED_NATIVE_REFUSAL')

def main(root):
    before,after,roster,t,prop,pv,pc,apps,authorize,packets=packets_from(root)
    _,seal=read_persisted(root/'framed-seal-66')
    rules=_Rules.from_certified_parent(before,[seal['native_block']['body']])
    # Test the actual verify path: a CryptoError thrown by _run on verify
    # is exactly the exception class raised on backend unavailability.
    genuine=deepcopy(t[0]);backend=before.crypto
    raw=codec.canonical(genuine);original=backend._run;injected=[]
    need(backend.memory is None,'RESEARCH_CLI_VERIFY_PATH_REQUIRED')
    def one_fault(args,**kwargs):
        if '-verify' in args and not injected:
            injected.append('OpenSSL transport unavailable or timed out')
            raise CryptoError('OpenSSL operation unavailable or timed out')
        return original(args,**kwargs)
    try:
        backend._run=one_fault
        transient_reason=refusal(authorize,genuine)
    finally:backend._run=original
    need(len(injected)==1 and transient_reason=='invalid cryptographic signature','FAULT_NOT_OBSERVED')
    authorize(genuine)
    need(codec.canonical(genuine)==raw,'FAULT_MUTATED_PACKET')
    bad=deepcopy(genuine);signature=bytearray(base64.b64decode(bad['signatures']['ml-dsa-65'],validate=True));signature[0]^=1
    bad['signatures']['ml-dsa-65']=base64.b64encode(signature).decode('ascii')
    altered_reason=refusal(authorize,bad)
    need(altered_reason==transient_reason,'NATIVE_REJECTION_NOT_IDENTICAL')
    memo=SnapshotStructuralMemo()
    need(not memo.remember(rules,genuine) and not memo.remember(rules,bad),'CRYPTO_FAILURE_MEMOIZED')
    # Both same-native-message alternatives reach the native auth boundary;
    # the fault cannot be classified as definitively invalid by this interface.
    need(structural_result(rules,genuine)==structural_result(rules,bad)=='requires-native-cryptography','MISCLASSIFIED')
    counts={}
    for packet in packets:
        s=structural_result(rules,packet);counts[s]=counts.get(s,0)+1
        need(s!='structurally-refused','GENUINE_STRUCTURAL_FALSE_POSITIVE')
    need(counts=={'requires-native-cryptography':100,'unknown-native-path':33},'ACTUAL_CORPUS')
    variants=[]
    x=deepcopy(genuine);x['validator']='not-a-registered-validator';variants.append(('wrong-roster',x))
    x=deepcopy(genuine);x['round']=rules.ledger.height+10;variants.append(('wrong-round',x))
    x=deepcopy(prop);x['proposal']='not-pinned-proposal';variants.append(('wrong-proposal',x))
    x=deepcopy(next(iter(pv.values())));x['proposal']='not-pinned-proposal';variants.append(('wrong-vote-commitment',x))
    x=deepcopy(genuine);x['unexpected']=0;variants.append(('extra-field',x))
    x=deepcopy(genuine);del x['signatures'];variants.append(('missing-field',x))
    results=[]
    for name,x in variants:
        reason=refusal(authorize,x)
        need(structural_result(rules,x)=='structurally-refused' and memo.remember(rules,x) and memo.exact_hit(rules,x),'STRUCTURE_'+name)
        need(not memo.exact_hit(rules,genuine),'GENUINE_DIGEST_COLLISION')
        results.append(dict(case=name,native_refusal=reason,digest=digest(x)))
    memo.retain_current(rules,[variants[0][1]])
    need(len(memo.entries)==1 and memo.exact_hit(rules,variants[0][1]) and not memo.exact_hit(rules,variants[1][1]),'COLD_REFERENCE_REMOVAL')
    # A genuine second authenticated context from exactly the same archived
    # history: H64 state and its actual certified H65 candidate.
    prior=RegistryBound(read_record(root/'bound.json'))
    for h in range(1,65):prior.commit(read_record(root/str(h))['block'])
    candidate=read_record(root/'65')['block']['body']
    earlier_rules=_Rules.from_certified_parent(prior,[candidate])
    need(context_token(earlier_rules)!=context_token(rules),'CONTEXT_COLLISION')
    need(not memo.exact_hit(earlier_rules,variants[0][1]) and not memo.entries,'CROSS_CONTEXT_NEGATIVE_REUSE')
    print(json.dumps(dict(scope='signer-free genuine H66 native OpenSSL CLI transient-error injection and exact structural native preflight; no transport skip, deployed or field qualification',origin=before.chain_id,tip=after.tip,genuine_exact_packet_sha256=digest(genuine),altered_packet_sha256=digest(bad),same_native_refusal=transient_reason,transient_genuine_retry_accepted=True,naive_negative_cache_would_suppress_genuine=True,structural_guard_did_not_cache_either_crypto_result=True,genuine_preflight_counts=counts,structural_cases=results,source_context=context_token(rules),earlier_authenticated_context=context_token(earlier_rules),cross_context_negative_cache_cleared=True,unreferenced_metadata_cleared=True),indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
