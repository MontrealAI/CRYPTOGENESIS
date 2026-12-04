"""Independent exhaustive small-case checker. Enumerates ranges recursively with exact integer resource caps."""


def optimum(case):
    needed = {(r['id'], item) for r in case['receivers'] for item in r['want'] if item not in r['have']}
    if not needed:
        return 0
    holds = {r['id']:set(r['have']) for r in case['receivers']}
    caps = tuple(p['wire_cap'] for p in case['offers'])
    candidates = {x:[] for x in needed}
    for i,p in enumerate(case['offers']):
        if not p['available']:
            continue
        members = sorted(p['members'],key=lambda m:m['offset'])
        for j,left in enumerate(members):
            payload=set()
            for right in members[j:]:
                for receiver in p['recipients']:
                    pair=receiver,right['id']
                    if pair in needed and (right['codec']!='zstd-dict' or right['base'] in holds[receiver]):
                        payload.add(pair)
                cost=right['offset']+right['length']-left['offset']+p['fixed_bytes']
                if cost<=min(caps[i],case['budget_bytes']):
                    for pair in payload:
                        candidates[pair].append((cost,i,frozenset(payload)))
    best=case['budget_bytes']+1
    visited={}
    def search(todo,remaining,total):
        nonlocal best
        if not todo:
            best=min(best,total);return
        if total>=best or total>case['budget_bytes']:
            return
        key=(todo,remaining)
        if key in visited:
            return
        visited[key]=True
        demand=min(todo,key=lambda x:len(candidates[x]))
        for cost,i,coverage in sorted(candidates[demand],key=lambda v:v[0]/max(1,len(v[2]&todo))):
            if cost<=remaining[i] and total+cost<best:
                rest=list(remaining);rest[i]-=cost
                search(todo-coverage,tuple(rest),total+cost)
    search(frozenset(needed),caps,0)
    return best if best<=case['budget_bytes'] else None
