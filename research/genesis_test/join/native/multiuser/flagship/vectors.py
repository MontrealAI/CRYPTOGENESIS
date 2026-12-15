import base64
from cryptogenesis.codec import digest

def program(ops):
    header=bytes.fromhex('0061736d01000000010a0160057e7e7e7e7e017e030201000713020765786563757465000005717565727900000a')
    code=bytes.fromhex(ops)
    n=len(code)
    return base64.b64encode(header+bytes([n+4,1,n+2,0])+code+b'\x0b').decode()

def invocation(raw,fuel,args=None):
    return dict(contract=1,code=digest('sovereign-compute-module-v1',raw),epoch=1,value=0,
                call=dict(operation=0,args=[8,9,0] if args is None else args,fuel=fuel),dependencies={})

def cases(deployed):
    raw=program("200220037c")
    queries=[['deploy',dict(contract=2,module=module)] for module in
             (raw,'AA==','AGFzbQEAAAA=','bad!')]
    if deployed:
        queries.extend([['invoke',invocation(raw,budget)] for budget in (0,1,2,3,4,5,250000,250001)])
        queries.extend([['invoke',invocation(raw,5,args)] for args in
                        ([-8,5,1],[1,2],['bad',1,0],[0,0,0])])
        queries.append(['invoke',dict(invocation(raw,5),epoch=2)])
        queries.append(['upgrade',dict(contract=1,epoch=1,code=invocation(raw,4)['code'],
                                        module=program("200220037e"),dependencies={},
                                        migration=dict(operation=0,args=[6,7,0],fuel=4))])
    queries.append(['job_settle',dict(job='join-qualification')])
    return queries
