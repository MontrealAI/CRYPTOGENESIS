"""Durable, checksummed trial-block journals and independently accounted interrupted partial attempts."""
from pathlib import Path
import time
from .common import data,file_hash,require,save


def completed(folder, repeat, arms, ids):
    marker=folder/'measurement-checkpoints'/f'{repeat}.json'
    if not marker.is_file():return None
    record=data(marker);expected={f'cases/{name}/trials/{arm}/{repeat}.json' for name in ids for arm in arms}
    require(record['repeat']==repeat and set(record['original_sha256'])==expected,'partial or mixed claimed repeat')
    for path,sha in record['original_sha256'].items():require(file_hash(folder/path)==sha,'resumed completed measurement changed')
    return record


def seal(folder,repeat,arms,ids,boot_ns):
    paths=[f'cases/{name}/trials/{arm}/{repeat}.json' for name in ids for arm in arms]
    record={'repeat':repeat,'warm_start_ns':boot_ns,'original_sha256':{n:file_hash(folder/n) for n in paths}}
    save(folder/'measurement-checkpoints'/f'{repeat}.json',record)


def preserve_partial(folder,repeat):
    partial=sorted((folder/'cases').glob(f'*/trials/*/{repeat}.json'))
    boot=folder/'measurement-starts'/f'{repeat}.json'
    if not partial and not boot.exists():return
    dest=folder/'interrupted-attempts'/f'block-{repeat}-{time.time_ns()}'
    paths=partial+([boot] if boot.exists() else []);evidence={};cost={};unknown=False
    for path in paths:
        relative=path.relative_to(folder);target=dest/relative;target.parent.mkdir(parents=True,exist_ok=True);path.rename(target);evidence[str(relative)]=file_hash(target)
        try:
            v=data(target)
            if 'trial' in v:
                arm=v['trial']['arm'];cost[arm]=cost.get(arm,0)+v['trial']['elapsed_ns']
            elif 'warm_start_ns' in v:cost['R']=cost.get('R',0)+v['warm_start_ns']
        except (KeyError,ValueError,OSError):unknown=True
    save(dest/'interruption.json',{'repeat':repeat,'preserved_original_sha256':evidence,'known_failed_effort_ns':cost,'inflight_elapsed_fully_metered':False,'partial_record_unreadable':unknown,'action':'Repeat the entire incomplete randomized block with a fresh independently booted warm service. Original attempts remain recorded.'})
