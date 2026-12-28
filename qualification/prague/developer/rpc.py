"""Serial, disposable, single-operator TEST adapter. No external signer or genesis inputs."""
from base64 import b64encode
from contextlib import contextmanager
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json

from eth_hash.auto import keccak
from cryptogenesis import backup, ledger, submission, wallet, wallet_sdk
from cryptogenesis.codec import CodecError, canonical, digest, loads
from cryptogenesis.wallet_app import WalletApplication
from qualification.ethereum_wallet_handoff import RetainedHistory, account_alias, put, serving
from qualification.checkpoint_sync import state_head
from qualification.prague.erc1155.native_port import NativeCampaign, StandardCrypto, seal_reader
from sovereign_compute import ethereum_intent as intent, evm, native_sdk, prague, prague_rpc as rpc

OWNER = 'sponsor-0'
SECOND = 'sponsor-1'
BASE = 'fdcfd75da2920ef686804ef3ae4a28ef19d9de0d'
HERE = Path(__file__).resolve().parent
need = intent.require


def bloom(logs):
    bits = 0
    for event in logs:
        for value in [event['address'], *event['topics']]:
            h = keccak(bytes.fromhex(value[2:]))
            for pos in (0, 2, 4):
                bits |= 1 << (int.from_bytes(h[pos:pos+2], 'big') & 2047)
    return f'0x{bits:0512x}'


class Index:
    """Only the fixture's one-message blocks have an Ethereum projection."""
    def __init__(self):
        self.events = rpc.CertifiedEvents()
        self.blocks = {}
        self.transactions, self.receipts, self.views = {}, {}, {}

    def add(self, chain, seal):
        body = seal['native_block']['body']
        txs = body['transactions']
        self.events.add(chain, txs, body['state_root'])
        self.view = rpc.CheckpointView(chain, self.events)
        self.views[chain.height] = self.view
        self.blocks[chain.height] = {
            'hash':self.view.projected_hash, 'number':hex(chain.height),
            'parentHash':rpc.projected_block_hash(body['parent_hash']),
            'nativeBlockId':chain.tip, 'nativeStateRoot':body['state_root'],
            'nativeTransactionIds':['0x'+submission.transaction_id(tx) for tx in txs],
            'transactions':[], 'gasUsed':'0x0', 'logsBloom':bloom(self.events.blocks[chain.height])}
        if 'timestamp' in body:
            self.blocks[chain.height]['timestamp'] = hex(body['timestamp'])
        if len(txs) != 1 or txs[0]['body']['kind'] != 'compute':
            return
        packet, = txs
        tx = packet['body']
        payload = tx['payload']
        need(payload['action'] in ('evm_create', 'evm_call'), 'expected EVM')
        key = '0x' + submission.transaction_id(packet)
        original = self.events.receipts[key]
        receipt = original['receipt']
        result = receipt['evm']
        args = payload['input']
        target = '0x' + args['to'] if 'to' in args else None
        common = {'blockHash': self.view.projected_hash, 'blockNumber': hex(chain.height),
                  'transactionIndex': '0x0', 'from': account_alias(chain, tx['actor']), 'to': target,
                  'nativeFee': hex(receipt['fee']), 'nativeChainId': chain.chain_id,
                  'nativeStateRoot': body['state_root'], 'nativeBlockId': chain.tip,
                  'nativeValidUntil': hex(tx['valid_until'])}
        self.transactions[key] = dict(common, hash=key, input='0x'+args['data'], gas=hex(args['gas']),
                                      nonce=hex(tx['nonce']), value=hex(args['value']), gasPrice='0x0')
        logs = self.events.blocks[chain.height]
        ok = result['outcome'] == 'success'
        used = hex(result['gas_used'])
        self.blocks[chain.height].update(transactions=[key], gasUsed=used)
        self.receipts[key] = dict(common, type='0x0', nativeEnvelope='compute', transactionHash=key, status=hex(int(ok)),
                                  gasUsed=used, cumulativeGasUsed=used, effectiveGasPrice='0x0',
                                  contractAddress='0x'+result['address'] if target is None and ok else None,
                                  logs=logs, logsBloom=bloom(logs))


class ReplayReads:
    """Retained read surface. No wallet, filter cursors or signing routes."""
    def __init__(self, index, chain):
        self.index = index
        self.history = SimpleNamespace(ledger=lambda: chain)
        self.chain_id = chain.chain_id
        self.account = account_alias(chain, OWNER)

    # Only explicitly reviewed, side-effect-free extensions enter a batch.
    # Other methods go to the existing read-only checkpoint dispatcher.
    BATCH_READS = frozenset({
        'eth_accounts', 'eth_gasPrice', 'eth_getTransactionReceipt', 'eth_getTransactionByHash',
        'eth_getBlockByHash', 'eth_getBlockByNumber', 'eth_getBlockReceipts',
        'eth_getBlockTransactionCountByHash', 'eth_getBlockTransactionCountByNumber',
        'eth_getTransactionByBlockHashAndIndex', 'eth_getTransactionByBlockNumberAndIndex',
        'eth_getTransactionCount', 'eth_getBalance', 'eth_getCode', 'eth_getStorageAt',
        'eth_call', 'eth_estimateGas', 'sovereign_quote',
    })

    def dispatch(self, raw):
        if len(raw) > rpc.MAX_REQUEST:
            return rpc.error_response(None, rpc.RpcError(-32005, 'request too large'))
        try:
            req = loads(raw)
        except ValueError:
            return self.index.view.dispatch(raw)
        if type(req) is not list:
            return self._one(req, single=True)
        if not req or len(req) > rpc.MAX_BATCH_REQUESTS:
            return self.index.view.dispatch(raw)
        costs = dict(rpc.BATCH_EXECUTION_COST, eth_estimateGas=2, sovereign_quote=1)
        if sum(costs.get(r['method'], 0) for r in req
               if type(r) is dict and type(r.get('method')) is str) > rpc.MAX_BATCH_EXECUTIONS:
            return rpc.error_response(None, rpc.RpcError(-32005, 'Read batch execution budget exceeded'))
        answers = [self._one(r) if type(r) is dict and type(r.get('method')) is str
                   and r['method'] in self.BATCH_READS else self.index.view._dispatch_request(r)
                   for r in req]
        try:
            canonical(answers)
        except CodecError:
            return rpc.error_response(None, rpc.RpcError(-32005, 'Read batch response is too large'))
        return answers

    def _one(self, req, *, single=False):
        if type(req) is not dict or req.get('jsonrpc') != '2.0' or type(req.get('id')) not in (str, int) or (
                type(req.get('params', [])) is not list or type(req.get('method')) is not str or
                set(req) - {'jsonrpc', 'method', 'params', 'id'}):
            return self.index.view._dispatch_request(req)
        method, params = req['method'], req.get('params', [])
        try:
            result = self.handle(method, params, req) if single else self.read(method, params, req)
            if result is NotImplemented:
                return self.index.view._dispatch_request(req)
            return {'jsonrpc':'2.0', 'id':req['id'], 'result':result}
        except rpc.RpcError as e:
            return rpc.error_response(req['id'], e)
        except (KeyError, ValueError, TypeError) as e:
            return rpc.error_response(req['id'], rpc.RpcError(-32000, str(e)[:180]))

    def handle(self, method, params, req):
        return self.read(method, params, req)

    def read(self, method, params, req):
        chain = self.history.ledger()
        block_methods = {
            'eth_getBlockByHash', 'eth_getBlockByNumber', 'eth_getBlockReceipts',
            'eth_getBlockTransactionCountByHash', 'eth_getBlockTransactionCountByNumber',
            'eth_getTransactionByBlockHashAndIndex', 'eth_getTransactionByBlockNumberAndIndex',
        }
        if method in block_methods:
            tag, *options = params
            by_hash = 'Hash' in method or (method == 'eth_getBlockReceipts'
                                           and isinstance(tag, str) and len(tag) == 66)
            if by_hash:
                height = self.index.events.hashes.get(rpc.word(tag))
            else:
                height = chain.height if tag in ('latest','safe','finalized') else rpc.quantity(tag)
            block = self.index.blocks.get(height)
            if method.startswith('eth_getTransactionByBlock'):
                index, = options
                offset = rpc.quantity(index)
                if not block or offset >= len(block['transactions']):
                    return None
                return self.index.transactions[block['transactions'][offset]]
            if method.startswith('eth_getBlockTransactionCount') or method == 'eth_getBlockReceipts':
                need(not options, 'unexpected block arguments')
                if not block:
                    return None
                if method == 'eth_getBlockReceipts':
                    return [self.index.receipts[k] for k in block['transactions']]
                return hex(len(block['transactions']))
            full, = options
            need(type(full) is bool, 'choose transaction detail')
            if block and full:
                return {**block, 'transactions':[self.index.transactions[k] for k in block['transactions']]}
            return block
        if method == 'eth_accounts' and not params:
            return [self.account]
        if method == 'eth_gasPrice' and not params:
            return '0x0'
        if method in ('eth_getTransactionReceipt', 'eth_getTransactionByHash'):
            key, = params
            table = self.index.receipts if method.endswith('Receipt') else self.index.transactions
            return table.get(rpc.word(key))
        if method in ('eth_estimateGas', 'sovereign_quote'):
            need(len(params) == 1 or (len(params) == 2 and params[1] == 'latest'), 'latest state only')
            tx = dict(params[0])
            tx.setdefault('nonce', hex(chain._state['accounts'][OWNER]['nonce']))
            tx.setdefault('gas', hex(evm.MAX_GAS))
            _, body = intent.prepare(chain, OWNER, tx, chain_id=self.chain_id, max_fee=2_100_000)
            result = native_sdk.simulate(chain, body)['execution']
            if result.get('evm', {}).get('outcome') == 'reverted':
                raise rpc.RpcError(3, 'Execution reverted', '0x' + result['evm']['output'])
            need(result['status'] == 'committed', 'simulation failed')
            limit = body['payload']['input']['gas']
            if method == 'eth_estimateGas':
                used = result['evm']['gas_used']
                estimate = min(limit, used + used // 5 + 5000)
                tx['gas'] = hex(estimate)
                _, trial = intent.prepare(chain, OWNER, tx, chain_id=self.chain_id, max_fee=2_100_000)
                ok = native_sdk.simulate(chain, trial)['execution']['status'] == 'committed'
                return hex(estimate if ok else limit)
            return {'body':body, 'head':state_head(chain), 'simulatedGas':hex(result['evm']['gas_used'])}
        if method in ('eth_getTransactionCount','eth_getBalance','eth_getCode','eth_getStorageAt','eth_call'):
            need(params, 'missing block selector')
            tag = params[-1]
            if tag in ('latest','finalized','safe','pending'):
                view = self.index.view
            elif type(tag) is dict:
                if 'blockHash' in tag:
                    height = self.index.events.hashes.get(rpc.word(tag['blockHash']))
                elif 'blockNumber' in tag:
                    height = rpc.quantity(tag['blockNumber'])
                else:
                    raise rpc.RpcError(-32602, 'missing block selector')
                view = self.index.views.get(height)
                if not view:
                    raise rpc.RpcError(-32001, 'outside retained history')
                view.require_block(tag)
            elif type(tag) is str:
                view = self.index.views.get(rpc.quantity(tag))
                need(view, 'outside retained history')
            else:
                return NotImplemented
            answer = view._dispatch_request({**req, 'params':[*params[:-1], 'latest']})
            if 'error' in answer:
                raise rpc.RpcError(answer['error']['code'], answer['error']['message'], answer['error'].get('data'))
            return answer['result']
        return NotImplemented


class LocalTest(ReplayReads):
    def __init__(self, root, fixture, history, app, pool, password, allowed):
        self.root, self.fixture, self.history = root, fixture, history
        self.app, self.pool, self.password = app, pool, password
        self.allowed = allowed
        self.index = Index()
        self.chain_id = history.ledger().chain_id
        self.account = account_alias(history.ledger(), OWNER)
        self.index.add(history.ledger(), fixture.seals[-1])
        self.index.published = history.ledger().height
        self.filters = {}
        self.next_filter = 1
        self.used = {}
        self.halted = False
        self.review_only = False

    def send(self, message, review=None):
        need(not self.review_only or review is not None, 'reviewed native intent required')
        need(not self.halted, 'reconcile prior transaction before signing')
        need(type(message) is dict and 'nonce' in message, 'explicit native nonce required')
        nonce = rpc.quantity(message['nonce'])
        if nonce in self.used:
            prior, key, prior_review = self.used[nonce]
            need(message == prior and review == prior_review, 'conflicting transaction')
            return key
        need(len(self.used) < 20, 'disposable campaign complete')
        chain = self.history.ledger()
        draft, body = intent.review(self.app, OWNER, message, chain_id=self.chain_id, max_fee=2_100_000)
        if review is not None:
            need(canonical(review) == canonical({'body':body, 'head':state_head(chain)}),
                 'stale or changed wallet review')
        args = body['payload']['input']
        need(args['value'] == 0, 'valueless qualification only')
        if 'to' in args:
            code = chain._state['compute']['evm'][args['to']]['code']
            need(args['data'] in self.allowed['calls'].get(code, []), 'unregistered operation')
        else:
            need(args['data'] in self.allowed['deploy'], 'unregistered creation')
        fields = {'request': draft['request'], 'approval': draft['review']['approval']}
        signed = self.app.sign({**fields, 'credentials': [{'vault': 'owner', 'purpose': 'authorize',
                                 'password': b64encode(self.password.encode()).decode('ascii')}]})
        assembly = self.app.assemble({**fields, 'fragments': [signed['fragments']]})
        self.halted = True
        identifier = intent.submit(self.app, body, assembly)
        blocks = [s['native_block'] for s in self.fixture.seals]
        plans = self.pool._plans(chain, blocks, reserve=False, count=1)
        need(len(plans) == 1 and plans[0][0] == identifier, 'unexpected admission order')
        self.fixture.include(plans[0][1]['transactions'][0])
        seal = self.fixture.seals[-1]
        head = state_head(self.fixture.ledger)
        put(self.root, f"seals/{head['height']:08d}.json", seal)
        self.history.advance(head)
        after = self.history.ledger()
        self.pool._plans(after, blocks+[seal['native_block']], reserve=False, count=1)
        need(self.history.receipt(identifier)['state'] == 'verified', 'missing native certificate')
        proof = native_sdk.record_proof(after, 'receipts', identifier)
        verified = native_sdk.verify_record_proof(proof, head['state_root'], 'receipts', identifier)
        need(verified == after.state['compute']['receipts'][identifier], 'receipt proof mismatch')
        put(self.root, identifier + '.json', {'head': head, 'proof': proof})
        self.index.add(after, seal)
        key = '0x' + identifier
        need(key in self.index.receipts, 'missing projected receipt')
        self.index.published = after.height
        self.used[nonce] = (message, key, review)
        self.halted = False
        return key

    def handle(self, method, params, req):
        chain = self.history.ledger()
        if method == 'eth_newBlockFilter':
            need(not params and len(self.filters) < 16, 'invalid or excessive filters')
            key = hex(self.next_filter)
            self.next_filter += 1
            self.filters[key] = (None, chain.height+1, chain.height+1)
            return key
        if method == 'eth_newFilter':
            criteria, = params
            need(type(criteria) is dict and len(self.filters) < 16, 'invalid or excessive filters')
            need('blockHash' not in criteria and criteria.get('toBlock','latest') == 'latest', 'range filter only')
            self.index.events.get_logs([criteria], chain.height)
            tag = criteria.get('fromBlock','latest')
            first = chain.height + 1 if tag == 'latest' else rpc.quantity(tag)
            key = hex(self.next_filter)
            self.next_filter += 1
            self.filters[key] = (criteria, first, first)
            return key
        if method in ('eth_getFilterChanges','eth_getFilterLogs','eth_uninstallFilter'):
            key, = params
            rpc.quantity(key)
            if method == 'eth_uninstallFilter':
                return self.filters.pop(key,None) is not None
            need(key in self.filters, 'unknown filter')
            criteria, first, cursor = self.filters[key]
            if criteria is None:
                need(method == 'eth_getFilterChanges', 'block filters only return changes')
                hashes = [self.index.blocks[h]['hash'] for h in range(cursor, chain.height+1)]
                self.filters[key] = (None, first, chain.height+1)
                return hashes
            start = first if method == 'eth_getFilterLogs' else cursor
            if start > chain.height:
                return []
            logs = self.index.events.get_logs([{**criteria,'fromBlock':hex(start)}],chain.height)
            if method == 'eth_getFilterChanges':
                self.filters[key] = (criteria,first,chain.height+1)
            return logs
        if method == 'sovereign_sendReviewed':
            tx, review = params
            need(type(review) is dict, 'review required')
            return self.send(tx,review)
        if method == 'eth_sendTransaction':
            tx, = params
            return self.send(tx)
        return self.read(method, params, req)


@contextmanager
def open_test(root, library, allowed, *, osaka_source=None, review_only=False):
    plan = {'native_actor_roles':{'alice':OWNER,'bob':SECOND}, 'base':osaka_source or BASE}
    campaign = NativeCampaign(root, plan, digest('developer-disposable-test-v1', allowed), StandardCrypto(memory_library=library))
    campaign.activate(evm.PROFILE, evm.specification())
    campaign.activate(prague.PROFILE, prague.specification())
    if osaka_source:
        from qualification.forks.governed import transition
        from sovereign_compute import forks
        for profile in forks.PROFILES:
            campaign.include(transition(campaign, profile))
    fixture = campaign.fixture
    fixture.seals.extend(seal_reader(root/'seals')(n) for n in range(1, fixture.ledger.height+1))
    opening = state_head(fixture.ledger)
    put(root, 'opening.json', opening)
    history = RetainedHistory(root, campaign.genesis, opening)
    with TemporaryDirectory() as tmp:
        pool = submission.TransactionPool(Path(tmp)/'pool', opening['chain_id'])
        vault = wallet_sdk.Vault(Path(tmp)/'vault')
        password = token_urlsafe(32)
        vault.restore('owner', backup._seal(canonical(wallet.wallet_document(campaign.keys.pop(OWNER))), password), password)
        with serving(submission.AdmissionServer(0, SimpleNamespace(current=history.ledger), pool)) as gateway:
            app = WalletApplication(history, vault, wallet_sdk.Gateway(gateway, allow_loopback=True))
            service = LocalTest(root, fixture, history, app, pool, password, allowed)
            service.review_only = review_only
            route = '/' + token_urlsafe(24)
            class Handler(rpc.Handler):
                def log_message(self, *args):
                    pass

                def do_POST(self):
                    if self.path not in (route,route+'/') or self.headers.get('Origin') is not None:
                        return self.send_error(403)
                    self.path = '/'
                    try:
                        super().do_POST()
                    except (BrokenPipeError, ConnectionResetError):
                        pass
            with rpc.LoopbackRPC(0, service) as server:
                server.RequestHandlerClass = Handler
                with serving(server) as url:
                    yield url.rstrip('/') + route, service
            history.history.close()
