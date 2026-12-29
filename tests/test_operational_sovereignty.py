"""Public-only build and rules smoke checks. No credentials or network."""
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / 'research' / 'operational_sovereignty'


class OperationalSovereignty(unittest.TestCase):
    def test_local_build_without_authority(self):
        with TemporaryDirectory() as d:
            page = Path(d) / 'test.html'
            command = [sys.executable, '-IB', str(LAB/'control/build.py'), str(page)]
            subprocess.run(command, check=True, stdout=subprocess.PIPE)
            html = page.read_text(encoding='utf-8')
            for rule in ("connect-src 'none'", "form-action 'none'", "default-src 'none'",
                         "base-uri 'none'", "script-src 'sha256-"):
                self.assertIn(rule, html)
            self.assertNotIn('<script src=', html)
            self.assertIn((LAB/'engine/rules.js').read_text(encoding='utf-8').strip(),html)
            self.assertNotIn('-----BEGIN PRIVATE KEY', html)
            # Missing review data must be refused instead of producing a partial edition.
            rejected = Path(d)/'rejected.html'
            failed = subprocess.run(command[:-1] + [str(rejected),'--sources',d],
                                    stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            self.assertNotEqual(0,failed.returncode)
            self.assertFalse(rejected.exists())

    def test_rules_if_node_available(self):
        node = shutil.which('node')
        if node is None:
            self.skipTest('Optional JavaScript tests require Node.js')
        major = int(subprocess.check_output([node, '-p', "process.versions.node.split('.')[0]"]))
        if major < 20:
            self.skipTest('Use a Node.js version with the stable test runner')
        tests = sorted((LAB/'engine').glob('*.test.cjs'))
        self.assertGreaterEqual(len(tests),2)
        subprocess.run([node, '--test', *map(str,tests)],check=True,stdout=subprocess.PIPE)
