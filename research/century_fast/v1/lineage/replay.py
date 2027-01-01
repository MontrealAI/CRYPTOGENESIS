"""Offline verification. Exact public CHRONOS sources are executed in a fresh directory."""
import argparse
import csv
from dataclasses import replace
import hashlib
import importlib.util
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PINS = json.loads((HERE / 'pins.json').read_bytes())

def require(ok, label):
    if not ok:
        raise ValueError(label)

def check(data, spec, label):
    require(hashlib.sha256(data).hexdigest() == spec['sha256'], label + ' hash')
    if 'bytes' in spec:
        require(len(data) == spec['bytes'], label + ' length')
    if 'git_blob' in spec:
        blob = f'blob {len(data)}\0'.encode() + data
        require(hashlib.sha1(blob).hexdigest() == spec['git_blob'], label + ' blob ID')

def perturb(phase, axes):
    if phase.name == 'pre-transition':
        return phase
    return replace(phase,
        price=phase.price // (10 if 'price-10pct' in axes else 2 if 'price' in axes else 1),
        max_reach=phase.max_reach // (10 if 'reach' in axes else 1),
        accept_bps=phase.accept_bps // (2 if 'acceptance' in axes else 1),
        physical_growth_bps=100 if 'commissioning' in axes else phase.physical_growth_bps)

def sensitivities(work):
    # Independent reconstruction of the experimental design, using the frozen engine.
    spec = importlib.util.spec_from_file_location('v2replay', work / 'chronos_fast_transition.py')
    model = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = model
    spec.loader.exec_module(model)
    factors = ('price', 'reach', 'acceptance', 'commissioning')
    designs = [s for k in range(5) for s in combinations(factors, k)] + [('price-10pct',)]
    original = model.PHASES
    with (work/'sensitivity.csv').open('w', newline='') as out:
        csvout = csv.writer(out, lineterminator='\n')
        csvout.writerow(['variant','tip','agi_net_cents_2029_12','asi_ttm_net_cents_2030_12','asi_ttm_net_cents_2032_12'])
        for design in designs:
            key = '+'.join(design) or 'baseline'
            model.PHASES = tuple(perturb(p, design) for p in original)
            config = replace(model.CASES[0], name='price-10pct-price' if key=='price-10pct' else key if design else 'FAST-TAKEOFF')
            trial = model.simulate(config)
            rows = trial['rows']
            require(len(rows) == 408, key)
            cash = config.assumed_open_cash
            agi = 0
            for i, row in enumerate(rows):
                d = row['delta']
                balances = row['modeled_sov_atom_balances']
                require(min(balances.values())>=0 and sum(balances.values()) == 10**18, key+' atoms')
                require(cash == row['cash_open'] and cash >= d['full_operating_cost_cents'], key+' solvency')
                cash += d['gross_collected_cents'] - d['full_operating_cost_cents'] - d['reinvestment_cents']
                require(cash == row['cash_close'] >= 0, key+' close')
                require(d['recorded'] * row['price_cents'] - d['full_operating_cost_cents'] == d['qualified_net_cents'], key+' net')
                if 6 <= i < 36:
                    agi += d['qualified_net_cents']
                require(agi == row['agi_era_cumulative_net_cents'], key+' AGI')
                ttm = sum(x['delta']['qualified_net_cents'] for x in rows[i-11:i+1]) if i>=47 else None
                require(ttm == row['asi_trailing_12_net_cents'], key+' ASI')
            csvout.writerow([key, trial['tip'], agi, rows[47]['asi_trailing_12_net_cents'], rows[71]['asi_trailing_12_net_cents']])
    check((work/'sensitivity.csv').read_bytes(), PINS['expected']['sensitivity.csv'], '17 stresses')
    require((work/'sensitivity.csv').read_bytes()==(HERE/'sensitivity.csv').read_bytes(), 'sensitivity excerpt')

def replay(work):
    for name, spec in PINS['sources'].items():
        data = (HERE/'frozen'/name).read_bytes()
        check(data, spec, name)
        (work/name).write_bytes(data)
    commands = [
        ('capture-fast-v2-report.json','chronos_fast_transition.py'),
        ('capture-fast-v2-en-fr.csv','chronos_fast_transition.py','--annual-data'),
        ('fast-v2-audit.json','audit_fast_v2.py'),
        ('capture-fast-v2-audit.json','audit_fast_transition.py'),
        ('BOOTSTRAP-SENSITIVITY.json','bootstrap_sensitivity.py'),
        ('fast-v3-policy-results.json','chronos_policy_lab.py'),
        ('fast-v3-policy-audit.json','audit_policy_results.py')]
    for name, script, *args in commands:
        output = subprocess.check_output([sys.executable,'-E','-s','-B','-X','utf8',script,*args], cwd=work)
        check(output, PINS['expected'][name], name)
        (work/name).write_bytes(output)
    with (work/'capture-fast-v2-en-fr.csv').open(newline='') as f:
        rows = list(csv.reader(f))
    selected = [rows[0]]+[r for r in rows[1:] if r[0]=='FAST-TAKEOFF']
    with (HERE/'reference.csv').open(newline='') as f:
        require(len(selected)==409 and selected==list(csv.reader(f)), 'primary historical export')
    sensitivities(work)
    audit = json.loads((work/'fast-v3-policy-audit.json').read_bytes())
    print(json.dumps(dict(
        scope='Historical economic models only / Modèles économiques historiques uniquement',
        status='PASS', source_snapshots=len(PINS['sources']),
        byte_matched_historical_exports=[c[0] for c in commands],
        csv_rows=len(rows)-1, historical_months=len(selected)-1, primary_tip=selected[-1][-1],
        separate_arithmetic_audit_rows=json.loads((work/'capture-fast-v2-audit.json').read_bytes())['monthly_rows'],
        matched_sensitivity_paths=17, matched_sensitivity_months=17*408,
        bootstrap_variants=json.loads((work/'BOOTSTRAP-SENSITIVITY.json').read_bytes())['scenarios'],
        bounded_policy_pairs=audit['comparisons'], normalized_minimax=audit['ranked_policies'][0]
    ), ensure_ascii=False, indent=2))

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,help='Optional new directory for complete regenerated files')
    opts = parser.parse_args()
    if opts.out:
        opts.out.mkdir()
        replay(opts.out.resolve())
    else:
        with tempfile.TemporaryDirectory() as tmp:
            replay(Path(tmp))
