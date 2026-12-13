"""Keyless cold-read experiment only. Overlap one seal's independent PQ calls
with the existing verifier. Never advance a parent or share a verification.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
from threading import local
from time import thread_time_ns
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import fast_load
import restart_refusals
from concurrent_restart import inputs, ComponentCrypto, StandardNativeLedger
from cryptogenesis.crypto import OpenSSLCrypto
from qualification import unified_network, unified_rules

fm=fast_load.fm
gap=fm.gap


def plan(parent,seal):
    # Candidates for scheduling only. The installed verifier derives actual
    # requests independently, and is the sole judge of validity.
    if (type(parent) is not StandardNativeLedger or type(parent.crypto) is not ComponentCrypto
        or not parent.committee_test or "evolution_registry" in parent._state):
        return []
    try:
        tasks=[]
        for phase in ("prevotes","precommits"):
            proof=seal[phase]
            body={**seal["anchor"],**{k:proof[k] for k in ("round","phase","proposal")}}
            msg=unified_rules.DOMAIN+unified_rules.canonical(body)
            tasks.extend(inputs(parent._state,proof["signatures"],msg))
        native=seal["native_block"]
        tasks.extend(inputs(parent._state,native["certificate"],parent.finality_message(native["body"])))
        # Leave cheap ML-DSA checks on their original path.
        return [key for key in tasks if key[0]=="slh-dsa-sha2-128f"]
    except (ValueError,KeyError,TypeError,AttributeError):
        return []


@contextmanager
def overlap(library,width):
    base=unified_network.verify_certified
    verify=OpenSSLCrypto.verify
    slot=local()
    stats=dict(width=width,started=0,consumed=0,unused=0,helper_cpu_ns=0)
    pending={}

    def execute(key):
        if not hasattr(slot,"provider"):
            slot.provider=OpenSSLCrypto(memory_library=str(library))
        start=thread_time_ns()
        valid=verify(slot.provider,*key)
        return valid,thread_time_ns()-start

    def consume(provider,algorithm,public_key,signature,message):
        # ComponentCrypto's own guards, memo, counts and failure handling
        # surround this call as usual. Match every immutable argument.
        key=algorithm,public_key,signature,message
        if (provider is getattr(slot,"current",None) and type(message) is bytes
                and all(type(v) is str for v in key[:3]) and key in pending):
            valid,cpu=pending.pop(key).result()
            stats["helper_cpu_ns"]+=cpu
            stats["consumed"]+=1
            return valid
        return verify(provider,*key)

    def check(parent,seal,**kwargs):
        fm.need(not pending and getattr(slot,"current",None) is None,"nested read")
        slot.current=parent.crypto
        try:
            for key in plan(parent,seal):
                if key not in pending:
                    pending[key]=pool.submit(execute,key)
                    stats["started"]+=1
            return base(parent,seal,**kwargs)
        finally:
            slot.current=None
            for future in pending.values():
                if not future.cancel():
                    future.exception()
                stats["unused"]+=1
            pending.clear()

    with (ThreadPoolExecutor(max_workers=width) as pool,
          patch.object(OpenSSLCrypto,"verify",consume),
          patch.object(unified_network,"verify_certified",check)):
        yield check,stats


def run(public,mode):
    lib=Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])
    fm.need(mode in ("negative","isolated","competing"),"wrong probe")
    width=2
    if mode=="negative":
        gap.rotation_readback.install(public)
        fm.need(gap.ladder_index.index(public,gap.INDEX)==gap.INDEX,"wrong history")
        src=public/"stage-250/native"
        expected=restart_refusals.controls(src,lib)
        with (fm.fast.installed(fm.fast.compile_local(),audit=True),overlap(lib,width) as (check,stats),
              patch.object(restart_refusals,"verify_certified",check)):
            out=restart_refusals.controls(src,lib)
        fm.need(out==expected and len(out["both_refused"])==24,"wrong rejection")
        out=dict(result=out,qualification_credit=False,dispatch=False,inventory=gap.INDEX)
    else:
        with overlap(lib,width) as (_,stats):
            out=(fm.run(public,"candidate","gap") if mode=="isolated" else fast_load.measure(public,"candidate"))
        fm.need(out["result"]["verification_calls"]==15068 and out["result"]["opening_calls"]==15010,
                "changed verification count")
    fm.need(stats["started"]==stats["consumed"]+stats["unused"] and stats["consumed"]>0,"no overlap")
    out["experimental"]=dict(mode=mode,work=stats,source=gap.digest(Path(__file__)),
                              inputs=gap.digest(Path(__file__).with_name("concurrent_restart.py")))
    return out


if __name__=="__main__":
    fm.need(sys.flags.isolated and __debug__,"isolated TEST only")
    print(json.dumps(run(Path(sys.argv[1]).resolve(),sys.argv[2]),indent=2,sort_keys=True))
