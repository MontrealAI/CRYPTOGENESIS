"""Read-only Prague JSON-RPC over a separately pinned native checkpoint."""

from argparse import ArgumentParser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import re
import sys

from cryptogenesis.codec import canonical, loads
from cryptogenesis.wallet import read_json
from . import evm, prague
from .isolated_vm import WorkerUnavailable


MAX_REQUEST = 128 * 1024
QUANTITY = re.compile(r"0x(?:0|[1-9a-fA-F][0-9a-fA-F]{0,63})")
DISPLAY_DECIMALS = 18
MAX_UINT256 = (1 << 256) - 1


class RpcError(ValueError):
    def __init__(self, code, message, data=None):
        super().__init__(message)
        self.code, self.data = code, data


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


class CheckpointView:
    def __init__(self, ledger):
        if (ledger.compute_config() or {}).get("evm") not in (evm.PROFILE, prague.PROFILE):
            raise ValueError("Prague message execution is disabled")
        self.chain = ledger.fork()
        self.chain_id = int(ledger.chain_id[:16], 16)
        self._native_asset = ledger.genesis.get("native_asset")
        self.accounts = {evm.native_address(row["compute_id"]): name
                         for name, row in self.chain._state["accounts"].items()}
        self.records = self.chain._state["compute"].get("evm", {})

    def require_block(self, tag):
        if tag != "latest" and quantity(tag) != self.chain.height:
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
        if type(data) is not str or not data.startswith("0x") or not 1 <= limit <= evm.MAX_GAS:
            raise RpcError(-32602, "Invalid call data or gas")
        if {"input", "data"} <= set(message) and message["data"] != data:
            raise RpcError(-32602, "Call data aliases disagree")
        try:
            evm.hex_bytes(data[2:].lower(), evm.MAX_INPUT, label="input")
        except ValueError:
            raise RpcError(-32602, "Invalid call data or gas") from None
        code = evm.code_commitment(self.records[target]["code"])
        result = prague.query(self.chain, name, target, code, data[2:].lower(), gas=limit)
        if result["outcome"] != "success":
            raise RpcError(3, "Execution reverted", "0x" + result["output"])
        return "0x" + result["output"]

    def head(self, method, params):
        if params:
            raise RpcError(-32602, "This method takes no parameters")
        return {"eth_chainId": hex(self.chain_id), "net_version": str(self.chain_id),
                "eth_blockNumber": hex(self.chain.height), "web3_clientVersion": "SOVEREIGN-Prague-Read/1"}[method]

    def convert_units(self, params):
        if len(params) != 2 or params[0] not in ("native_to_display", "display_to_native"):
            raise RpcError(-32602, "Select native_to_display or display_to_native and a hex quantity")
        if self._native_asset is None:
            raise RpcError(-32000, "Native asset metadata is absent from the certified genesis")
        direction, encoded = params
        amount = quantity(encoded)
        symbol = self._native_asset["symbol"]
        decimals = self._native_asset["decimals"]
        scale = 10 ** (DISPLAY_DECIMALS - decimals)
        if direction == "native_to_display":
            native, display = amount, amount * scale
            if display > MAX_UINT256:
                raise RpcError(-32602, "Display amount exceeds uint256")
        else:
            display = amount
            native, remainder = divmod(display, scale)
            if remainder:
                raise RpcError(-32602, "Display amount is not a whole native atomic unit")
        return {"asset_symbol": symbol, "native_decimals": decimals, "display_decimals": DISPLAY_DECIMALS,
                "display_unit": f"{symbol} ({DISPLAY_DECIMALS} decimal places)",
                "native_atomic_amount": hex(native), "display_amount": hex(display)}

    def dispatch(self, raw):
        request_id = None
        try:
            try:
                data = loads(raw) if len(raw) <= MAX_REQUEST else None
            except ValueError:
                raise RpcError(-32700, "Parse error") from None
            if (type(data) is not dict or set(data) - {"id", "jsonrpc", "method", "params"}
                    or data.get("jsonrpc") != "2.0" or type(data.get("method")) is not str
                    or type(data.get("id")) not in (str, int)):
                raise RpcError(-32600, "Provide a JSON-RPC 2.0 request with an id")
            request_id = data["id"]
            method, params = data["method"], data.get("params", [])
            if type(params) is not list:
                raise RpcError(-32602, "Provide positional parameters")
            if method in {"eth_chainId", "net_version", "eth_blockNumber", "web3_clientVersion"}:
                value = self.head(method, params)
            elif method in {"eth_getCode", "eth_getBalance", "eth_getStorageAt", "eth_getTransactionCount"}:
                value = self.inspect(method, params)
            elif method == "eth_call":
                value = self.call(params)
            elif method == "sov_convertUnits":
                value = self.convert_units(params)
            else:
                raise RpcError(-32601, "Method not found")
            return {"jsonrpc": "2.0", "id": request_id, "result": value}
        except RpcError as error:
            result = {"code": error.code, "message": str(error)}
            if error.data is not None:
                result["data"] = error.data
        except (ValueError, WorkerUnavailable):
            result = {"code": -32000, "message": "The certified execution view is unavailable"}
        return {"jsonrpc": "2.0", "id": request_id, "error": result}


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


def load_view(genesis, seals, pin):
    from qualification.checkpoint_sync import state_head
    from qualification.native_history import NativeHistory, seal_reader

    history = NativeHistory(genesis, pin["chain_id"], seal_reader(seals), retain_blocks=False)
    chain, _ = history.advance(pin["height"], pin["block_id"])
    if state_head(chain) != pin:
        raise ValueError("certified history differs from the retained state root")
    return CheckpointView(chain)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("request", "serve"))
    for name in ("genesis", "seals", "head"):
        cli.add_argument("--" + name, required=True, type=Path)
    cli.add_argument("--port", type=int, default=8769)
    args = cli.parse_args()
    view = load_view(read_json(args.genesis), args.seals, read_json(args.head))
    if args.action == "request":
        print(canonical(view.dispatch(sys.stdin.buffer.read(MAX_REQUEST + 1))).decode())
    else:
        with LoopbackRPC(args.port, view) as server:
            server.serve_forever()


if __name__ == "__main__":
    main()
