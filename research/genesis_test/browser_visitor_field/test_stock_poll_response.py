from json import dumps
from cryptogenesis.codec import canonical
from guarded_h2_round import decode_stock_poll as decode
frame=canonical({'messages':['x'*180000,'y'*180000]}).decode()
raw=dumps(dict(frame=frame,seal=None,round=1,own=['proposal'],decided=False)).encode()+b'\n'
assert decode(raw,2<<20,8<<20)['frame']==frame
for bad,budget,cap in [(raw[:-1],2<<20,8<<20),(raw+raw,2<<20,8<<20),
    (raw.replace(b'"seal": null',b'"seal": null, "seal": null'),2<<20,8<<20),
    (raw.replace(b'"decided": false',b'"decided": 0'),2<<20,8<<20),
    (raw.replace(b'"round": 1',b'"round":1'),2<<20,8<<20),
    (raw,2<<20,len(raw)-1),(raw,len(frame)-1,8<<20)]:
    try: decode(bad,budget,cap)
    except ValueError: pass
    else: raise AssertionError("invalid stock poll fixture accepted")
print('PASS: valid large poll control record; rejection of truncated, duplicate, multiframed, noncanonical, wrong type and over-budget responses')
