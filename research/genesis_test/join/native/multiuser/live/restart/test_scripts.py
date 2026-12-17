"""A missing verification script must never turn a clean checkpoint active."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import service


class ControllerFiles(unittest.TestCase):
    def test_script_pins(self):
        src=service.HERE.parent
        service.verify_controller(src)
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'restart').mkdir()
            for name in ('restart/client.js','sequence.js'):
                f=root/name
                original=(src/name).read_bytes()
                with self.assertRaisesRegex(ValueError,'controller script'):
                    service.verify_controller(root)
                f.write_bytes(original+b' ')
                with self.assertRaisesRegex(ValueError,'controller script'):
                    service.verify_controller(root)
                f.write_bytes(original)
            service.verify_controller(root)

    def test_refusal_before_activation(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            args=SimpleNamespace(action='resume',kit=root/'kit')
            with patch.object(service,'HERE',root/'restart'),patch.object(service,'check_kit'), \
                 patch.object(service,'verify_sources'),patch.object(service,'publish') as publish:
                with self.assertRaisesRegex(ValueError,'controller script'):
                    asyncio.run(service.operate(args))
                publish.assert_not_called()
