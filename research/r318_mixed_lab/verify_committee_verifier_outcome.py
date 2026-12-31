"""Actual archived H66 dual-PQ signatures on CLI and memory OpenSSL.
No keys/signing, no native consensus change, no generalized invalidity claim.
"""
import argparse,base64,json,subprocess
from pathlib import Path
from hashlib import sha256
from collections import Counter
from unittest.mock import patch
from cryptogenesis.crypto import CryptoError,OpenSSLCrypto
from committee_verifier_outcome import ObservedCrypto,Outcome
from committee_framed_transport import need
from verify_committee_packet_shared_cache import packets_from

def alter(signature):
    data=bytearray(base64.b64decode(signature,validate=True));data[0]^=1
    return base64.b64encode(data).decode('ascii')

def main(root,memory):
    before,after,*rest=packets_from(root);authorize,packets=rest[-2:]
    original=before.crypto.verify;calls=[]
    def capture(*args):
        valid=original(*args)
        need(valid,'ARCHIVED_INVALID')
        calls.append(args)
        return valid
    try:
        before.crypto.verify=capture
        for p in packets:authorize(p)
    finally:before.crypto.verify=original
    # Deduplicate exact transcript/key/algorithm/signature tuples; application
    # validation may recheck additional candidate-body signatures.
    dataset=list(dict.fromkeys(calls))
    need(len(dataset)>=266,'CORPUS')
    results={}
    for mode,options in [('cli',{'binary':'openssl'}),('memory',{'memory_library':memory})]:
        old=OpenSSLCrypto(**options);candidate=ObservedCrypto(**options)
        counts=Counter()
        for a,k,s,m in dataset:
            for sig,want in [(s,True),(alter(s),False)]:
                args=(a,k,sig,m)
                ref=old.verify(*args);got=candidate.verify_detailed(*args)
                need(ref==want and got.authorized==ref,'BOOLEAN_PARITY')
                need(got.outcome==(Outcome.VALID if want else Outcome.REFUSED),'OUTCOME')
                counts[got.outcome.value]+=1
        item=dataset[0];a,k,s,m=item
        bad=(a,k,alter(s),m)
        need(candidate.verify_detailed(a,k,'!',m).outcome==Outcome.REFUSED,'MALFORMED')
        need(candidate.verify_detailed(a,k,s,b'').outcome==Outcome.REFUSED,'EMPTY')
        if mode=='cli':
            run0=subprocess.run
            def timeout(command,*args,**kwargs):
                if '-verify' in command:
                    raise subprocess.TimeoutExpired(command,1)
                return run0(command,*args,**kwargs)
            with patch('subprocess.run',timeout):
                need(candidate.verify_detailed(*item).outcome==Outcome.INTERRUPTED,'CLI_TIMEOUT')
                need(not candidate.verify(*item),'CLI_NATIVE_FAIL_CLOSED')
            # An opaque nonzero status is not proof of invalidity or interruption.
            def code(command,*args,**kwargs):
                if '-verify' in command:
                    return subprocess.CompletedProcess(command,1,b'',b'')
                return run0(command,*args,**kwargs)
            with patch('subprocess.run',code):
                need(candidate.verify_detailed(*item).outcome==Outcome.REFUSED,'CLI_OPAQUE_NONZERO')
            def killed(command,*args,**kwargs):
                if '-verify' in command:
                    return subprocess.CompletedProcess(command,-9,b'',b'')
                return run0(command,*args,**kwargs)
            with patch('subprocess.run',killed):
                need(candidate.verify_detailed(*item).outcome==Outcome.INTERRUPTED,'CLI_SIGNAL')
            injections=['subprocess TimeoutExpired','opaque nonzero','negative signal status']
        else:
            # Explicit synthetic local I/O exception at libcrypto wrapper
            # boundary. Native provider 0/error remains unclassified.
            old_mem=candidate.memory.signature
            with patch.object(candidate.memory,'signature',side_effect=OSError('injected local I/O')):
                need(candidate.verify_detailed(*item).outcome==Outcome.INTERRUPTED,'MEM_IO')
                need(not candidate.verify(*item),'MEM_NATIVE_FAIL_CLOSED')
            with patch.object(candidate.memory,'signature',side_effect=CryptoError('opaque provider failure')):
                need(candidate.verify_detailed(*item).outcome==Outcome.REFUSED,'MEM_OPAQUE')
            with patch.object(candidate.memory,'signature',return_value=False):
                need(candidate.verify_detailed(*item).outcome==Outcome.REFUSED,'MEM_FALSE')
            need(candidate.memory.signature==old_mem,'RESTORE')
            injections=['injected wrapper OSError','opaque CryptoError','provider false']
        need(candidate.verify_detailed(*item).outcome==Outcome.VALID,'RECOVER_AUTHENTIC')
        need(candidate.verify_detailed(*bad).outcome==Outcome.REFUSED,'ALTERED_AFTER_RECOVERY')
        results[mode]=dict(version=candidate.version,counts=dict(counts),injected_cases=injections,
            native_fail_closed=True,same_authentic_after_restoration=True,altered_after_restoration_refused=True)
    print(json.dumps(dict(scope='Signer-free research observation of actual native bool authorization for archived H66 transcripts; deliberately injected faults, no deployed retry integration or universal error classification',origin=before.chain_id,tip=after.tip,packets=len(packets),unique_component_transcripts=len(dataset),observed_calls=len(calls),algorithms=dict(Counter(x[0] for x in dataset)),source_manifest={name:sha256(Path(name).read_bytes()).hexdigest() for name in ['cryptogenesis/crypto.py','cryptogenesis/_evp.py','committee_verifier_outcome.py','verify_committee_verifier_outcome.py']},results=results),indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--memory',required=True);a=p.parse_args();main(a.root,a.memory)
