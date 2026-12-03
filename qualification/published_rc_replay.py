"""Replay published RC evidence from a separately checked out implementation on Linux."""
from argparse import ArgumentParser
from hashlib import file_digest
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ARCHIVES = ('omega-assets-certified-reference.zip','productive-and-commercial-testnet.zip',
            'universal-evolution-testnet.zip','native-account-campaign.zip','universal-programmability.zip',
            'frontier-capture.zip', 'populated-continuity.zip', 'sponsor-bound-frontier-capture.zip',
            'populated-frontier-capture.zip')
MONEY = 'monetary-arithmetic.json'
WHEEL = 'cryptogenesis_omega-0.1.0-py3-none-any.whl'


def check(condition, message):
    if not condition:
        raise ValueError(message)


def checksum(path):
    check(path.is_file() and not path.is_symlink(), f'missing regular file {path.name}')
    with path.open('rb') as stream:
        return file_digest(stream,'sha256').hexdigest()


def extract(path, directory, commit):
    from qualification.public_evidence import verify_members
    with ZipFile(path) as archive:
        verify_members(archive,path.name)
        check(archive.read('source.txt').decode().strip() == commit, f'{path.name} belongs to another source')
        directory.mkdir()
        for item in archive.infolist():
            if item.is_dir():
                continue
            target = directory/item.filename
            target.parent.mkdir(parents=True,exist_ok=True)
            with archive.open(item) as original, target.open('xb') as dest:
                shutil.copyfileobj(original,dest)
    return directory


def anchored(path, archive_copy):
    from cryptogenesis.wallet import read_json
    pins = read_json(path)
    check(pins == read_json(archive_copy), f'published checkpoint differs from the producer anchor: {path.name}')
    return pins


def verify_installed_certificates(wheel, capture, retained_head, campaign, work, *, reconstruct_rc5=False):
    """Use the released CLI outside the checkout with the qualified runtime libraries."""
    work.mkdir()
    client = work / 'client'
    subprocess.run([sys.executable, '-I', '-m', 'pip', '--disable-pip-version-check', 'install',
                    '--no-index', '--no-deps', '--target', str(client), str(wheel)], cwd=work, check=True)
    env = {key: value for key, value in os.environ.items() if not key.startswith('PYTHON')}
    env['PYTHONPATH'] = str(client)
    python = [sys.executable, '-P', '-s']
    origin = subprocess.check_output([*python, '-c',
                                      'import sovereign_compute; print(sovereign_compute.__file__)'],
                                     cwd=work, env=env, text=True).strip()
    check(Path(origin).resolve().is_relative_to(client.resolve()), 'Frontier CLI did not load from the installed wheel')
    claims = json.loads((capture / 'claims.json').read_bytes())
    charter = json.loads((capture / 'charter.json').read_bytes())
    rights = work / 'rights.json'
    rights.write_text(json.dumps(charter['rights']), encoding='utf-8')
    receipts = {}
    totals = dict.fromkeys(('principal', 'paid', 'refunded', 'reserved'), 0)
    for reward, status in campaign['rewards'].items():
        kind = {'settled': 'certificate', 'refunded': 'refund_certificate'}[status]
        certificate, policy = work / 'certificate.json', work / 'policy.json'
        claim = claims[reward]
        if reconstruct_rc5 and reward == 'FC-S':
            check(campaign['source'] == '2804e9019a705b4ba2ef26cc6242256f7c985040' and status == 'refunded'
                  and kind not in claim, 'unexpected historic RC.5 refund format')
            agreement, references = work / 'rc5-agreement.json', work / 'rc5-signed-references.json'
            agreement.write_text(json.dumps(charter['agreements'][reward]), encoding='utf-8')
            references.write_text(json.dumps({'commission': claim['stages']['commission'],
                                              'resolution': claim['stages']['refund']}), encoding='utf-8')
            command = [*python, '-m', 'sovereign_compute.frontier_capture', 'certify-refund', capture,
                       agreement, references, '--source', campaign['source'], '--head', retained_head]
            certificate.write_bytes(subprocess.check_output(command, cwd=work, env=env, timeout=120))
        else:
            certificate.write_text(json.dumps(claim[kind]), encoding='utf-8')
        policy.write_text(json.dumps(charter['policies'][reward]), encoding='utf-8')
        command = [*python, '-m', 'sovereign_compute.frontier_capture', 'verify', capture, certificate,
                   '--source', campaign['source'], '--head', retained_head, '--policy', policy, '--rights', rights]
        receipt = json.loads(subprocess.check_output(command, cwd=work, env=env, timeout=120))
        check((receipt['reward_class'], receipt['status'], receipt['source'], receipt['head']) ==
              (reward, status, campaign['source'], campaign['head']), 'installed certificate differs from cold replay')
        for field in totals:
            totals[field] += receipt['accounting'][field]
        receipts[reward] = receipt
    check(all(value == campaign['accounting'][field] for field, value in totals.items()),
          'installed certificate accounting differs from cold replay')
    return {'wheel_sha256': checksum(wheel), 'totals': totals, 'receipts': receipts}


def replay(source, commit, assets, anchors, predecessor):
    check(sys.platform.startswith('linux'),'the certified replay lane requires Linux')
    check(re.fullmatch('[a-f0-9]{40}',commit),'select the exact target source commit')
    revision = subprocess.check_output(['git','--no-replace-objects','-C',str(source),'rev-parse','HEAD'],text=True).strip()
    check(revision == commit, 'separately checked out source differs from the release commit')
    status = subprocess.check_output(['git','-C',str(source),'status','--porcelain','--untracked-files=normal'],text=True)
    check(not status, 'use a clean independent source checkout')
    os.chdir(source)
    sys.path.insert(0,str(source))
    from cryptogenesis.wallet import read_json
    from qualification import (evolution_receipt, frontier_capture_campaign, frontier_capture_handoff, frontier_capture_workbench,
                               monetary_proofs, native_account_expansion, omega_assets_gate, populated_continuity,
                               populated_frontier_release,
                               omega_commerce_gate, omega_usage_gate, prague_scale, productive_native, public_commerce,
                               sponsor_capture_release, universal_compute)
    from qualification.unified_network import StandardCrypto
    results = {}
    names = ('asset-pins.json','asset-commerce-pins.json','asset-usage-pins.json','research-pins.json',
             'commerce-pins.json','evolution-pins.json','account-head.json','universal-head.json','storage-head.json',
             'frontier-capture-head.json','sponsor-bound-frontier-head.json','prague-scale-head.json',
             'populated-head.json','populated-recovery-pin.json','populated-frontier-head.json',
             'populated-frontier-recovery-pin.json',MONEY)
    anchor_hashes = {name:checksum(anchors/name) for name in names}
    workbench_name = frontier_capture_workbench.ASSET
    asset_hashes = {name:checksum(assets/name) for name in (*ARCHIVES,MONEY,workbench_name)}
    check(asset_hashes[MONEY] == anchor_hashes[MONEY], 'published SMT receipt differs from independent Actions original')
    with TemporaryDirectory(prefix='sovrc-data-') as folder, TemporaryDirectory(prefix='sr-',dir='/tmp') as private:
        tmp = Path(folder)
        # Native computation may spawn Unix sockets. A short local root avoids path-dependent socket limits.
        os.environ['TMPDIR'] = str(private)
        import tempfile
        tempfile.tempdir = str(private)
        asset, work, evolution, accounts, programs, capture, populated, sponsor = [
            extract(assets/name,tmp/str(i),commit) for i,name in enumerate(ARCHIVES)
            if name != populated_frontier_release.ASSET]
        rights = anchored(anchors/'asset-pins.json',asset/'pins.json')
        sale = anchored(anchors/'asset-commerce-pins.json',asset/'commerce/pins.json')
        anchored(anchors/'asset-usage-pins.json',asset/'usage/pins.json')
        results['asset_ownership_and_revocation'] = omega_assets_gate.verify(asset,rights)
        results['asset_sale_and_reversion'] = omega_commerce_gate.verify(asset/'commerce',sale)
        results['licensed_instrument_execution'] = omega_usage_gate.verify(asset/'usage')
        research = anchored(anchors/'research-pins.json',work/'research/pins.json')
        market = anchored(anchors/'commerce-pins.json',work/'commerce/pins.json')
        check(research == read_json(work/'research-pins.json') and market == read_json(work/'commerce-pins.json'),
              'published productive root and nested checkpoints differ')
        results['productive'] = productive_native.verify(work/'research',work/'harness',research)
        results['commercial'] = public_commerce.verify(work/'commerce',market)
        for label,published in (('productive','research.json'),('commercial','commerce.json')):
            check(results[label] == read_json(work/published), f'{label} receipts differ from actual cold execution')
        head = anchored(anchors/'evolution-pins.json',evolution/'pins.json')
        results['evolution'] = evolution_receipt.verify(evolution,head,commit)
        account_head = anchored(anchors/'account-head.json',accounts/'head.json')
        library = Path('/lib/x86_64-linux-gnu/libcrypto.so.3')
        backend = StandardCrypto(memory_library=str(library)) if library.is_file() else StandardCrypto()
        account_report = native_account_expansion.verify(accounts, account_head, backend=backend)
        check(account_report['certified_accounts'] > 32768, 'published native campaign did not cross the old capacity')
        results['account_expansion'] = account_report
        population_head = anchored(anchors/'populated-head.json', populated/'head.json')
        recovery_pin = anchored(anchors/'populated-recovery-pin.json', populated/'recovery-pin.json')
        prior_source = '2804e9019a705b4ba2ef26cc6242256f7c985040'
        prior_capture = extract(populated/'retained-rc5/frontier-capture.zip', tmp/'rc5-capture', prior_source)
        original_pin = read_json(source/'qualification/populated-capture-head.json')
        original_award = populated_continuity.capture_receipt(prior_capture, original_pin, prior_source)
        populated_report = populated_continuity.verify(populated, population_head, recovery_pin, original_award, 32776, backend)
        recorded = read_json(populated/'verification.json')
        # Each replay measures its own elapsed time. All ledger and custody observations must match.
        check(set(recorded) == set(populated_report) and all(recorded[k] == v for k, v in populated_report.items()
              if k != 'elapsed_ms'), 'populated recovery, obligations or custody differ from the published receipt')
        results['populated_continuity'] = populated_report
        restart_command = [sys.executable, '-m', 'qualification.populated_process_interruption', populated, tmp/'restarted',
                           '--head', anchors/'populated-head.json', '--recovery-pin', anchors/'populated-recovery-pin.json',
                           '--libcrypto', library]
        restarted = json.loads(subprocess.check_output(restart_command, cwd=source, timeout=900))
        check(restarted == read_json(populated/'interruption.json'), 'restarted observer differs from the published exercise')
        results['populated_process_recovery'] = restarted
        if (source/'qualification/partitioned_checkpoint.py').is_file():
            from qualification import partitioned_checkpoint

            producer = read_json(accounts/'partitioned-recovery.json')
            rebuilt = partitioned_checkpoint.qualify(accounts, account_head, tmp/'rebuilt-partitions',
                                                      bits=(producer['bits'] + 1) % 9)
            logical = ('head', 'root', 'sections', 'custody', 'wallet_balance')
            check(all(producer[key] == rebuilt[key] for key in logical),
                  'repartitioned recovery disagrees with the published record or custody')
            results['partitioned_account_recovery'] = rebuilt
        program_head = anchored(anchors/'universal-head.json',programs/'head.json')
        storage_head = anchored(anchors/'storage-head.json',programs/'storage/pins.json')
        results['universal_programs'] = universal_compute.verify(programs, program_head, backend)
        check(results['universal_programs'] == read_json(programs/'verification.json'),
              'published program and payment receipts differ from independent execution')
        results['program_storage'] = universal_compute.verify_storage(programs/'storage', storage_head, commit)
        scale = programs/'prague-scale'
        scale_head = anchored(anchors/'prague-scale-head.json',scale/'head.json')
        check((scale/'source.txt').read_text().strip() == commit,'Prague transition history belongs to another revision')
        results['prague_runtime_transition'] = prague_scale.verify(scale, scale_head, backend)
        check(results['prague_runtime_transition'] == read_json(scale/'verification.json'),
              'published Prague runtime transition differs from cold replay')
        capture_head = anchored(anchors/'frontier-capture-head.json',capture/'head.json')
        results['frontier_capture'] = frontier_capture_campaign.verify(capture, capture/'harness', capture_head)
        check(results['frontier_capture'] == read_json(capture/'verification.json'),
              'published frontier rewards, adverse results and licence differ from independent replay')
        results['installed_frontier_certificates'] = verify_installed_certificates(
            assets/WHEEL, capture, anchors/'frontier-capture-head.json', results['frontier_capture'], tmp/'wheel-check')
        results['sponsor_bound_and_historical_capture'] = sponsor_capture_release.verify(
            sponsor, anchors/'sponsor-bound-frontier-head.json', assets/WHEEL,
            populated/'retained-rc5/frontier-capture.zip', tmp/'sponsor-check', commit)
        results['installed_rc6_frontier_certificates'] = sponsor_capture_release.verify_predecessor(
            predecessor, assets/WHEEL, tmp/'rc6-check', source)
        # Complete the two earlier population exercises before extracting the additional gigabyte-scale history.
        # Their receipts and original published ZIPs are already retained.
        for old_workspace in (accounts, populated, tmp/'restarted', tmp/'rebuilt-partitions'):
            if old_workspace.is_dir():
                shutil.rmtree(old_workspace)
        prospective = extract(assets/populated_frontier_release.ASSET, tmp/'prospective-history', commit)
        prospective_pins = tmp/'prospective-pins'
        prospective_pins.mkdir()
        for name in populated_frontier_release.CHECKPOINTS:
            shutil.copyfile(anchors/('populated-frontier-' + name), prospective_pins/name)
        results['populated_frontier_capture'] = populated_frontier_release.verify(
            prospective, prospective_pins, tmp/'prospective-check', commit, library)
        results['frontier_capture_workbench'] = frontier_capture_workbench.verify(assets/workbench_name)
        check(results['frontier_capture_workbench'] == read_json(capture/'workbench.json'),
              'workbench source or manifest differs from the exact canonical build')
        results['frontier_capture_handoff'] = frontier_capture_handoff.exercise(assets/workbench_name, capture, capture_head)
        check(results['frontier_capture_handoff'] == read_json(capture/'workbench-handoff.json'),
              'released workbench handoff differs from the recorded unsigned native operation')
        # Use the actual archived index, with an expected decision obtained separately
        # from raw source rows under the prospectively committed dispatch workload.
        dispatch = subprocess.run([sys.executable, '-m', 'qualification.frontier_dispatch',
                                   str(capture/'study'/'transfer-index.json')],
                                  cwd=source, check=True, capture_output=True, timeout=120)
        schedule = json.loads(dispatch.stdout)
        decision = 'e8c10669cebdb7680972d0f4dbf33e88b6e8a66a7b2031585f9faedfd43b04bc'
        check(schedule['decision_sha256'] == decision,
              'archived meter index produced a different schedule from the raw-row reference')
        results['historical_dispatch'] = {field: schedule[field] for field in
                                          ('index_sha256', 'queue_sha256', 'decision_sha256', 'economic_scope')}
        results['monetary'] = monetary_proofs.cold_verify(assets/MONEY,'libz3')
    return {'schema':'sovereign.rc.published-linux-replay.v1','source':commit,'financial_authority':False,
            'producer_anchor_sha256':anchor_hashes,'release_asset_sha256':asset_hashes,'verified':results}


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('--source',type=Path,required=True)
    cli.add_argument('--commit',required=True)
    cli.add_argument('--assets',type=Path,required=True)
    cli.add_argument('--anchors',type=Path,required=True)
    cli.add_argument('--predecessor',type=Path,required=True)
    cli.add_argument('--output',type=Path,required=True)
    args = cli.parse_args()
    if not sys.flags.isolated:
        # The verifier program is distinct from the selected clean public source whose native code it loads.
        proc = subprocess.run([sys.executable,'-I','-B',str(Path(__file__).resolve()),*sys.argv[1:]])
        raise SystemExit(proc.returncode)
    output = args.output.resolve()
    result = replay(args.source.resolve(),args.commit,args.assets.resolve(),args.anchors.resolve(),args.predecessor.resolve())
    with output.open('x',encoding='utf-8') as stream:
        json.dump(result,stream,indent=2,sort_keys=True)
        stream.write('\n')
    print(f'Verified published Linux evidence at {args.commit}. Receipt {checksum(output)}')


if __name__ == '__main__':
    main()
