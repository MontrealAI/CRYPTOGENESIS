"""Replay exact signed app intents in a bounded Wasm engine."""

from base64 import b64encode
from copy import deepcopy
from functools import lru_cache
from importlib.metadata import version
from threading import RLock

import wasmtime
from wasmtime import _ffi

from cryptogenesis.codec import MAX_INT, canonical, digest
from cryptogenesis.crypto import _decode_base64
from cryptogenesis.ledger import _identifier, _integer, _object

from .native import MAX_CODE


PROFILE = 'sovereign.compute.wasm.v1'
ENGINE_VERSION = '51.0.0'
AUTH_DOMAIN = b'SOVEREIGN/compute/v1\x00'
MAX_FUEL = 250_000
MAX_CONTRACTS = 48
MAX_WORDS = 2048
MAX_EVENTS = 48
MAX_DEPTH = 8
HOST_FUEL = 16
CONTRACT_ROLE = 1 << 62
_ENGINE_LOCK = RLock()


def _number(value):
    if type(value) is not int or not -MAX_INT <= value <= MAX_INT:
        raise ValueError('application numbers must be signed 63-bit magnitude integers')
    return value


@lru_cache(maxsize=4)
def _engine(native=False, isolated=False, fixed_memory=False):
    if version('wasmtime') != ENGINE_VERSION:
        raise ValueError('the execution profile requires its pinned Wasmtime version')
    config = wasmtime.Config()
    config.consume_fuel = True
    config.wasm_threads = False
    config.wasm_relaxed_simd = False
    config.wasm_simd = False
    config.wasm_memory64 = False
    config.wasm_multi_memory = False
    _ffi.wasmtime_config_cranelift_nan_canonicalization_set(config.ptr(), True)
    if native:
        config.wasm_gc = False
        config.wasm_tail_call = False
        config.wasm_exceptions = False
        config.wasm_extended_const = False
    if fixed_memory:
        # Fuel meters instructions. Exclude variable-length memory/table bulk work.
        config.wasm_function_references = False
        config.wasm_bulk_memory = False
        config.wasm_custom_page_sizes = False
    if isolated:
        config.parallel_compilation = False
        config.memory_reservation = 4 * 65536
        config.memory_reservation_for_growth = 0
        config.memory_guard_size = 65536
    return wasmtime.Engine(config)


class ExecutionFailure(Exception):
    pass


class Executor:
    def __init__(self, *, native=False, isolated=False, fixed_memory=False):
        self.native = native
        self.isolated = isolated
        self.fixed_memory = fixed_memory
        self.engine = _engine(native, isolated, fixed_memory)
        self._lock = _ENGINE_LOCK

    @lru_cache(maxsize=12)
    def _module(self, code):
        return wasmtime.Module(self.engine, code)

    def _code(self, raw):
        code = _decode_base64(raw, MAX_CODE)
        if not code.startswith(b'\x00asm\x01\x00\x00\x00'):
            raise ValueError('provide WebAssembly core binary version one')
        module = self._module(code)
        interfaces = {'read': (1, 1), 'write': (2, 0), 'emit': (3, 0),
                      'call': (5, 1), 'owner': (0, 1), 'account': (1, 1)}
        if self.native:
            interfaces['pay'] = (2, 0)
        for item in module.imports:
            if item.module != 'sovereign' or item.name not in interfaces:
                raise ValueError('unsupported application host import')
            self._signature(item.type, *interfaces[item.name])
        entries = {entry.name: entry.type for entry in module.exports}
        for name in ('execute', 'query'):
            if name not in entries:
                raise ValueError('contract needs execute and query exports')
            self._signature(entries[name], 5, 1)
        return module

    @staticmethod
    def _signature(kind, parameters, results):
        if (not isinstance(kind, wasmtime.FuncType) or [str(v) for v in kind.params] != ['i64'] * parameters
                or [str(v) for v in kind.results] != ['i64'] * results):
            raise ValueError('contract interface must use the exact i64 signature')

    def _install(self, state, caller, identity, operation, payload, *, validate=None):
        _object(payload, {'module', 'previous_code'}, 'contract deployment')
        key = str(identity)
        old = state['contracts'].get(key)
        if operation == 'deploy':
            if old is not None or payload['previous_code'] is not None:
                raise ValueError('contract ID already exists or deployment has a predecessor')
        elif old is None or old['owner'] != caller or old['code'] != payload['previous_code']:
            raise ValueError('contract upgrade requires the owner and exact predecessor')
        try:
            (validate or self._code)(payload['module'])
        except wasmtime.WasmtimeError as error:
            raise ValueError('module rejected by the pinned execution profile') from error
        state['contracts'][key] = {'owner': caller, 'code': digest('sovereign-compute-module-v1', payload['module']),
            'module': payload['module'], 'epoch': (old['epoch'] + 1) if old else 1, 'words': old['words'] if old else {}}

    @staticmethod
    def _invocation(payload):
        _object(payload, {'operation', 'args', 'fuel'}, 'application invocation')
        args = payload['args']
        if type(args) is not list or len(args) != 3:
            raise ValueError('invocation requires three word arguments')
        return (_integer(payload['operation'], 0, MAX_INT, 'application operation'), tuple(map(_number, args)),
                _integer(payload['fuel'], 1, MAX_FUEL, 'application fuel'))

    def _execute(self, state, identity, caller, operation, args, budget, events, *, depth=1,
                 readonly=False, pay=None, call_allowed=None, engine_for=None):
        if depth > MAX_DEPTH or str(identity) not in state['contracts']:
            raise ExecutionFailure('contract is unavailable or call depth is exhausted')
        target = state['contracts'][str(identity)]
        words = target['words']
        store = wasmtime.Store(self.engine)
        store.set_limits(memory_size=4 * 65536, table_elements=256, instances=1, tables=1, memories=1)
        store.set_fuel(budget)
        linker = wasmtime.Linker(self.engine)

        def charge():
            left = store.get_fuel()
            if left < HOST_FUEL:
                raise wasmtime.Trap('host fuel exhausted')
            store.set_fuel(left - HOST_FUEL)

        def read(key):
            charge()
            return words.get(str(_integer(key, 0, MAX_INT, 'storage word')), 0)

        def write(key, value):
            charge()
            if readonly:
                raise wasmtime.Trap('query cannot write state')
            index = str(_integer(key, 0, MAX_INT, 'storage word'))
            value = _number(value)
            if value and index not in words and len(words) >= MAX_WORDS:
                raise wasmtime.Trap('contract storage exhausted')
            if value:
                words[index] = value
            else:
                words.pop(index, None)

        def emit(kind, first, second):
            charge()
            if readonly or len(events) == MAX_EVENTS:
                raise wasmtime.Trap('event is unavailable or event limit reached')
            events.append({'contract': identity, 'kind': _number(kind), 'values': [_number(first), _number(second)]})

        def call(other, op, a, b, c):
            charge()
            if call_allowed is not None:
                call_allowed(other)
            left = store.get_fuel()
            target_engine = engine_for(other) if engine_for is not None else self
            value, used = target_engine._execute(
                state, other, CONTRACT_ROLE + identity, op, tuple(map(_number, (a, b, c))), left, events,
                depth=depth + 1, readonly=readonly, pay=pay, call_allowed=call_allowed, engine_for=engine_for)
            store.set_fuel(left - used)
            if value < 0:
                raise wasmtime.Trap('nested contract reverted')
            return value

        def owner():
            charge()
            return target['owner']

        def account(identity):
            charge()
            count = state['account_count'] if 'account_count' in state else len(state['account_ids'])
            return int(1 <= identity <= count)

        def transfer(recipient, amount):
            charge()
            if readonly or pay is None:
                raise wasmtime.Trap('native transfer is unavailable')
            pay(identity, recipient, amount)

        interfaces = (('read', read, 1, 1), ('write', write, 2, 0),
                ('emit', emit, 3, 0), ('call', call, 5, 1), ('owner', owner, 0, 1), ('account', account, 1, 1))
        if self.native:
            interfaces += (('pay', transfer, 2, 0),)
        for name, function, count, results in interfaces:
            linker.define_func('sovereign', name, wasmtime.FuncType([wasmtime.ValType.i64()] * count,
                               [wasmtime.ValType.i64()] * results), function)
        try:
            instance = linker.instantiate(store, self._code(target['module']))
            entry = instance.exports(store)['query' if readonly else 'execute']
            result = _number(entry(store, caller, operation, *args))
            return result, budget - store.get_fuel()
        except (wasmtime.Trap, ValueError) as error:
            raise ExecutionFailure('bounded application execution reverted') from error
        except wasmtime.WasmtimeError as error:
            if self.isolated:
                raise RuntimeError("worker engine could not complete execution") from error
            raise ExecutionFailure('bounded application execution reverted') from error


class Runtime(Executor):
    def __init__(self, ledger):
        if 'financial_authority' in ledger.genesis:
            raise ValueError('this execution profile is reserved for valueless qualification')
        self.ledger = ledger
        self.state = {'profile': PROFILE, 'chain': ledger.chain_id, 'native_tip': ledger.tip,
                      'account_ids': {name: number for number, name in enumerate(sorted(ledger.state['accounts']), 1)},
                      'nonces': {}, 'contracts': {}}
        super().__init__()

    @property
    def root(self):
        return digest('sovereign-compute-state-v1', self.state)

    def request(self, actor, operation, contract, payload):
        return {'profile': PROFILE, 'chain': self.state['chain'], 'native_tip': self.state['native_tip'],
                'actor': _identifier(actor, 'application actor'), 'parent': self.root,
                'nonce': self.state['nonces'].get(actor, 0) + 1, 'operation': operation,
                'contract': _integer(contract, 1, MAX_CONTRACTS, 'contract id'), 'payload': deepcopy(payload)}

    @staticmethod
    def message(request):
        return AUTH_DOMAIN + canonical(request)

    def apply(self, packet):
        with self._lock:
            return self._apply(packet)

    def _apply(self, packet):
        _object(packet, {'request', 'signatures'}, 'application envelope')
        request = _object(packet['request'], {'profile', 'chain', 'native_tip', 'actor', 'parent', 'nonce',
                                             'operation', 'contract', 'payload'}, 'application intent')
        actor, intent, contract = request['actor'], request['operation'], request['contract']
        if request != self.request(actor, intent, contract, request['payload']) or type(request['nonce']) is not int:
            raise ValueError('intent is stale or differs from the pinned chain and state')
        authority = self.ledger.state
        if actor not in self.state['account_ids'] or self.ledger.tip != self.state['native_tip']:
            raise ValueError('actor is absent from the pinned native state')
        self.ledger._authorize(authority['accounts'][actor]['policy'], packet['signatures'], self.message(request),
                               authority['retired_families'], exclude_retired=True)
        caller = self.state['account_ids'][actor]
        staged = deepcopy(self.state)
        events = []
        status, result, fuel = 'committed', 0, 0
        if intent in ('deploy', 'upgrade'):
            self._install(staged, caller, contract, intent, request['payload'])
        elif intent == 'invoke':
            op, args, limit = self._invocation(request['payload'])
            try:
                result, fuel = self._execute(staged, contract, caller, op, args, limit, events)
                if result < 0:
                    raise ExecutionFailure('contract declined the invocation')
            except ExecutionFailure:
                staged, events, status, result, fuel = deepcopy(self.state), [], 'reverted', -1, limit
        else:
            raise ValueError('unknown application intent')
        staged['nonces'][actor] = request['nonce']
        canonical(staged)
        self.state = staged
        return {'request': digest('sovereign-compute-request-v1', request), 'parent': request['parent'],
                'state_root': self.root, 'contract': contract, 'status': status, 'result': result,
                'fuel_charged': fuel, 'events': events}

    def query(self, contract, operation, args, *, fuel=MAX_FUEL):
        _integer(contract, 1, MAX_CONTRACTS, 'contract id')
        op, args, limit = self._invocation({'operation': operation, 'args': args, 'fuel': fuel})
        with self._lock:
            value, consumed = self._execute(deepcopy(self.state), contract, 0, op, args, limit, [], readonly=True)
            return {'state_root': self.root, 'value': value, 'fuel': consumed}


def compile_contract(wat):
    return b64encode(bytes(wasmtime.wat2wasm(wat))).decode('ascii')
