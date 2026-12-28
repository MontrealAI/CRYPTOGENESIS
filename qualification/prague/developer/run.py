"""Run an isolated developer journey against native seals; never connects to a live chain."""
from argparse import ArgumentParser
from pathlib import Path
import json
import os
from subprocess import check_output

from .rpc import HERE, OWNER, SECOND, account_alias, open_test, put, state_head


def run(root, library, solc, *, osaka=False):
    env = dict(os.environ, RUST_LOG='off', TEST_FROM='0x'+'ff'*11+'01'+'00'*7+'07', TEST_TO='0x'+'ff'*11+'01'+'00'*7+'08')
    def execute(*args):
        return check_output(args, cwd=HERE, env=env, text=True, timeout=420).strip()
    allowed = json.loads(execute('node','client.cjs','--plan'))
    source = execute('git','rev-parse','HEAD') if osaka else None
    env['TEST_OPENING'] = '4' if osaka else '2'
    with open_test(root, library, allowed, osaka_source=source) as (url, service):
        chain = service.history.ledger()
        if service.account != env['TEST_FROM'] or account_alias(chain, SECOND) != env['TEST_TO']:
            raise ValueError('unexpected native accounts')
        env.update(TEST_RUNTIME=chain.compute_config()["evm"], TEST_RPC=url, TEST_CHAIN=chain.chain_id, HARDHAT_NETWORK='native')
        options = ['--unlocked','--legacy','--gas-price','0','--gas-limit','2000000','--from',service.account,
                   '--rpc-url',url,'--rpc-timeout','90']
        output = execute('forge','create','contracts/Journal.sol:Journal','--broadcast',*options,
                                    '--nonce','0','--use',solc,'--offline','--json')
        result = json.loads(output[output.index('{'):])
        put(root,'forge.json',result)
        env['FORGE_TX'] = result['transactionHash']
        env['CAST_TX'] = execute('cast','send',result['deployedTo'],'record(uint256)','17',*options,
                                 '--async','--nonce','1')
        test = execute("node_modules/.bin/hardhat","test","--no-compile","test/journal.cjs")
        (root/"hardhat-test.txt").write_text(test)
        report = json.loads(execute('node','client.cjs'))
        env['TEST_JOURNAL'] = result['deployedTo']
        report.append(json.loads(execute('node','browser.cjs')))
        put(root,'clients.json',report)
        put(root,'head.json',state_head(service.history.ledger()))
        print(json.dumps(report,indent=2))


if __name__ == '__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('root', type=Path)
    cli.add_argument('--library',default='/lib/x86_64-linux-gnu/libcrypto.so.3')
    cli.add_argument('--solc',required=True)
    cli.add_argument('--osaka',action='store_true')
    args = cli.parse_args()
    run(args.root.resolve(), args.library, args.solc, osaka=args.osaka)
