"""Size a cyclic, bounded-rate store against 96 measured quarter-hour load totals."""


def _extremes(values):
    highest = lowest = high_end = low_end = 0
    for value in values:
        high_end = max(0, high_end + value)
        low_end = min(0, low_end + value)
        highest = max(highest, high_end)
        lowest = min(lowest, low_end)
    return highest, lowest


def size(quarters, limit_w, charge_w, discharge_w):
    if (len(quarters) != 96 or any(type(v) is not int or v < 0 for v in quarters)
            or any(type(v) is not int or v < 0 for v in (limit_w, charge_w, discharge_w))):
        raise ValueError('supply 96 nonnegative integer W min readings and nonnegative integer W ratings')
    limit = 15 * limit_w
    shortfalls = [max(q - limit, 0) for q in quarters]
    intakes = [min(15 * charge_w, max(limit - q, 0)) for q in quarters]
    if max(shortfalls) > 15 * discharge_w:
        return {'status': 'insufficient-discharge-power'}
    # Integer storage tick = one tenth of one watt-minute. Charging one W min gains nine ticks.
    demands = [10 * d - 9 * c for d,c in zip(shortfalls, intakes, strict=True)]
    total = sum(demands)
    if total > 0:
        return {'status': 'insufficient-cyclic-energy'}
    highest, lowest = _extremes(demands)
    capacity = max(highest, total - lowest)
    # Greedy recharge saturates at capacity. One day from a full store reaches the recurring boundary state.
    initial = capacity
    for demand in demands:
        initial = min(capacity, initial - demand)
    state = initial
    stocks, charges = [initial], []
    for intake, shortfall in zip(intakes, shortfalls, strict=True):
        charge = min(9 * intake, capacity - state)
        state += charge - 10 * shortfall
        stocks.append(state)
        charges.append(charge)
    return {'status': 'feasible', 'capacity_deci_watt_minutes': capacity,
            'state_deci_watt_minutes': stocks, 'grid_charge_ninth_watt_minutes': charges,
            'load_discharge_watt_minutes': shortfalls}


def verify_dispatch(quarters, parameters, result):
    limit_w, charger, discharger = parameters
    capacity = result['capacity_deci_watt_minutes']
    stocks, charges, draws = (result[k] for k in ('state_deci_watt_minutes','grid_charge_ninth_watt_minutes','load_discharge_watt_minutes'))
    if (result.get('status') != 'feasible' or type(capacity) is not int or capacity < 0
            or len(stocks) != len(quarters)+1 or stocks[0] != stocks[-1]
            or any(type(s) is not int or not 0 <= s <= capacity for s in stocks)):
        raise ValueError('infeasible cyclic storage state')
    for i, (load, charge, draw) in enumerate(zip(quarters, charges, draws, strict=True)):
        if (type(charge) is not int or type(draw) is not int or not 0 <= charge <= 9 * 15 * charger
                or not 0 <= draw <= 15 * discharger or (charge and draw)
                or stocks[i+1] != stocks[i]+charge-10*draw or not 0 <= 9*load+charge-9*draw <= 9*15*limit_w):
            raise ValueError('storage trajectory violates its rated power, energy, loss or import constraints')
