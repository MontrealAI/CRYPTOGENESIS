"""Independent all-interval lower bound and general-purpose HiGHS linear program."""


def enumerate_capacity(loads, limit, charging, discharging):
    if any(wm > 15*(limit+discharging) for wm in loads):
        return None
    changes = [(10*(wm-15*limit) if wm > 15*limit else -9*min(15*charging, 15*limit-wm)) for wm in loads]
    if sum(changes) > 0:
        return None
    capacity = 0
    rolling = changes + changes
    for start in range(len(changes)):
        net = 0
        for stop in range(start, start+len(changes)):
            net += rolling[stop]
            capacity = max(capacity,net)
    return capacity


def linear_capacity(loads, limit, charging, discharging):
    import numpy as np
    from scipy.optimize import linprog
    from scipy.sparse import lil_matrix

    n = len(loads)
    # Columns hold Wh charged/discharged, cyclic boundary inventory and usable capacity in Wh.
    c = np.zeros(3*n + 1); c[-1] = 1
    eq = lil_matrix((n, len(c))); bound = lil_matrix((3*n, len(c))); rhs = np.zeros(3*n)
    for i,wm in enumerate(loads):
        eq[i,i],eq[i,n+i],eq[i,2*n+i],eq[i,2*n+(i+1)%n] = -.9,1,-1,1
        bound[i,i],bound[i,n+i],rhs[i] = 1,-1,limit/4-wm/60
        bound[n+i,i],bound[n+i,n+i],rhs[n+i] = -1,1,wm/60
        bound[2*n+i,2*n+i],bound[2*n+i,-1] = 1,-1
    result = linprog(c, A_ub=bound.tocsr(), b_ub=rhs, A_eq=eq.tocsr(), b_eq=np.zeros(n),
                     bounds=[(0,charging/4)]*n+[(0,discharging/4)]*n+[(0,None)]*(n+1),method='highs')
    if result.status == 2:
        return None
    if not result.success:
        raise ValueError(f'HiGHS did not return an optimal or infeasible result: {result.message}')
    return float(result.fun)


def certify(*, scipy=False):
    from sovereign_compute import cyclic_storage
    # Synthetic integer W-min at quarter-hour resolution. The high run wraps midnight.
    wrapped = [150]*8 + [70]*80 + [150]*8
    examples = [('wrap', wrapped, (6,2,4), 9600), ('empty', [75]*96, (5,0,0), 0),
                ('rate-failure',wrapped,(6,2,3),None), ('energy-failure',[100]*96,(6,2,4),None)]
    outcomes=[]
    for name, series, ratings, expected in examples:
        result=cyclic_storage.size(series,*ratings)
        capacity=result.get('capacity_deci_watt_minutes')
        if capacity!=expected or capacity!=enumerate_capacity(series,*ratings):
            raise ValueError('candidate, synthetic analytic expectation or exhaustive bounds disagree')
        if capacity is not None:
            cyclic_storage.verify_dispatch(series,ratings,result)
        if scipy:
            wh=linear_capacity(series,*ratings)
            if (wh is None)!=(capacity is None) or wh is not None and abs(wh-capacity/600)>1e-7:
                raise ValueError('independent linear programming comparator disagrees')
        outcomes.append({'case':name,'capacity_deci_watt_minutes':capacity,'status':result['status']})
    return {'scope':'synthetic one-day model, quarter-hour intervals, 90 percent charge efficiency, unit discharge efficiency',
            'scipy_highs_checked':scipy,'physical_installations':0, 'cases':outcomes}


if __name__=='__main__':
    from argparse import ArgumentParser
    import json
    p=ArgumentParser(description=__doc__);p.add_argument('--scipy',action='store_true')
    print(json.dumps(certify(scipy=p.parse_args().scipy),sort_keys=True))
