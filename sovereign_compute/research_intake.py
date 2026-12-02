"""Freeze an evidence-backed physical research milestone for independent commissioning review."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import re

from cryptogenesis import wallet
from cryptogenesis.codec import canonical
from cryptogenesis.ledger import _identifier, _integer, _object
from cryptogenesis.research_storage import read_bounded


DIMENSIONS = ('feasibility','impact','safety','resources','financing')


def review(proposal, evidence):
    _object(proposal,{'title','domains','objective','unit','direction','observed_baseline','target','measurement_method',
                      'observation_period','dimensions','source_refs','successor','cost_scope'}, 'physical work proposal')
    fields = proposal['domains']
    if type(fields) is not list or not 1 <= len(fields) <= 32 or any(type(name) is not str for name in fields):
        raise ValueError('select one to thirty-two research domain identifiers')
    if fields != sorted(set(fields)):
        raise ValueError('research domain identifiers must be unique and sorted')
    for name in fields:
        _identifier(name, 'research domain')
    for name in ('title','objective','unit','measurement_method','observation_period','successor','cost_scope'):
        if type(proposal[name]) is not str or not 1 <= len(proposal[name].strip()) <= 1200:
            raise ValueError(f'provide a bounded {name}')
    measure, target = proposal['observed_baseline'],proposal['target']
    for name,value in (('baseline',measure),('target',target)):
        _object(value,{'numerator','denominator'},name)
        _integer(value['numerator'],0,label=name); _integer(value['denominator'],1,label=name)
    delta = target['numerator']*measure['denominator'] - measure['numerator']*target['denominator']
    direction = proposal['direction']
    if direction not in ('increase','decrease','characterize') or (direction == 'increase' and delta <= 0) or (direction == 'decrease' and delta >= 0):
        raise ValueError('prospective target must agree with the stated physical direction')
    refs = proposal['source_refs']
    if type(refs) is not list or not 1 <= len(refs) <= 32 or refs != sorted(set(refs)):
        raise ValueError('include a bounded ordered set of public evidence digests')
    for sha in refs:
        if type(sha) is not str or not re.fullmatch('[0-9a-f]{64}',sha) or sha256(read_bounded(Path(evidence)/sha,2*1024*1024)).hexdigest()!=sha:
            raise ValueError('existing source evidence must reproduce its exact hash')
    dimensions = _object(proposal['dimensions'],set(DIMENSIONS),'research commissioning dimensions')
    unresolved = []
    for name in DIMENSIONS:
        item = _object(dimensions[name],{'status','basis','refs'},name)
        if (item['status'] not in ('documented','unknown','adverse') or type(item['basis']) is not str
                or not 1 <= len(item['basis']) <= 1200 or type(item['refs']) is not list
                or set(item['refs'])-set(refs) or (item['status']=='documented' and not item['refs'])):
            raise ValueError(f'record the available evidence and uncertainty for {name}')
        if item['status'] != 'documented':
            unresolved.append(name)
    return {'schema':'sovereign.physical-intake-review.v1','proposal_sha256':sha256(canonical(proposal)).hexdigest(),'domains':fields,
            'unit':proposal['unit'],'remaining_questions':unresolved,'status':'requires-independent-priority-and-safety-review',
            'authority':'evidence-only','physical_deployment_authorized':False}


def main():
    p=ArgumentParser(description=__doc__);p.add_argument('proposal',type=Path);p.add_argument('evidence',type=Path)
    args=p.parse_args(); print(canonical(review(wallet.read_json(args.proposal),args.evidence)).decode())


if __name__=='__main__':
    main()
