"""Public sparse Prague client routing and work performed by the reservation check."""

from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis import state_pages
from sovereign_compute import omega_evm, prague


class PublicSparseClientTests(TestCase):
    def test_command_and_qualified_escrow_read_the_admitted_profile(self):
        from sovereign_compute import native_cli

        code, _ = omega_evm._escrow()
        address = "21" * 20
        view = {"outcome": "success", "output": f"{7:064x}"}
        chain = SimpleNamespace(chain_id="chain", tip="tip", height=3, _state={},
                                compute_config=lambda: {"evm": prague.PROFILE},
                                state_commitment=lambda: "root")
        asset = {"id": 1, "commitment": "description", "owner_id": 2,
                 "qualification": "exact-settled-job", "principal": {"id": 1}}
        with patch.object(prague, "_execute", return_value=view) as execute:
            args = ["compute", "query-evm", "genesis", "seals", "--chain", "chain", "--tip", "tip",
                    "--height", "3", "--actor", "alice", "--address", address, "--code", code,
                    "--data", "", "--output", "result"]
            with (patch("sys.argv", args), patch("cryptogenesis.wallet.read_json"),
                  patch.object(native_cli, "seal_reader"), patch.object(native_cli, "NativeHistory") as history,
                  patch.object(native_cli, "write_json") as output):
                history.return_value.advance.return_value = (chain, None)
                native_cli.main()
                self.assertEqual(output.call_args.args[1]["result"], view)
            with (patch.object(omega_evm.omega_assets, "inspect", return_value=asset),
                  patch.object(omega_evm.native_sdk, "record_proof"),
                  patch.object(omega_evm.native_sdk, "verify_record_proof", return_value={"code": "00", "balance": 7}),
                  patch.object(omega_evm.evm, "code_commitment", return_value=code)):
                position = omega_evm.position(chain, "alice", 1, {}, address)
                self.assertEqual(position["deposited_native"], "7")
        self.assertEqual(execute.call_count, 2)
        for call in execute.call_args_list:
            self.assertIs(call.args[0], chain)
            self.assertEqual(call.args[2], "alice")
            self.assertEqual(call.args[3]["to"], address)
            self.assertEqual(call.kwargs, {"static": True})

    def test_reservation_reads_only_cardinalities_and_matches_authenticated_layout(self):
        class SizedSection:
            def __init__(self, size):
                self.size = size

            def __len__(self):
                return self.size

        storage = {"pages": 4, "reserved_bytes": 4 * state_pages.EVM_RECORD_RESERVE}
        for count in (0, 1, 4, 5):
            rows = {f"{n:040x}": {"nonce": 1, "balance": 0, "code": "00", "storage": {}}
                    for n in range(count)}
            compute = {"contracts": {}, "jobs": {}, "grants": {}, "receipts": {}, "evm": rows}
            sized = {name: SizedSection(len(section)) for name, section in compute.items()}
            with self.subTest(count=count):
                def check():
                    state_pages.check_application_reservation({**sized, "storage": storage})

                def index():
                    return state_pages.index({"accounts": {}, "compute": {**compute, "storage": storage}})

                if count > storage["pages"]:
                    with self.assertRaises(ValueError):
                        check()
                    with self.assertRaises(ValueError):
                        index()
                else:
                    check()
                    self.assertEqual(index()["compute_counts"]["evm"], count)
