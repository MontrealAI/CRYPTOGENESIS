"""Check SSZ roots against an offline ethereum/consensus-spec-tests checkout. PyYAML only."""
from pathlib import Path
import sys

import yaml
import beacon
from contract import check

REVISION='bc5c1a7fb2a8871aaffd4b16ee4dd9c72bb81908'
VECTORS=[
    (beacon.attestation_data,'phase0','AttestationData','0x32b90e17db088a6aa78afa8135d0279c7e720c59954b2ceae4c5d318489e39e5'),
    (beacon.attestation,'electra','Attestation','0x5be855e3214ab282b479c5ab439f71a7dad2b679a9ab120932cc3582053a1a83'),
    (beacon.execution,'deneb','ExecutionPayload','0xad492ef81f87cc7ecf397f145d13760f8cc519cddbaa5c36a77a1a42c466cff3'),
]


def main(path):
    for func,fork,kind,digest in VECTORS:
        directory=path/'tests/mainnet'/fork/'ssz_static'/kind/'ssz_random/case_0'
        reference=yaml.safe_load((directory/'roots.yaml').read_bytes())
        value=yaml.safe_load((directory/'value.yaml').read_bytes())
        check(reference['root']==digest=='0x'+func(value).hex(),'SSZ reference mismatch '+kind)
        print(kind,digest)


if __name__=='__main__':
    main(Path(sys.argv[1]))
