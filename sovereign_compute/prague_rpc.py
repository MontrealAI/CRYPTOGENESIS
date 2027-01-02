"""Read-only Prague JSON-RPC over a separately pinned native checkpoint."""

from argparse import ArgumentParser
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import re
import sys

from cryptogenesis.codec import CodecError, canonical, loads
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet import read_json
from . import evm, prague_client
from .isolated_vm import WorkerUnavailable


MAX_REQUEST = 128 * 1024
MAX_BATCH_REQUESTS = 16
MAX_BATCH_EXECUTIONS = 2
# Token balance reads execute both decimals() and balanceOf().
BATCH_EXECUTION_COST = {"eth_call": 1, "sov_convertTokenUnits": 1, "sov_getTokenBalanceUnits": 2}
MAX_EVENTS_RESPONSE = 512 * 1024
MAX_RESPONSE_LOGS = 512
EVENT_BLOCKS = 32
QUANTITY = re.compile(r"0x(?:0|[1-9a-fA-F][0-9a-fA-F]{0,63})")
WORD = re.compile(r"0x[0-9a-fA-F]{64}")
DISPLAY_DECIMALS = 18
MAX_UINT256 = (1 << 256) - 1
ERC20_DECIMALS = "313ce567"
ERC20_BALANCE_OF = "70a08231"


class RpcError(ValueError):
    def __init__(self, code, message, data=None):
        super().__init__(message)
        self.code, self.data = code, data


def error_response(request_id, error):
    result = {"code": error.code, "message": str(error)}
    if error.data is not None:
        result["data"] = error.data
    return {"jsonrpc": "2.0", "id": request_id, "error": result}


def quantity(value):
    if type(value) is not str or not QUANTITY.fullmatch(value):
        raise RpcError(-32602, "Expected an Ethereum hex quantity")
    return int(value, 16)


def address(value):
    if type(value) is not str or not value.startswith("0x"):
        raise RpcError(-32602, "Expected a 20-byte hex address")
    try:
        return evm.hex_bytes(value[2:].lower(), 20, exact=20, label="address").hex()
    except ValueError:
        raise RpcError(-32602, "Expected a 20-byte hex address") from None


def word(value):
    if type(value) is not str or not WORD.fullmatch(value):
        raise RpcError(-32602, "Expected 32-byte hexadecimal data")
    return value.lower()


def projected_block_hash(native_block_id):
    return "0x" + sha256(b"SOVEREIGN/native-block-rpc/v1\x00" + native_block_id.encode("ascii")).hexdigest()


def alternatives(value, parse):
    if value is None:
        return set()
    if type(value) is not list:
        return {parse(value)}
    if len(value) > 64:
        raise RpcError(-32602, "Filter alternative limit exceeded")
    return {parse(item) for item in value}


class CertifiedEvents:
    """A bounded adapter index built during native certificate verification."""

    def __init__(self):
        self.blocks = {}
        self.hashes = {}
        self.receipts = {}

    def add(self, ledger, transactions, state_root=None, *, timestamp=None):
        block_hash = projected_block_hash(ledger.tip)
        self.hashes[block_hash] = ledger.height
        self.blocks[ledger.height] = None
        if not any(item["body"]["kind"] == "compute" for item in transactions):
            self.blocks[ledger.height] = []
            return
        entries = ledger._state["compute"]["receipts"]
        observations = []
        for index, item in enumerate(transactions):
            body = item["body"]
            if body["kind"] != "compute" or body["payload"]["action"] not in evm.ACTIONS:
                continue
            identifier = transaction_id(item)
            receipt = entries.get(identifier)
            # A full native block may contain more receipts than the current native state retains.
            if receipt is None or receipt["height"] != ledger.height:
                return
            observations.append((index, "0x" + identifier, receipt))
        logs = []
        for index, identifier, receipt in observations:
            self.receipts[identifier] = {"schema": "sovereign.prague-native-receipt.v1", "nativeBlockId": ledger.tip,
                                         "nativeChainId": ledger.chain_id, "nativeStateRoot": state_root,
                                         "projectedBlockHash": block_hash,
                                         "nativeTransactionId": identifier, "nativeTransactionIndex": index,
                                         "receipt": receipt}
            for event in receipt.get("evm", {}).get("logs", []):
                entry = {"address": "0x" + event["address"], "topics": ["0x" + topic for topic in event["topics"]],
                         "data": "0x" + event["data"], "blockNumber": hex(ledger.height), "blockHash": block_hash,
                         "transactionHash": identifier, "transactionIndex": hex(index), "logIndex": hex(len(logs)),
                         "removed": False}
                if timestamp is not None:
                    entry["blockTimestamp"] = hex(timestamp)
                logs.append(entry)
        self.blocks[ledger.height] = logs

    def get_receipt(self, params):
        if len(params) != 1:
            raise RpcError(-32602, "Select one native transaction ID")
        return self.receipts.get(word(params[0]))

    def get_logs(self, params, head):
        if len(params) != 1 or type(params[0]) is not dict:
            raise RpcError(-32602, "Select one event filter")
        filters = params[0]
        if set(filters) - {"fromBlock", "toBlock", "blockHash", "address", "topics"}:
            raise RpcError(-32602, "Unsupported event filter field")
        if "blockHash" in filters:
            if {"fromBlock", "toBlock"} & filters.keys():
                raise RpcError(-32602, "Select a projected block hash or an exact range")
            first = last = self.hashes.get(word(filters["blockHash"]))
        else:
            lower, upper = filters.get("fromBlock", "latest"), filters.get("toBlock", "latest")
            first = head if lower == "latest" else quantity(lower)
            last = head if upper == "latest" else quantity(upper)
            if last > head or first > last:
                raise RpcError(-32602, "Invalid certified event interval")
        if first is None or last - first >= EVENT_BLOCKS or first not in self.blocks:
            raise RpcError(4444, "Complete event history is unavailable for that interval")
        selected = [self.blocks.get(height) for height in range(first, last + 1)]
        if any(block is None for block in selected):
            raise RpcError(4444, "Complete event history is unavailable for that interval")
        contracts = alternatives(filters.get("address"), lambda value: "0x" + address(value))
        topics = filters.get("topics")
        topics = [] if topics is None else topics
        if type(topics) is not list or len(topics) > 4:
            raise RpcError(-32602, "Provide at most four ordered topic filters")
        positions = [alternatives(topic, word) for topic in topics]
        result, size = [], 2
        for block in selected:
            for log in block:
                if (contracts and log["address"] not in contracts) or len(log["topics"]) < len(positions):
                    continue
                if any(options and topic not in options for options, topic in zip(positions, log["topics"])):
                    continue
                size += len(canonical(log)) + 1
                if size > MAX_EVENTS_RESPONSE or len(result) >= MAX_RESPONSE_LOGS:
                    raise RpcError(-32005, "Event response is too large. Select a narrower interval or filter")
                result.append(log)
        return result


def convert_amount(to_display, amount, decimals, unit_label):
    scale = 10 ** (DISPLAY_DECIMALS - decimals)
    if to_display:
        display = amount * scale
        if display > MAX_UINT256:
            raise RpcError(-32602, "Display amount exceeds uint256")
        return amount, display
    atomic, remainder = divmod(amount, scale)
    if remainder:
        raise RpcError(-32602, f"Display amount is not a whole {unit_label}")
    return atomic, amount


class CheckpointView:
    def __init__(self, ledger, events=None, *, expected_head=None):
        from qualification.checkpoint_sync import state_head

        head = state_head(ledger)
        if expected_head is not None and head != expected_head:
            raise ValueError("certified history differs from the retained state root")
        if (ledger.compute_config() or {}).get("evm") not in prague_client.PROFILES:
            raise ValueError("Prague message execution is disabled")
        self.chain = ledger.fork()
        self.native_head = head
        self.projected_hash = projected_block_hash(head["block_id"])
        self.chain_id = int(ledger.chain_id[:16], 16)
        self._native_asset = ledger.genesis.get("native_asset")
        self.accounts = {evm.native_address(row["compute_id"]): name
                         for name, row in self.chain._state["accounts"].items()}
        self.records = self.chain._state["compute"].get("evm", {})
        self.events = events if events is not None else CertifiedEvents()

    def require_block(self, tag):
        if tag == "latest":
            return
        if type(tag) is dict:
            if set(tag) == {"blockNumber"}:
                tag = tag["blockNumber"]
            elif ("blockHash" in tag and not set(tag) - {"blockHash", "requireCanonical"}
                  and type(tag.get("requireCanonical", False)) is bool):
                if word(tag["blockHash"]) != self.projected_hash:
                    raise RpcError(-32001, "The view serves the selected certified block")
                return
            else:
                raise RpcError(-32602, "Supply a block number or a block hash with an optional canonical flag")
        if quantity(tag) != self.chain.height:
            raise RpcError(-32001, "The view serves the selected certified block")

    def inspect(self, method, params):
        required = 3 if method == "eth_getStorageAt" else 2
        if len(params) != required:
            raise RpcError(-32602, "Select an address and certified block")
        self.require_block(params[-1])
        target = address(params[0])
        record = self.records.get(target, {})
        if method == "eth_getCode":
            return "0x" + record.get("code", "")
        if method == "eth_getStorageAt":
            return "0x" + record.get("storage", {}).get(f"{quantity(params[1]):064x}", "0" * 64)
        name = self.accounts.get(target)
        account = self.chain._state["accounts"][name] if name else record
        field = "nonce" if method == "eth_getTransactionCount" else "balance"
        return hex(account.get(field, 0))

    def call(self, params):
        if len(params) != 2 or type(params[0]) is not dict:
            raise RpcError(-32602, "Select a call message and certified block")
        self.require_block(params[1])
        message = params[0]
        if (set(message) - {"from", "to", "gas", "input", "data", "value", "chainId", "gasPrice"}
                or not {"from", "to"} <= set(message)):
            raise RpcError(-32602, "Supply native from, contract to and supported call fields")
        if "chainId" in message and quantity(message["chainId"]) != self.chain_id:
            raise RpcError(-32602, "Call chain ID differs from the certified view")
        if quantity(message.get("gasPrice", "0x0")) != 0:
            raise RpcError(-32602, "Static queries require zero gas price")
        name = self.accounts.get(address(message["from"]))
        target = address(message["to"])
        if name is None or target not in self.records or not self.records[target]["code"]:
            raise RpcError(-32602, "Select an enrolled native actor and a certified contract")
        if quantity(message.get("value", "0x0")) != 0:
            raise RpcError(-32602, "Static queries require zero value")
        limit = quantity(message.get("gas", "0x186a0"))
        data = message.get("input", message.get("data", "0x"))
        config = self.chain.compute_config() or {}
        from . import capacity_v6_intent
        if config.get("evm") == capacity_v6_intent.PROFILE:
            reservation = config["capacity_v6"]
            capacity_v6_intent.verify_reservation(reservation)
            policy = reservation["policy"]["tx"]
            gas_bound, data_bound = policy["gas"], min(evm.MAX_INPUT, policy["calldata_bytes"])
        else:
            gas_bound, data_bound = evm.MAX_GAS, evm.MAX_INPUT
        if type(data) is not str or not data.startswith("0x") or not 1 <= limit <= gas_bound:
            raise RpcError(-32602, "Invalid call data or authenticated gas")
        if {"input", "data"} <= set(message) and message["data"] != data:
            raise RpcError(-32602, "Call data aliases disagree")
        try:
            evm.hex_bytes(data[2:].lower(), data_bound, label="input")
        except ValueError:
            raise RpcError(-32602, "Invalid call data or gas") from None
        return "0x" + self.static_query(name, target, data[2:].lower(), limit)

    def static_query(self, name, target, data, limit=100_000):
        code = evm.code_commitment(self.records[target]["code"])
        result = prague_client.query(self.chain, name, target, code, data, gas=limit)
        if result["outcome"] != "success":
            raise RpcError(3, "Execution reverted", "0x" + result["output"])
        return result["output"]

    def head(self, method, params):
        if params:
            raise RpcError(-32602, "This method takes no parameters")
        if method == "sovereign_getCheckpoint":
            return {"schema": "sovereign.prague-checkpoint.v1", "native": dict(self.native_head),
                    "projectedBlockHash": self.projected_hash}
        return {"eth_chainId": hex(self.chain_id), "net_version": str(self.chain_id),
                "eth_blockNumber": hex(self.chain.height), "web3_clientVersion": "SOVEREIGN-Prague-Read/2"}[method]

    def convert_units(self, params):
        if len(params) != 2 or params[0] not in ("native_to_display", "display_to_native"):
            raise RpcError(-32602, "Select native_to_display or display_to_native and a hex quantity")
        if self._native_asset is None:
            raise RpcError(-32000, "Native asset metadata is absent from the certified genesis")
        direction, encoded = params
        amount = quantity(encoded)
        symbol = self._native_asset["symbol"]
        decimals = self._native_asset["decimals"]
        native, display = convert_amount(direction == "native_to_display", amount, decimals, "native atomic unit")
        return {"asset_symbol": symbol, "native_decimals": decimals, "display_decimals": DISPLAY_DECIMALS,
                "display_unit": f"{symbol} ({DISPLAY_DECIMALS} decimal places)",
                "native_atomic_amount": hex(native), "display_amount": hex(display)}

    def unit_checkpoint(self):
        return {"chain_id": self.chain.chain_id, "height": hex(self.chain.height), "block_id": self.chain.tip}

    def balance_units(self, params):
        balance = self.inspect("eth_getBalance", params)
        return {**self.convert_units(["native_to_display", balance]), "asset_type": "native",
                "holder": "0x" + address(params[0]), "checkpoint": self.unit_checkpoint()}

    def token_word(self, name, target, data):
        raw = self.static_query(name, target, data)
        if len(raw) != 64:
            raise RpcError(-32000, "Expected one 32-byte ERC-20 return word")
        return int(raw, 16)

    def token_units(self, params, read_balance):
        if len(params) != (4 if read_balance else 5):
            raise RpcError(-32602, "Supply caller, token, holder or conversion, and certified block")
        self.require_block(params[-1])
        name = self.accounts.get(address(params[0]))
        target = address(params[1])
        if name is None or not self.records.get(target, {}).get("code"):
            raise RpcError(-32602, "Select an enrolled native caller and a certified token contract")
        if read_balance:
            holder = "0x" + address(params[2])
            direction, amount = "atomic_to_display", None
        else:
            holder = None
            direction, amount = params[2], quantity(params[3])
            if direction not in ("atomic_to_display", "display_to_atomic"):
                raise RpcError(-32602, "Select atomic_to_display or display_to_atomic")
        decimals = self.token_word(name, target, ERC20_DECIMALS)
        if decimals > DISPLAY_DECIMALS:
            raise RpcError(-32000, "Token precision is outside the supported 0–18 display profile")
        if read_balance:
            amount = self.token_word(name, target, ERC20_BALANCE_OF + holder[2:].rjust(64, "0"))
        atomic, display = convert_amount(direction == "atomic_to_display", amount, decimals, "token atomic unit")
        result = {"asset_type": "erc20", "asset_contract": "0x" + target, "asset_decimals": decimals,
                  "display_decimals": DISPLAY_DECIMALS, "atomic_amount": hex(atomic),
                  "display_amount": hex(display), "checkpoint": self.unit_checkpoint()}
        if holder is not None:
            result["holder"] = holder
        return result

    def dispatch(self, raw):
        try:
            data = loads(raw) if len(raw) <= MAX_REQUEST else None
        except ValueError:
            return error_response(None, RpcError(-32700, "Parse error"))
        if type(data) is not list:
            return self._dispatch_request(data)
        if not data:
            return error_response(None, RpcError(-32600, "Provide at least one request in a batch"))
        if len(data) > MAX_BATCH_REQUESTS:
            return error_response(None, RpcError(-32005, "Read batch request limit exceeded"))
        executions = sum(BATCH_EXECUTION_COST.get(item["method"], 0) for item in data
                         if type(item) is dict and type(item.get("method")) is str)
        if executions > MAX_BATCH_EXECUTIONS:
            return error_response(None, RpcError(-32005, "Read batch execution budget exceeded"))
        responses = [self._dispatch_request(item) for item in data]
        try:
            # Several individually bounded responses can exceed the wire limits together.
            canonical(responses)
        except CodecError:
            return error_response(None, RpcError(-32005, "Read batch response is too large"))
        return responses

    def _dispatch_request(self, data):
        request_id = None
        try:
            if (type(data) is not dict or set(data) - {"id", "jsonrpc", "method", "params"}
                    or data.get("jsonrpc") != "2.0" or type(data.get("method")) is not str
                    or type(data.get("id")) not in (str, int)):
                raise RpcError(-32600, "Provide a JSON-RPC 2.0 request with an id")
            request_id = data["id"]
            method, params = data["method"], data.get("params", [])
            if type(params) is not list:
                raise RpcError(-32602, "Provide positional parameters")
            if method in {"eth_chainId", "net_version", "eth_blockNumber", "web3_clientVersion", "sovereign_getCheckpoint"}:
                value = self.head(method, params)
            elif method in {"eth_getCode", "eth_getBalance", "eth_getStorageAt", "eth_getTransactionCount"}:
                value = self.inspect(method, params)
            elif method == "eth_call":
                value = self.call(params)
            elif method == "eth_getLogs":
                value = self.events.get_logs(params, self.chain.height)
            elif method == "sovereign_getNativeReceipt":
                value = self.events.get_receipt(params)
            elif method == "sov_convertUnits":
                value = self.convert_units(params)
            elif method == "sov_getBalanceUnits":
                value = self.balance_units(params)
            elif method in {"sov_getTokenBalanceUnits", "sov_convertTokenUnits"}:
                value = self.token_units(params, read_balance=method == "sov_getTokenBalanceUnits")
            else:
                raise RpcError(-32601, "Method not found")
            return {"jsonrpc": "2.0", "id": request_id, "result": value}
        except RpcError as error:
            return error_response(request_id, error)
        except (ValueError, WorkerUnavailable):
            return error_response(request_id, RpcError(-32000, "The certified execution view is unavailable"))


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        self.close_connection = True
        lengths = self.headers.get_all("Content-Length") or []
        if self.path != "/":
            self.send_error(404)
            return
        if ("Transfer-Encoding" in self.headers or self.headers.get_content_type() != "application/json"
                or len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,6}", lengths[0])
                or not 1 <= int(lengths[0]) <= MAX_REQUEST):
            self.send_error(400, "Provide one bounded application/json body")
            return
        size = int(lengths[0])
        body = self.rfile.read(size)
        if len(body) != size:
            return
        response = canonical(self.server.view.dispatch(body))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(response)


class LoopbackRPC(HTTPServer):
    def __init__(self, port, view):
        self.view = view
        super().__init__(("127.0.0.1", port), Handler)

    def get_request(self):
        client, remote = super().get_request()
        client.settimeout(8)
        return client, remote


def load_view(genesis, seals, pin, *, event_blocks=EVENT_BLOCKS):
    from qualification.native_history import NativeHistory, seal_reader
    from qualification.unified_network import verify_certified

    height = pin["height"]
    if type(height) is not int or height < 0 or type(event_blocks) is not int or not 1 <= event_blocks <= EVENT_BLOCKS:
        raise ValueError("invalid retained height or event range")
    read = seal_reader(seals)
    history = NativeHistory(genesis, pin["chain_id"], read, retain_blocks=False)
    events = CertifiedEvents()
    try:
        first = max(0, height - event_blocks + 1)
        chain = history.ledger
        initial = None
        if first:
            initial = read(first)
            parent = initial["native_block"]["body"]["parent_hash"]
            chain, _ = history.advance(first - 1, parent)
        else:
            events.add(chain, [])
        for number in range(max(1, first), height + 1):
            seal = initial if number == first else read(number)
            chain = verify_certified(chain, seal)
            body = seal["native_block"]["body"]
            events.add(chain, body["transactions"], body["state_root"], timestamp=body.get("timestamp"))
        return CheckpointView(chain, events, expected_head=pin)
    finally:
        history.close()


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("request", "serve"))
    for name in ("genesis", "seals", "head"):
        cli.add_argument("--" + name, required=True, type=Path)
    cli.add_argument("--port", type=int, default=8769)
    cli.add_argument("--event-blocks", type=int, choices=range(1, EVENT_BLOCKS + 1), default=EVENT_BLOCKS)
    args = cli.parse_args()
    view = load_view(read_json(args.genesis), args.seals, read_json(args.head), event_blocks=args.event_blocks)
    if args.action == "request":
        print(canonical(view.dispatch(sys.stdin.buffer.read(MAX_REQUEST + 1))).decode())
    else:
        with LoopbackRPC(args.port, view) as server:
            server.serve_forever()


if __name__ == "__main__":
    main()
