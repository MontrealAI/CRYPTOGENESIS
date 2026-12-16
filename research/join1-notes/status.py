"""Check the exact non-protected release before appending the separate guest result."""
import json
from pathlib import Path
d=json.loads(Path('release.json').read_bytes())
assert d['tag_name']=='join1-tools-test-20261216.1' and d['target_commitish']=='f668b2513fcc75ea63efc4bd068188248442762f'
assert not d['draft'] and d['prerelease'] and d["id"]==485093593 and d["author"]['login']=='github-actions[bot]'
actual={a['name']:a['digest'] for a in d['assets']}
assert len(d['assets'])==7 and actual==json.loads(Path('hashes.json').read_bytes())
before='Validator runtime pending the separate installed two-boot trial.'
after='''The [separate private validator kit](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/join1-demo-test-v0.1.0-pre.1) [passed its installed two-boot Debian test](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7777432079). This updates the pending status in the packaged guide. The runtime remains separate. Its tested reboot command is `sudo /opt/join-test/control reboot`. [Pending-payment drain](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49842073185/job/153578106812) confirmed a single settlement and zero outstanding work. [Operating commands and additional cross-package evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7777478806).'''
assert d['body'].count(before)==1
Path('updated.md').write_text(d['body'].replace(before,after))
