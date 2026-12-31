"""Cost thresholds for E. Published assumptions, no order and no ledger access."""
from pathlib import Path
import json
from fractions import Fraction as F
from statistics import median
D=Path(__file__).resolve().parent
def load(name):return json.loads((D/name).read_bytes())
def measure():
    timing=load('e_timings.json');a=load('next.json')
    prior=load('challenger.json')['batches']
    times={k:median(i['total_ns'] for i in v) for k,v in timing.items()}
    sizes={k:v[0]['bytes'] for k,v in timing.items()}
    delta=sizes['zlib9']-sizes['bz2']
    overhead=(D/'alternative.py').stat().st_size
    # Charge all additional recorded experimentation for the candidate to the first update.
    search=sum(v['production_ns']+v['test_ns'] for v in prior.values())
    search+=sum(v['comparison_cpu_ns'] for v in a['byte_controls'].values())
    search+=a['production_cpu_ns']+a['test_cpu_ns']+sum(t['total_ns'] for v in timing.values() for t in v)
    seconds=F(times['bz2']-times['zlib9'],10**9)
    per_second=(F(1)+F(100,1000)*F(15,100))/3600
    def decimal(x):return round(float(x),10)
    cases=[]
    for label,extra in [('already_installed',0),('first_deployment',overhead)]:
        initial=F(0) if not extra else F(2)+F(search,10**9)*per_second
        for price in [F(1,10),F(10),F(1000)]:
            # One copy of code to one operator. Variable is deliveries of one final tested packet.
            one_copy=(delta-extra)*price/10**9-seconds*per_second-initial
            threshold=int(((seconds*per_second+initial)*10**9/price+extra)//delta)+1
            cases.append(dict(case=label,conditional_CAD_per_decimal_GB=decimal(price),first_strict_win_copies=threshold,
                    net_advantage_one_copy_CAD=decimal(one_copy),least_cost_of_two='bz2' if one_copy>0 else 'zlib9'))
    return dict(stage='Technical consumption only, no commercially approved quote',decision='ABSTAIN',
          reason='No verified buyer, funded offer, complete cost coverage or independent commercial reviewer.',
          scope='Matched infrastructure, support, storage, technology rights, access, review policy and quality. Charge differential resource costs only. No estimated demand or projected sales.',
          assumptions={'host_excluding_energy_CAD_per_CPU_hour':1,'watts_per_active_core':100,'CAD_per_kWh':0.15,
                       'additional_fixed_adaptation_CAD_first_deployment':2,'copies':'Repeated distribution of the same verified update from a single already authorized endpoint. No new orders or extra production. If code is distributed to every recipient, its measured uncompressed incremental bytes are charged on every copy.'},
          required_unpriced=['onboarding','acquisition','engineering','development','rights clearance','research','human work','inference','reviewer financing','support','maintenance','failure and retries','late collection','capital','network service','refund remedies'],
          measured_total_CPU_ns_median=times,recorded_extra_search_CPU_ns=search,
          packet_bytes=sizes,saving_per_packet=delta,incremental_raw_script_bytes=overhead,
          installed_only_break_even_CAD_per_decimal_GB_one_copy=decimal(seconds*per_second*10**9/delta),
          cases=cases)
if __name__=='__main__':print(json.dumps(measure(),sort_keys=True,indent=2))
