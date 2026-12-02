"""Register and independently replay 129 distinct valueless meter-screening scopes at one native head."""

from argparse import ArgumentParser
from copy import deepcopy
from pathlib import Path
from statistics import median
from time import perf_counter_ns, process_time_ns

from cryptogenesis import application_storage, ledger, state_pages, wallet
from cryptogenesis.codec import canonical, digest
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from qualification import productive_frontier
from sovereign_compute import graph_catalogue, omega_assets, omega_campaign, productive_peak, proof_bundle
from sovereign_compute.batch_campaign import material

COUNT = 129
ACTOR = 'sponsor-0'
OBJECTIVE = 'hourly-cap-3225-w'


def document(number, observed, implementation):
    cap = 25 * number
    exceedances = [i*15 for i,total in enumerate(observed['windows_watt_minutes']) if total > 60*cap]
    binding = {'date':observed['date'], 'threshold_watts':cap, 'minutes_per_window':60,
               'exceedance_starts':digest('public-meter-cap-exceedances-v1',exceedances)}
    return {'schema':omega_assets.SCHEMA, 'type':'structural-capacity-fixture', 'version':'meter-peak-v1',
            'implementation':implementation, 'rights':digest('public-meter-cap-rights-v1','valueless digital screening'),
            'capabilities':[f'hourly-cap-{cap}-w'], 'extensions':{'research.measurement':binding}}


def _sources():
    date, raw = productive_frontier.raw_day('peak')
    peaks = productive_peak.peaks(raw,date)
    _, comparison = productive_frontier.conventional(raw)
    if peaks['windows_watt_minutes'] != [value for _,value in comparison]:
        raise ValueError('meter screening thresholds lack independent support')
    return peaks, omega_assets.artifact_commitment(Path(productive_peak.__file__))


def _measure(operation):
    start = perf_counter_ns(); cpu = process_time_ns()
    result = operation()
    return result, {'wall_ns':perf_counter_ns()-start, 'cpu_ns':process_time_ns()-cpu}


def _filesize(path):
    return sum(p.stat().st_size for p in path.rglob('*') if p.is_file())


def certify(path):
    path.mkdir(mode=0o700)
    for name in ('seals','descriptions','pages'):
        (path/name).mkdir()
    crypto, validators, keys, genesis = material()
    omega_campaign.policies(genesis)
    genesis['accounts'][ACTOR]['balance'] = 2_000_000  # Fixed before this local, valueless structural history starts.
    genesis['native_compute']['storage'] = scale_storage()
    chain = StandardNativeLedger(genesis, crypto)
    fixture = SealingFixture(chain, validators, keys)
    wallet.write_json(path/'genesis.json',genesis)
    source = _sources()
    costs = []
    def enroll(number):
        description = document(number,*source)
        proposal = omega_assets.prepare(fixture.ledger, ACTOR, 'register', number, {'description':description})['proposal']
        tx = fixture.ledger.transaction('compute', ACTOR, proposal['payload'],valid_for=1)
        fixture.include(ledger.envelope(tx,wallet.sign_message(crypto,keys[ACTOR],ledger.tx_message(tx))))
        wallet.write_json(path/'seals'/f'{fixture.ledger.height:08d}.json',fixture.seals[-1]);fixture.seals.clear()
        wallet.write_json(path/'descriptions'/f'{number}.json',description)
    for number in range(1,COUNT+1):
        _, cost = _measure(lambda:enroll(number)); costs.append(cost)
    proposal = omega_assets.prepare(fixture.ledger, ACTOR, 'operate', COUNT, {'capability':1})['proposal']
    tx = fixture.ledger.transaction('compute', ACTOR, proposal['payload'],valid_for=1)
    fixture.include(ledger.envelope(tx,wallet.sign_message(crypto,keys[ACTOR],ledger.tx_message(tx))))
    wallet.write_json(path/'seals'/f'{fixture.ledger.height:08d}.json',fixture.seals[-1])
    chain = fixture.ledger
    pins = {'chain_id':chain.chain_id,'height':chain.height,'tip':chain.tip,'root':chain.state_commitment()}
    wallet.write_json(path/'pins.json',pins)
    source = graph_catalogue.directory_source(path/'descriptions')
    generation = []; cursor = None
    while True:
        packet, elapsed = _measure(lambda:graph_catalogue.page(chain,source,goal=OBJECTIVE,account=ACTOR,after=cursor))
        generation.append(elapsed)
        wallet.write_json(path/'pages'/f'{len(generation):04d}.json',packet)
        cursor = packet['next']
        if cursor is None:
            break
    verified, cost = _measure(lambda:verify(path,pins))
    if verified['asset_records']!=COUNT:
        raise ValueError('capacity control did not reach the registered population')
    report = {'registration_samples':costs,'registration_wall_ns_median':int(median(c['wall_ns'] for c in costs)),
              'registration_wall_ns_sum':sum(c['wall_ns'] for c in costs),'page_build_samples':generation,
              'cold_verify':cost,'verified':verified,'seals_bytes':_filesize(path/'seals'),
              'metadata_bytes':_filesize(path/'descriptions'),'pages_bytes':_filesize(path/'pages'),
              'state_bytes':len(canonical(chain.state)), 'scope':'same-host structural certificates; one measured household day and 129 distinct hourly threshold scopes'}
    wallet.write_json(path/'measurement.json',report)
    return verified


def verify(path,pins):
    chain, replay = _measure(lambda:proof_bundle.load_history(path,pins))
    source = _sources()
    cursor = None; total = 0; matches = []; largest = 0; costs = []
    for n in range(1, 1 + len(list((path/'pages').iterdir()))):
        packet = wallet.read_json(path/'pages'/f'{n:04d}.json')
        if n > 1 and cursor is None:
            raise ValueError('additional page after certified end')
        cursor, cost = _measure(lambda:graph_catalogue.verify_page(chain,packet,goal=OBJECTIVE,account=ACTOR,expected_after=cursor))
        costs.append(cost)
        for row in packet['entries']:
            total += 1
            if row['contract'] != total or packet['descriptions'][str(total)] != document(total,*source):
                raise ValueError('unreproducible structural scope or discontinuous address')
            if row['matches']:
                matches.append({'ordinal':total, 'contract':row['contract'],'asset':row['asset'],'page':n})
        largest = max(largest,len(canonical(packet)))
    if cursor is not None or total!=COUNT or len(matches)!=1 or matches[0]['ordinal']!=COUNT:
        raise ValueError('incomplete pinned discovery scope')
    final_view = omega_assets.inspect(chain,COUNT,document(COUNT,*source),account=ACTOR)
    if final_view['principal']['operation_sequence']!=1 or not final_view['principal']['can_operate']:
        raise ValueError('missing owner-certified operation on the beyond-128 scope')
    def require_refusal(changed, after):
        try:
            graph_catalogue.verify_page(chain,changed,goal=OBJECTIVE,account=ACTOR,expected_after=after)
        except ledger.LedgerError:
            return True
        raise ValueError('invalid discovery page accepted')
    first = wallet.read_json(path/'pages'/'0001.json')
    second = wallet.read_json(path/'pages'/'0002.json')
    duplicate = deepcopy(first); duplicate['entries'][1] = duplicate['entries'][0]
    unpaid = deepcopy(first); unpaid['descriptions'].pop('1')
    refusals = {'duplicate_row':require_refusal(duplicate,None), 'missing_description':require_refusal(unpaid,None),
                'omitted_first_page':require_refusal(second,None), 'repeated_page':require_refusal(first,first['next'])}
    bad = deepcopy(packet);bad['entries'].clear()
    try:
        graph_catalogue.verify_page(chain,bad,goal=OBJECTIVE,account=ACTOR,expected_after=packet['after'])
    except ledger.LedgerError:
        omission_refused = True
    else:
        raise ValueError('omitted registry record accepted')
    return {'asset_records':total,'named_capabilities':total,'pages':len(costs),'max_page_bytes':largest,
            'operated_contract':COUNT, 'operation_sequence':1, 'other_refusals':refusals,
            'match':matches[0],'omitted_result_refused':omission_refused,'replay':replay,
            'page_verify_samples':costs,'trusted':pins}


def scale_storage():
    return {'profile':application_storage.PROFILE, 'pages':COUNT,
            'reserved_bytes':COUNT*state_pages.RECORD_RESERVES['contracts']}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('certify','verify')); parser.add_argument('directory',type=Path);parser.add_argument('--pins',type=Path)
    args = parser.parse_args()
    if args.action=='verify' and args.pins is None:
        parser.error('verification requires independently obtained --pins')
    result = certify(args.directory) if args.action=='certify' else verify(args.directory,wallet.read_json(args.pins))
    print(canonical(result).decode())


if __name__=='__main__':
    main()
