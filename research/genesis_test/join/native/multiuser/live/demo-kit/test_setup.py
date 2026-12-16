"""Run the installed readiness loop with a fake service and no keys."""
from pathlib import Path
import subprocess
import tempfile
import unittest


class Readiness(unittest.TestCase):
    def exercise(self, scenario):
        source=Path(__file__).with_name('setup').read_text()
        loop=source[source.index('polls=0'):source.index('systemctl enable join-room-signer')]
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            (root/'out').mkdir()
            (root/'origin').write_text('https://localhost:8765')
            (root/'run').write_text('''#!/bin/bash
set -eu
test -s out/pins && grep -q false out/feed || exit 2
if [[ $scenario == bad ]];then echo BAD;else printf '%064d' 1;fi
''')
            (root/'run').chmod(0o755)
            stub="""set -eu
K=$PWD
X=$PWD
export scenario=$1
systemctl(){ [[ "$1" == is-active && "$3" == join-room-signer && "$scenario" != stopped ]]; }
sleep(){
 if [[ "$polls" == 361 ]];then echo pins >out/pins;echo '{"closed":true}' >out/feed;fi
 if [[ "$polls" == 362 ]];then echo '{"closed":false}' >out/feed;fi
}
"""
            proc=subprocess.run(['bash','-c',stub+loop,'setup',scenario],cwd=folder,
                                capture_output=True,timeout=8)
            return proc.returncode,(root/'room').read_text() if (root/'room').is_file() else None

    def test_slow_first_renewal(self):
        self.assertEqual(self.exercise('slow'),(0,'1'.zfill(64)+'\n'))

    def test_stopped_or_invalid_room(self):
        for scenario in ('stopped','bad'):
            code,room=self.exercise(scenario)
            self.assertNotEqual(code,0)
            self.assertIsNone(room)

class FailedGuest(unittest.TestCase):
    def test_failure_never_resumes_qualification(self):
        source=Path(__file__).with_name('guest.sh').read_text().split('cd /downloads')[0]
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            stub=root/'control'
            stub.write_text('#!/bin/bash\necho "CONTROL $1"\nexit 1\n')
            stub.chmod(0o755)
            for state in ('absent','existing'):
                if state=='existing':
                    (root/'chain').mkdir()
                    (root/'chain/identity').touch()
                probe=source.replace('/opt/join-test',directory).replace('/var/lib/join-test',directory)
                probe+="""
systemctl(){ echo "SYSTEM $1"; }
journalctl(){ :; }
false
echo CONTINUED
"""
                result=subprocess.run(['bash','-c',probe],capture_output=True,text=True,timeout=5)
                self.assertNotEqual(result.returncode,0)
                self.assertIn('FAILED AT',result.stdout)
                self.assertNotIn('CONTINUED',result.stdout)
                self.assertNotIn('SYSTEM reboot',result.stdout)
                if state=='existing':
                    self.assertIn('CONTROL stop',result.stdout)
                    self.assertNotIn('SYSTEM poweroff',result.stdout)
