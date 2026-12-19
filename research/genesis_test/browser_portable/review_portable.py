"""Verify retained public TEST handoffs with externally recorded digests."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from handoff import ROOT, review, read, check
import json
runs = [
('68ca31afec2b924c7df90ec7359cd4b76b8e37d0b84aba4e1423061636e114d8','3039ef332626e9cd6f789c008dee18b05e22954f3795f7d2032c7ca8002f7348'),
('b5f2232cae32d099194ee64fe8474d4442bf615a995fa6c61d98ae9cf0d553de','158771a491894b4146323b16f0e03f1446ad9422d3c578d99b971c58d8a467f9'),
('ae4b131933adca956763df3b672773017ad0e0bbd31c1778a983cdada402e3cc','987135157411f89039c68b4bae59745e136c41e3a2f0809d72d32f52c282eefb')]
chains,owners,ids=set(),set(),set()
for n,(anchor,other) in enumerate(runs,2):
    folder=ROOT/f'ui{n}'
    review(folder,anchor,other)
    chains.add(json.loads(read(folder,'pins'))['chain'])
    receipts=json.loads(read(folder,'restored'))
    owners.add(receipts['owner']['owner'])
    ids.update(receipts[k]['id'] for k in ('first','second'))
check((len(chains),len(owners),len(ids))==(3,3,6),'repeated history')
print('PASS three isolated chains, three owners, six payments')
