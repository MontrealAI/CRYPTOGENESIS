"""Exercise explicit Compute fee sponsorship on four local mTLS validators."""

from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis import archive, custody, ledger, submission, wallet, wallet_sdk
from cryptogenesis.codec import canonical, loads
from cryptogenesis.wallet_app import WalletApplication
from qualification.live_admission import submit
from qualification.live_admission_campaign import LiveNetwork
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import batch_campaign, native, native_sdk, omega_campaign, runtime


def campaign(output):
    output.mkdir(parents=True, exist_ok=False)
    backend, seats, keys, genesis = batch_campaign.material()
    omega_campaign.policies(genesis)
    genesis["native_compute"]["fee_sponsorship"] = native.FEE_SPONSORSHIP
    actor, sponsor = "worker-0", "sponsor-0"
    genesis["accounts"][actor]["balance"] = 0
    initial = StandardNativeLedger(genesis, backend)
    wallet.write_json(output / "genesis.json", genesis)
    fees, transactions = [], []
    with TemporaryDirectory() as directory:
        with LiveNetwork(Path(directory) / "nodes", initial, {name: keys[name] for name in seats}, tls=True) as net:
            net.start(seats)
            pool = submission.TransactionPool(Path(directory) / "public", initial.chain_id)

            def execute(action, data, status):
                chain = net.ledger
                handoff = native_sdk.proposal(chain, actor, action, data, fee_sponsor=sponsor)
                if status == "committed":
                    reviewed = WalletApplication._review_compute(chain, actor, handoff)
                    assert reviewed["review"]["fee_sponsor"] == sponsor
                    request = loads(reviewed["request"])
                else:
                    # The wallet declines a simulation that reverts. Exercise the consensus rule directly.
                    request = custody.prepare_request(chain, "compute", actor, handoff["payload"], valid_for=1)
                    assert native_sdk.simulate(chain, request["transaction"])["execution"]["status"] == "reverted"
                approval = custody.inspect_request(chain, request)["request_id"]
                fragments = [wallet_sdk._fragment(chain, request, approval, key, purpose)
                             for name, purpose in ((actor, "authorize"), (sponsor, "sponsor"))
                             for key in keys[name].values()]
                item = custody.combine_fragments(chain, request, approval, fragments)
                fee = request["transaction"]["payload"]["fee"]
                queued = pool.submit(item, chain)
                assert queued == pool.submit(item, chain)
                assert submit(net.root / seats[0], item, standard=True)["accepted"]
                seal = net.collect(chain.height + 1, seats)
                height = net.ledger.height
                wallet.write_json(output / "seals" / f"{height:08d}.json", seal)
                blocks = [s["native_block"] for s in net.seals]
                assert pool._plans(net.ledger, blocks, reserve=False, count=1) == []
                assert pool.submit(item, net.ledger)["state"] == "certified"
                receipt = net.ledger.state["compute"]["receipts"][queued["id"]]
                assert (receipt["status"], receipt["fee_sponsor"], receipt["fee"]) == (status, sponsor, fee)
                assert net.ledger.state["accounts"][actor]["balance"] == 0
                assert net.ledger.state["accounts"][sponsor]["balance"] == chain.state["accounts"][sponsor]["balance"] - fee
                fees.append(fee)
                transactions.append({"height": height, "transaction": queued["id"], "status": status, "fee": str(fee)})
                return net.ledger

            # Negative result deliberately declines invocation, including any staged contract effect.
            code = runtime.compile_contract('(module '
                '(func (export "query") (param i64 i64 i64 i64 i64) (result i64) i64.const 0) '
                '(func (export "execute") (param i64 i64 i64 i64 i64) (result i64) i64.const -1))')
            chain = execute("deploy", {"contract": 1, "module": code}, "committed")
            contract = chain.state["compute"]["contracts"]["1"]
            base = {"contract": 1, "code": contract["code"], "epoch": contract["epoch"], "dependencies": {},
                    "call": {"operation": 1, "args": [0, 0, 0], "fuel": 1000}}
            chain = execute("invoke", {**base, "value": 0}, "reverted")
            assert chain.state["compute"]["contracts"]["1"] == contract
            assert chain.state["accounts"][sponsor]["nonce"] == chain.state["accounts"][actor]["nonce"] == 2
            assert chain.state["accounts"]["collector"]["balance"] == sum(fees)
            bad = native_sdk.proposal(chain, actor, "invoke", {**base, "value": 1}, fee_sponsor=sponsor)
            try:
                custody.prepare_request(chain, "compute", actor, bad["payload"])
            except ValueError as error:
                assert "insufficient native balance for contract deposit" in str(error)
            else:
                raise AssertionError("fee sponsorship unexpectedly authorized contract principal")
            wallet.write_json(output / "checkpoint.json", {"chain_id": chain.chain_id, "height": chain.height, "tip": chain.tip})
            archive.write_archive(output / "ledger.jsonl", genesis, [s["native_block"] for s in net.seals])
    replay = NativeHistory(genesis, initial.chain_id, seal_reader(output / "seals"))
    replay.advance(chain.height, chain.tip)
    assert replay.ledger.state == chain.state
    native.validate_snapshot(chain, chain.state, chain.height)
    result = {"scope": "Four local valueless mTLS validators under one administration", "genesis": initial.chain_id,
              "tip": chain.tip, "sponsor": sponsor, "zero_balance_actor": actor, "transactions": transactions,
              "total_fee_base_units": str(sum(fees)), "sponsor_paid_principal": False, "detached_replay": True}
    wallet.write_json(output / "report.json", result)
    return result


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    print(canonical(campaign(parser.parse_args().output)).decode())
