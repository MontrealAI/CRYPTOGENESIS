import json, pathlib, sys
s=pathlib.Path(sys.argv[1])
def get(name):
    return json.loads((s/(name+'.json')).read_bytes())
p=get('profile')
d=dict(genesis=p['genesis'],chain=p['chain_id'],policy=p['witness_policy'],pin=p['witness_pin'],
    seals=[get(f'seal-{n}') for n in range(1,7)],checkpoints=[get(str(n)) for n in range(1,7)])
json.dump(d,open('six.json','w'))
