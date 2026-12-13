"""Exercise both PQ families and quorum refusal on the signed h1 fixture."""
import json
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import fast_measure as fm
from restart_refusals import controls


def validate(public):
    gap=fm.gap
    gap.need(gap.ladder_index.index(public,gap.INDEX)==gap.INDEX,"inventory mismatch")
    gap.rotation_readback.install(public)
    root=public/"stage-250/native"
    provider=Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])
    before=controls(root,provider)
    native=fm.fast.compile_local()
    with fm.fast.installed(native,audit=True) as stats:
        after=controls(root,provider)
    gap.need(after==before and len(set(after["both_refused"]))==24 and min(stats.values())>0,
             "refusal mismatch")
    gap.need(gap.ladder_index.index(public,gap.INDEX)==gap.INDEX,"input changed")
    return dict(inventory=gap.INDEX,source=gap.digest(Path(__file__)),native=native.build,checked=stats,
                result=after,dispatch=False,qualification_credit=False)


if __name__=="__main__":
    fm.need(sys.flags.isolated and __debug__,"isolated TEST only")
    print(json.dumps(validate(Path(sys.argv[1]).resolve()),indent=2,sort_keys=True))
