"""A finite exact, conventional range-cover specialist. Server mode retains ordinary indexes."""
import argparse
from functools import lru_cache
import itertools
import json
import sys
import warnings

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csc_matrix


@lru_cache(maxsize=256)
def intervals(members):
    return tuple((first[1], last[2], members[i:j + 1])
                 for i, first in enumerate(members) for j, last in enumerate(members[i:], i))


def missing(catalog):
    return sorted((r['id'], obj) for r in catalog['receivers'] for obj in set(r['want']) - set(r['have']))


def choices(catalog, required):
    positions = {pair: i for i, pair in enumerate(required)}
    scopes = {r['id']: set(r['have']) for r in catalog['receivers']}
    options = {}
    for provider, offer in enumerate(catalog['offers']):
        if not offer['available']:
            continue
        members = tuple(sorted(((m['id'], m['offset'], m['offset']+m['length'], m.get('base'))
                                for m in offer['members']), key=lambda item: item[1]))
        eligible = sorted(offer['recipients'])
        for start, end, inside in intervals(members):
            debit = end - start + offer['fixed_bytes']
            if debit > min(offer['wire_cap'], catalog['budget_bytes']):
                continue
            # Delivering to every allowed receiver is weakly dominant in this public cost model.
            reached = tuple(sorted({positions[rec, obj] for rec in eligible for obj, _, _, base in inside
                                    if (rec, obj) in positions and (base is None or base in scopes[rec])}))
            if not reached:
                continue
            key = provider, reached
            option = (debit, start, end, eligible)
            if key not in options or option < options[key]:
                options[key] = option
    return [(provider, reached, debit, start, end, recipients) for (provider, reached), (debit, start, end, recipients) in options.items()]


def solve(catalog):
    demand = missing(catalog)
    infeasible = {'status':'infeasible','unserved':[{'receiver':r,'target':t} for r,t in demand]}
    if not demand:
        return {'status':'complete','requests':[]}
    opts = choices(catalog, demand)
    if not opts or len({i for o in opts for i in o[1]}) != len(demand):
        return infeasible
    rows = len(demand) + len(catalog['offers']) + 1
    a = np.zeros((rows, len(opts)))
    for j,(provider,reached,debit,*_) in enumerate(opts):
        a[list(reached),j] = 1
        a[len(demand)+provider,j] = debit
        a[-1,j] = debit
    lo = [1]*len(demand) + [-np.inf]*(rows - len(demand))
    hi = [np.inf]*len(demand) + [o['wire_cap'] for o in catalog['offers']] + [catalog['budget_bytes']]
    # The secondary count can never displace even one byte of the primary integer optimum.
    scale = len(opts)+1
    weight = [o[2]*scale+1 for o in opts]
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore', message='Unrecognized options detected.*')
        result = milp(weight, integrality=np.ones(len(opts)), bounds=Bounds(0,1),
                      constraints=LinearConstraint(csc_matrix(a),lo,hi),
                      options={'mip_rel_gap':0.0,'threads':1,'time_limit':24.0})
    if result.status == 2:
        return infeasible
    if result.status != 0:
        raise RuntimeError(f'no exact HiGHS disposition ({result.status}): {result.message}')
    requests = []
    for take, (provider,_,_,start,end,recipients) in zip(result.x,opts,strict=True):
        if take > .5:
            requests.append({'offer':catalog['offers'][provider]['id'],'offset':start,'length':end-start,'recipients':recipients})
    return {'status':'complete','requests':requests}


if __name__ == '__main__':
    parser = argparse.ArgumentParser();parser.add_argument('--case');parser.add_argument('--output');parser.add_argument('--serve',action='store_true');args=parser.parse_args()
    if args.serve:
        for line in sys.stdin:
            try:
                print(json.dumps(solve(json.loads(line)),separators=(',',':')),flush=True)
            except Exception as error:
                print(json.dumps({'error':f'{type(error).__name__}: {error}'}),flush=True)
    else:
        from pathlib import Path
        Path(args.output).write_text(json.dumps(solve(json.loads(Path(args.case).read_bytes())),separators=(',',':'))+'\n')
