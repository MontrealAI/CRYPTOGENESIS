"""Reconcile the frozen Population Atlas independently and execute registered extensions."""

from argparse import ArgumentParser
from collections import Counter, deque
from dataclasses import dataclass, field
from hashlib import sha256
from itertools import product
import json
from pathlib import Path


HERE = Path(__file__).parent
STEP, STEPS = 600, 288
REGION_SHARES = (40, 30, 20, 10)
AU_METRES, LIGHT_SPEED = 149_597_870_700, 299_792_458
MASK = (1 << 32) - 1


def require(condition, message):
    if not condition:
        raise ValueError(message)


def ceildiv(numerator, denominator):
    return -(-numerator // denominator)


@dataclass
class Edge:
    outgoing: int = 0
    inbound: int = 0
    reply: int = 0
    sent: deque = field(default_factory=deque)
    returned: deque = field(default_factory=deque)
    in_flight: int = 0
    reply_in_flight: int = 0
    accepted: int = 0
    completed: int = 0
    executed: int = 0

    @property
    def pending(self):
        return self.outgoing + self.inbound + self.reply + self.in_flight + self.reply_in_flight

    @staticmethod
    def receive(pipeline, tick):
        received = 0
        while pipeline and pipeline[0][0] <= tick:
            received += pipeline.popleft()[1]
        return received

    def settle(self, tick):
        arrived = self.receive(self.sent, tick)
        confirmed = self.receive(self.returned, tick)
        self.in_flight -= arrived
        self.inbound += arrived
        self.reply_in_flight -= confirmed
        self.completed += confirmed
        return confirmed

    def dispatch(self, arrival, request_limit, reply_limit):
        request = min(self.outgoing, request_limit)
        reply = min(self.reply, reply_limit)
        self.outgoing -= request
        self.reply -= reply
        if request:
            self.in_flight += request
            self.sent.append((arrival, request))
        if reply:
            self.reply_in_flight += reply
            self.returned.append((arrival, reply))


def workload(population, case, *, rates=(1, 1, 1, 1), links=None, outage=None, higher_demand=None,
             pending_budget_seconds=3600):
    people = [population * fraction // 100 for fraction in REGION_SHARES]
    require(sum(people) == population, 'inexact population allocation')
    machine = [size * case['share'] // 100 for size in people]
    demands = [count * case['rate'] * STEP * rate + (size - count) * (STEP // 60)
               for size, count, rate in zip(people, machine, rates, strict=True)]
    domains = [ceildiv(size, 100_000) for size in people]
    if case['provision'] == 'adaptive':
        domains = [max(floor, ceildiv(2 * demand, case['cap'] * STEP))
                   for floor, demand in zip(domains, demands, strict=True)]
    service = [number * case['cap'] * STEP for number in domains]
    pending_caps = [count * case['cap'] * pending_budget_seconds for count in domains]
    one_way = max(1, ceildiv(case['au'] * AU_METRES, LIGHT_SPEED * STEP))
    network = [case['link']] * 4 if links is None else links
    # An independent source/destination link pair for as many pairs as the
    # smaller regional pool supports. Opposite directions use their own budgets.
    wire = [min(domains[i], domains[(i + 1) % 4]) * network[i] * STEP // 8 for i in range(4)]
    if outage is None:
        outage = {'permanent': {0: (6, STEPS)}, 'burst': {0: (12, 24)}}.get(case['mode'], {})
    if higher_demand is None:
        higher_demand = {0: (13, 16, 8)} if case['mode'] == 'burst' else {}

    edges = [Edge() for _ in people]
    totals = Counter()
    cumulative_offered = [0] * 4
    previous_remote = [0] * 4
    for tick in range(STEPS):
        down = {i for i, (start, end) in outage.items() if start <= tick < end}
        for idx, edge in enumerate(edges):
            if idx not in down:
                totals['remote_acknowledged'] += edge.settle(tick)
        spare, remote = [], []
        for idx, nominal in enumerate(demands):
            lo, hi, factor = higher_demand.get(idx, (0, 0, 1))
            now = nominal * (factor if lo <= tick < hi else 1)
            cumulative_offered[idx] += now
            cumulative_remote = cumulative_offered[idx] * case['cross'] // 10_000
            offered_remotely = cumulative_remote - previous_remote[idx]
            previous_remote[idx] = cumulative_remote
            local = now - offered_remotely
            committed = min(local, service[idx])
            totals.update(offered=now, local_done=committed, local_refused=local - committed,
                          remote_offered=offered_remotely)
            if idx in down or (idx - 1) % 4 in down:
                totals['offline_local_done'] += committed
            spare.append(service[idx] - committed)
            remote.append(offered_remotely)

        for idx, edge in enumerate(edges):
            destination = (idx + 1) % 4
            executed = min(spare[destination], edge.inbound)
            spare[destination] -= executed
            edge.inbound -= executed
            edge.reply += executed
            edge.executed += executed
            totals['remote_effects'] += executed

        for idx, edge in enumerate(edges):
            accepted = min(remote[idx], spare[idx], pending_caps[idx] - edge.pending)
            require(accepted >= 0, 'source service or pending limit violated')
            totals.update(remote_admitted=accepted, remote_refused=remote[idx] - accepted)
            edge.accepted += accepted
            edge.outgoing += accepted
            if idx not in down:
                edge.dispatch(tick + one_way, wire[idx] // 65_536, wire[idx] // 32_768)
            require(edge.pending <= pending_caps[idx] and edge.pending == edge.accepted - edge.completed,
                    'edge pending invariant failed')
            require(edge.executed == edge.completed + edge.reply + edge.reply_in_flight,
                    'effect acknowledgment invariant failed')

        pending = sum(edge.pending for edge in edges)
        totals['peak_pending'] = max(totals['peak_pending'], pending)
        if tick == STEPS // 2 - 1:
            totals['midpoint_pending'] = pending
        require(totals['offered'] == totals['local_done'] + totals['local_refused'] + totals['remote_offered'],
                'offered work does not reconcile')
        require(totals['remote_offered'] == totals['remote_admitted'] + totals['remote_refused'] and
                totals['remote_admitted'] == totals['remote_acknowledged'] + pending,
                'remote accounting does not reconcile')

    totals['pending'] = pending
    totals['effect_unacknowledged'] = totals['remote_effects'] - totals['remote_acknowledged']
    verdict = 'NO_REFUSAL_NO_SECOND_DAY_GROWTH'
    if totals['local_refused'] or totals['remote_refused']:
        verdict = 'REFUSALS'
    elif pending > totals['midpoint_pending']:
        verdict = 'BACKLOG_GREW_SECOND_DAY'
    return dict(totals, population=population, case=case['name'], domains=sum(domains), machine=sum(machine),
                assumed_service_s=sum(service) // STEP, one_way_steps=one_way,
                normal_offered_per_step=sum(demands), checks=18 * STEPS + 1 + (case['cross'] == 0),
                service_verdict=verdict, regional_demands=demands, regional_domains=domains)


def mix(number):
    number = ((number ^ (number >> 16)) * 0x7FEB352D) & MASK
    number = ((number ^ (number >> 15)) * 0x846CA68B) & MASK
    return number ^ (number >> 16)


def owner_reference(n, cross, seed):
    # This gathers the aggregate result in offer order, retaining only the last
    # one-hop local credit. The original Node campaign keeps all owner states.
    counts = [0] * 9
    fees, controls, total, previous_local_credit = 0, 0, 0, 0
    width = n // 4
    for owner in range(n):
        original = 16 + mix(owner + seed * 1009) % 17
        total += original
        if owner % width == 0:
            previous_local_credit = 0
        balance = original + previous_local_credit
        previous_local_credit = 0
        h = mix(owner + seed * 65_537)
        g = mix(owner + seed * 8191 + 17)
        remote = g % 100 < cross
        amount = 100 if h % 31 == 0 else 1 + h % 9
        extra = owner % 257 == 0
        controls += extra
        if h % 113 == 0 or h % 127 == 0 or balance < amount + 1 + remote:
            counts[8] += 1
            continue
        fees += 1
        if not remote:
            previous_local_credit = amount
            counts[1] += 1
        elif g % 10 >= 8:
            counts[2] += 1
            controls += extra
        else:
            returned = (g >> 8) % 4 == 0
            closed = (g >> 16) % 10 < 6
            counts[(6 if closed else 4) + returned] += 1
            fees += closed
            controls += 1 + extra + (closed and extra)
    return {'population': n, 'remote_intents_percent': cross, 'seed': seed, 'offered': n, 'local': counts[1],
            'funded': sum(counts[2:8]), 'refused': counts[8], 'paid': counts[6], 'refunded': counts[7],
            'pending': sum(counts[2:6]), 'collector_fees': fees, 'initial_and_final_toy_supply': total,
            'individual_field_comparisons': n * 4, 'negative_controls': controls, 'state_counts': counts}


def audit(frozen):
    expected = 'aebf098bac820b0c9d196cb95bd6378589f49f56290eb73c806f092c1b2b1b7c'
    require(sha256(frozen).hexdigest() == expected, 'original Atlas report differs from its registered source')
    original = json.loads(frozen)
    require(original['schema'] == 'sovereign.population-atlas.v1', 'wrong original report')
    cases = {row['name']: {k: int(v) if k in ('share', 'rate', 'cross', 'au', 'cap', 'link') else v
                           for k, v in row.items()} for row in original['case_definitions']}
    expected_pairs = set(product(map(int, original['assumptions']['populations']), cases))
    require(len(expected_pairs) == 684 and len(original['rows']) == 684, 'missing Atlas scenarios')
    compared = 0
    for values in original['rows']:
        recorded = dict(zip(original['columns'], values, strict=True))
        population, name = int(recorded['population']), recorded['case']
        require((population, name) in expected_pairs, 'missing or duplicate Atlas case')
        expected_pairs.remove((population, name))
        calculated = workload(population, cases[name])
        for key, value in recorded.items():
            require(str(calculated.get(key, 0)) == str(value), f'{population}:{name}:{key} differs')
            compared += 1

    require(len(original['explicit_cases']) == 36, 'missing semantic owner trials')
    owner_cases = product((1000, 10_000, 100_000, 1_000_000), (10, 50, 90), (11, 29, 71))
    for position, (n, cross, seed) in enumerate(owner_cases):
        require(owner_reference(n, cross, seed) == original['explicit_cases'][position],
                f'owner summary differs for {n}:{cross}:{seed}')
    return {'aggregate_cases': len(original['rows']), 'aggregate_fields_compared': compared,
            'independent_owner_summaries': 36, 'owner_intents_recomputed': 9_999_000,
            'frozen_report_bytes': len(frozen), 'frozen_report_sha256': sha256(frozen).hexdigest()}


def extension(contract, parameters):
    require((parameters['step_seconds'], parameters['horizon_steps']) == (STEP, STEPS), 'unregistered time profile')
    results = []
    for population, share, rate, profile in product(contract['populations'], contract['machine_shares'],
                                                     contract['machine_rates_per_second'], contract['profiles']):
        correlated = profile.startswith('correlated')
        case = {'name': profile, 'share': share, 'rate': rate, 'provision': 'adaptive', 'mode': 'steady',
                'cross': parameters['base_cross_basis_points'],
                'au': parameters['correlated_distance_au'] if correlated else parameters['normal_distance_au'],
                'cap': parameters['capacity_per_domain_per_second'], 'link': 0}
        bounds = (parameters['correlated_outage_start_step_inclusive'], parameters['correlated_outage_end_step_exclusive'])
        values = workload(int(population), case, rates=parameters['region_machine_rate_multipliers'],
                          links=parameters['link_bits_per_second_per_domain'],
                          pending_budget_seconds=parameters['pending_budget_seconds_of_service'],
                          outage=dict.fromkeys(parameters['correlated_failed_edges'], bounds) if correlated else {},
                          higher_demand={int(k): tuple(v) for k, v in parameters['correlated_higher_demand'].items()}
                          if correlated else {})
        values['machine_percent'] = share
        values['machine_rate_before_regional_multiplier_s'] = rate
        results.append(values)
    return results


def portable(value):
    if isinstance(value, dict):
        return {k: portable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [portable(v) for v in value]
    return str(value) if type(value) is int and abs(value) > (1 << 53) - 1 else value


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('frozen_report', type=Path)
    settings = parser.parse_args()
    require(settings.frozen_report.stat().st_size <= 1024 * 1024, 'original Atlas exceeds the read budget')
    frozen = settings.frozen_report.read_bytes()
    contract = (HERE / 'contract.json').read_bytes()
    profile = (HERE / 'atlas-profile.json').read_bytes()
    rows = extension(json.loads(contract)['experiments']['population_atlas_readback']['extension'],
                     json.loads(profile)['registered_workload'])
    print(json.dumps(portable({'status': 'PASS_MODEL_ONLY', 'original_audit': audit(frozen),
                              'registered_contract_sha256': sha256(contract).hexdigest(),
                              'registered_atlas_profile_sha256': sha256(profile).hexdigest(),
                              'extension_results': rows}), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
