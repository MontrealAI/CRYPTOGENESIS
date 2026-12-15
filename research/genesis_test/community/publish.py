"""Keyless TEST publisher. Reads public seals and enrolled witness statements only."""
import argparse
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import time
from cryptogenesis import browser_access, codec, crypto, history, wallet, wallet_network
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(item):
    return sha256(codec.canonical(item)).hexdigest()


def publish(path, value, replace=False):
    if path.exists() and not replace:
        check(wallet.read_json(path)==value,'changed original')
    else:
        wallet.write_json(path,value,replace=replace)
    path.chmod(0o640)


def replay(source, profile_pin, first, expected, destination=None, historical=False):
    profile = wallet.read_json(source/'profile.json')
    check(wallet_network.inspect_profile(profile,profile_pin)=='research','TEST profile')
    backend = StandardCrypto()
    chain = StandardNativeLedger(profile['genesis'],backend)
    check(browser_access.test_network(chain) and chain.genesis['native_asset']==dict(symbol='TEST',decimals=0)
          and 'founder_authority' not in chain.genesis,'valueless TEST only')
    policy, pin = profile['witness_policy'],profile['witness_pin']
    head = wallet.read_json(source/'head.json')
    check(expected==digest(head),'head digest')
    check(not (destination and historical),"no historical publication")
    now = head["statement"]["issued_at"] if historical else int(time.time())
    tip,keys = history.authenticate(policy,pin,head,at_unix=now,minimum_height=1)
    previous = None
    checked = []
    if destination:
        publish(destination/'profile.json',profile)
        if (destination/'head.json').exists():
            prior = wallet.read_json(destination/'head.json')
            floor,_ = history.authenticate(policy,pin,prior,at_unix=prior['statement']['issued_at'],minimum_height=1)
            history._check_previous(tip,floor)
    history._observes_history(keys)(chain,None)
    for h in range(1,tip['height']+1):
        checkpoint = wallet.read_json(source/f'{h}.json')
        if h==1:
            check(digest(checkpoint)==first,'origin')
        anchor,_ = history.authenticate(policy,pin,checkpoint,at_unix=checkpoint['statement']['issued_at'],
                                        previous=previous,minimum_height=h)
        check(anchor['height']==h and anchor['issued_at']<=tip['issued_at'],'height or issuance')
        seal = wallet.read_json(source/f'seal-{h}.json')
        chain = verify_certified(chain,seal,witness_keys=keys)
        check(anchor['block_id']==chain.tip and anchor['state_root']==chain.state_commitment(),'witness conflict')
        checked.append((digest(checkpoint),digest(seal)))
        previous = anchor
    check(chain.tip==tip['block_id'] and chain.state_commitment()==tip['state_root'],'terminal mismatch')
    if destination:
        # Recheck the precise source bytes before publication. The worker also
        # independently replays every new block before using any feed update.
        for h in range(1,tip['height']+1):
            cp = wallet.read_json(source/f'{h}.json')
            seal = wallet.read_json(source/f'seal-{h}.json')
            check(checked[h-1]==(digest(cp),digest(seal)),'inputs changed during replay')
            publish(destination/f'{h}.json',cp)
            publish(destination/f'block-{h}.json',seal['native_block'])
            # Explicit public projection only. Never expose the native source directory.
            publish(destination/f'seal-{h}.json',seal)
        history.authenticate(policy,pin,head,at_unix=int(time.time()),minimum_height=1)
        publish(destination/'head.json',head,replace=True)
    return chain


def deny(*args,**kwargs):
    raise RuntimeError('verification process cannot sign')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('profile_pin')
    parser.add_argument('first')
    parser.add_argument('head')
    parser.add_argument("--historical",action="store_true")
    parser.add_argument("--feed",type=Path)
    args = parser.parse_args()
    StandardCrypto.sign = crypto.OpenSSLCrypto.sign = crypto.OpenSSLCrypto.generate = deny
    if args.feed:
        lock = (args.feed/'.writer').open('a')
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    final = replay(args.source,args.profile_pin,args.first,args.head,args.feed,args.historical)
    print("ARCHIVED TEST at issuance" if args.historical else "VERIFIED TEST",final.chain_id,final.height,final.tip,final.state_commitment())
