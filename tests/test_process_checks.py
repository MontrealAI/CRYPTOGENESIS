"""Only anonymous pipe checks and inert children. No validator dispatch."""
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Box
from unittest import TestCase
from unittest.mock import Mock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts/scale_test"))
import process_checks as checks
import process_probe as probe

campaign = probe.campaign


class Channels(TestCase):
    def test_bounded_order(self):
        entries = [(str(i), Box(pid=i)) for i in range(1, 2049)]
        got = []
        for group in checks.groups(entries, 512):
            self.assertLessEqual(sum(len(line) for _,line in group),512)
            for role, line in group:
                self.assertEqual(json.loads(line), {"operation":"poll","pid":int(role)})
                got.append(role)
        self.assertEqual(got, [r for r,_ in entries])

    def test_wrong_pid(self):
        for pid in [0, -1, True, None]:
            self.assertRaises(ValueError,list, checks.groups([("a",Box(pid=pid))], 4096))

    def test_small_bound(self):
        self.assertRaises(ValueError,list,checks.groups([("a",Box(pid=1))], 4))

    def test_real_launcher_refuses_middle_exit(self):
        # Run isolated to keep the actual launcher independent of test mocks.
        with TemporaryDirectory() as d:
            result = probe.run(5,2,Path(d))
        self.assertTrue(result["dead_child_refused"] and result["alignment"])
        self.assertFalse(result["qualifying"])

    def test_malformed(self):
        class Stream(StringIO):
            def fileno(self):
                return 4
        for ending in ("null", "", "true\n", "-200\n", "800\n", "x\n"):
            pool = Box(server=Box(stdin=Stream(),stdout=Stream("null\n"+ending)))
            peers = Box(peers={str(i):Box(pid=i,pool=pool) for i in (1,2)})
            with patch.object(checks.os,"fpathconf",return_value=512):
                self.assertRaises((campaign.LedgerError,ValueError),checks.check,campaign,peers,"probe")

    def test_deadline(self):
        peers = campaign.Peers.__new__(campaign.Peers)
        w = campaign.SharedOperator.__new__(campaign.SharedOperator)
        w.pool = campaign.OperatorPool.__new__(campaign.OperatorPool)
        peers.peers = {"w":w}
        predicate = Mock(return_value=False)
        with (checks.installed(campaign),patch.object(campaign,"monotonic",side_effect=[0,0,100]),
              patch.object(checks,"check") as check,patch.object(campaign,"sleep") as sleep):
            self.assertRaises(campaign.LedgerError,peers.wait,predicate,"probe")
            predicate.assert_called_once()
            check.assert_called_once()
            sleep.assert_called_once_with(.07)

    def test_fallback(self):
        peers = campaign.Peers.__new__(campaign.Peers)
        w = Mock()
        w.poll.return_value = None
        peers.peers = {"w":w}
        with checks.installed(campaign):
            self.assertEqual("done",peers.wait(lambda: "done","probe"))
        w.poll.assert_called_once()
