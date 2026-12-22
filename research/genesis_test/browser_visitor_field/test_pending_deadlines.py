"""The assembly, signed scope and guest must agree before a leased store may open."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch

import pending_config_assembly as assembly
import pending_courier_io as courier
import pending_recovery_guest as guest
from pending_eice_operator import Hold
from test_pending_config_assembly import fixture,authority


class Deadlines(unittest.TestCase):
    def test_four_assembled_seats_enforce_both_limits(self):
        spec=fixture("/private/out")
        raw=authority(spec)
        files=assembly.assemble(spec,raw,assembly.sha(raw))
        plan=assembly.decode(files["plan.json"])
        for seat in assembly.SEATS:
            cfg=assembly.decode(files[seat+"-install.json"])["case"]
            self.assertEqual((cfg["stop"],plan["latest_stop"]),(2060,2060))
            native=assembly.decode(files["operator.json"])["native"]["guest_stop"]
            self.assertEqual(native,1990)
            scope=dict(run=plan["run"],id=plan["pending"],runtime=plan["runtime"],
                       h2_tip=plan["parent"],stop=native)
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)
                packet=courier.scope_packet(plan,seat,assembly.decode(raw),scope,b"opaque")
                with patch.object(courier.time,"time",return_value=1950):
                    courier.accept_packet(packet,cfg,root)
                check=Mock(return_value="decoder reached")
                def read(when,expires):
                    return guest.read_scoped_stage(root,cfg["run"],cfg["provider_plan_sha"],
                        expires,-1,check,clock=lambda:when)
                for when,expires in ((1899,2060),(2060,2060),(1950,1940),(1950,2059),
                                     (1950,2061),(1950,1990),(1950,True)):
                    with self.assertRaises(Hold):
                        read(when,expires)
                check.assert_not_called()
                self.assertEqual(read(1989,cfg["stop"]),"decoder reached")
                check.assert_called_once_with(scope,b"opaque")

    def test_private_boundary_markers_preserve_error_and_omit_inputs(self):
        import json
        import trusted_sole_operator as op
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            note=op.run_trace(root,{"run":"a"*64})
            self.assertEqual(op.traced_native(note,"context",len)("private-input"),13)
            error=ValueError("private-error")
            with self.assertRaises(ValueError) as result:
                op.traced_native(note,"scope",Mock(side_effect=error))("private-input")
            self.assertIs(result.exception,error)
            note("stop-enter")
            records=[p.read_text() for p in sorted(root.glob("pending-diag-*.json"))]
            self.assertNotIn("private-","".join(records))
            self.assertEqual([json.loads(r)["phase"] for r in records],
                ["native-context-enter","native-context-pass","native-scope-enter","native-scope-hold","stop-enter"])
