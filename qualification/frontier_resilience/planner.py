"""A planner for user-supplied retrospective scenarios, without external effects."""

from cryptogenesis.codec import canonical
from cryptogenesis.research_storage import sha256

from . import benchmark, lifecycle, solver, sparse, study, successor


def plan(request):
    if type(request) is not dict or set(request) != {'minutes', 'scenarios'}:
        raise ValueError('expected minutes and scenarios')
    minutes, scenarios = request['minutes'], request['scenarios']
    if type(minutes) is not int or not 1 <= minutes <= solver.DAY:
        raise ValueError('use 1 to 1440 minutes')
    if type(scenarios) is not list or not 1 <= len(scenarios) <= 3:
        raise ValueError('supply one to three historical scenarios')
    scope = lifecycle.discovery()
    profiles, samples, _ = study.load()
    inputs, answers = {}, []
    for case in scenarios:
        if type(case) is not dict or set(case) != {'date', 'queue', 'points'}:
            raise ValueError('each scenario requires date, queue and points')
        date = case['date']
        if type(date) is not str or date not in profiles or date in inputs:
            raise ValueError('use distinct authenticated transfer dates')
        queue, points = case['queue'], case['points']
        solver.validate(profiles[date], queue, points, minutes)
        inputs[date] = (profiles[date], samples[date], queue, points)
    qualified = successor.verify()['local_test_routes']
    for args in inputs.values():
        gold = study.checked(*args, minutes)
        profile, _, queue, points = args
        if 'priority' in qualified:
            benchmark._check(sparse.solve(profile, queue, points, 0), (gold[0], ()), 'priority')
        if 'single' in qualified:
            result = sparse.solve(profile, queue, points, minutes)
            benchmark._check(result, gold, 'maintenance')
            answers.append(result)
        else:
            answers.append(gold)
    worst, total, start = solver.recurring(answers)
    outputs = {}
    for (date, args), (base, curve) in zip(inputs.items(), answers, strict=True):
        priority = study.witness(*args, base)
        preserved = study.witness(*args, curve[start], start, minutes)
        ids = {step['id'] for step in preserved}
        outputs[date] = {
            'count_first_points': study.count_first(*args), 'priority_points': base, 'unrestricted': priority,
            'maintenance_points': curve[start], 'maintenance_plan': preserved,
            'declined': [j['id'] for j in args[2]['jobs'] if j['id'] not in ids],
            'points_by_start': list(curve)}
    return {'schema': 'sovereign.frontier-resilience.plan.v1', 'scope': lifecycle.TERMS,
            'request_sha256': sha256(canonical(request)), 'index_sha256': scope['index'],
            'start': start, 'end': start + minutes, 'worst_loss': worst, 'total_loss': total, 'days': outputs}


def compare(request):
    """Check all six durations for the same scenarios and return compact recommendations."""
    from . import batch

    qualified = successor.verify()['local_test_routes']
    if type(request) is not dict or set(request) != {'scenarios', 'minutes'}:
        raise ValueError('use the standard plan request')
    profiles, samples, _ = study.load()
    scenarios = request['scenarios']
    if (type(scenarios) is not list or not 1 <= len(scenarios) <= 3
            or type(request['minutes']) is not int or request['minutes'] not in batch.LENGTHS):
        raise ValueError('select a reference duration in the six-duration profile')
    answers = {}
    for case in scenarios:
        if type(case) is not dict or set(case) != {'date', 'queue', 'points'}:
            raise ValueError('each scenario requires date, queue and points')
        date, queue, points = case['date'], case['queue'], case['points']
        if type(date) is not str or date not in profiles or date in answers:
            raise ValueError('use distinct authenticated transfer dates')
        solver.validate(profiles[date], queue, points, request['minutes'])
        expected = tuple(study.oracle.optimum(samples[date], queue, points, m) for m in batch.LENGTHS)
        for name, method in batch.METHODS.items():
            results = method(profiles[date], queue, points, batch.LENGTHS)
            batch.check(results, expected, name)
            if name == 'parent':
                answers[date] = results
        if 'batch' in qualified:
            candidate = sparse.solve_many(profiles[date], queue, points, batch.LENGTHS)
            batch.check(candidate, expected, 'batch')
            answers[date] = candidate
    recommendations = []
    for i, m in enumerate(batch.LENGTHS):
        worst, total, start = solver.recurring([v[i] for v in answers.values()])
        schedules = {}
        for case in scenarios:
            date = case['date']
            score = answers[date][i][1][start]
            schedules[date] = study.witness(profiles[date], samples[date], case['queue'], case['points'],
                                            score, start, m)
        recommendations.append({'minutes': m, 'start': start, 'end': start + m, 'worst_loss': worst,
                                'total_loss': total, 'schedules': schedules})
    return {'scope': lifecycle.TERMS, 'request_sha256': sha256(canonical(request)),
            'reference_minutes': request['minutes'], 'recommendations': recommendations}
