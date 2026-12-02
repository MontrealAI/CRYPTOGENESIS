"""Import authenticated FRONTIER opportunity artifacts without granting financial authority."""

from pathlib import Path
from hashlib import sha256
import json
import os
from subprocess import run

from cryptogenesis import extensions
from cryptogenesis.codec import MAX_BYTES, loads, digest
from cryptogenesis.ledger import _identifier, _object


OPPORTUNITY = 'sovereign.frontier.opportunity.v1'
PUBLIC_OPPORTUNITY = 'signal:proof-preserving-software'
PUBLIC_SOURCE = 'b82fba472ba58ac0a5618550fa33a5bf7e93920c'


def accept_opportunity(ledger, registry, pin, signed, artifact, *, at_unix):
    receipt = extensions.verify(ledger, registry, pin, signed, at_unix=at_unix)
    if (receipt['principal'], receipt['capability']) != ('frontier', 'opportunity-brief'):
        raise ValueError('the envelope needs the enrolled FRONTIER evidence scope')
    claimed = signed['body']['artifact']
    if claimed['format'] != 'application/json' or claimed['size'] > MAX_BYTES:
        raise ValueError('the handoff needs a bounded JSON artifact')
    with Path(artifact).open('rb') as stream:
        raw = stream.read(claimed['size'] + 1)
    if len(raw) != claimed['size'] or sha256(raw).hexdigest() != claimed['sha256']:
        raise ValueError('the opportunity bytes differ from the signed artifact')
    brief = _object(loads(raw), {'schema', 'opportunity', 'objective', 'acceptance', 'artifact'}, 'FRONTIER brief')
    if brief['schema'] != OPPORTUNITY:
        raise ValueError('unsupported opportunity format')
    for key in ('opportunity', 'artifact'):
        _identifier(brief[key], 'opportunity identity')
    if type(brief['objective']) is not str or not 1 <= len(brief['objective']) <= 800:
        raise ValueError('provide a bounded opportunity objective')
    if (type(brief['acceptance']) is not list or not 1 <= len(brief['acceptance']) <= 16
            or any(type(item) is not str or not 1 <= len(item) <= 240 for item in brief['acceptance'])):
        raise ValueError('provide explicit acceptance requirements')
    return {'schema': 'sovereign.frontier.qualified-brief.v1', 'source': receipt['id'],
            'commitment': digest('frontier-opportunity-brief-v1', brief), 'acceptance': brief['acceptance'],
            'objective': brief['objective'], 'authority': 'evidence-only'}


def capture_public(source, destination, *, opportunity=PUBLIC_OPPORTUNITY):
    """Load the frozen public opportunity from FRONTIER's actual catalogue code."""
    known = {PUBLIC_OPPORTUNITY: 'reviewed-signal', 'construction:economy-flexible-compute': 'proposed-arrangement'}
    if opportunity not in known:
        raise ValueError('select a reviewed public catalogue record')
    root = Path(source).resolve(strict=True)
    commit = run(('git', '-C', str(root), 'rev-parse', 'HEAD'), check=True, capture_output=True,
                 text=True, timeout=10).stdout.strip()
    status = run(('git', '-C', str(root), 'status', '--porcelain=v1', '--untracked-files=all'),
                 check=True, capture_output=True, text=True, timeout=10).stdout
    if commit != PUBLIC_SOURCE or status:
        raise ValueError('choose a clean checkout of the pinned FRONTIER source')
    script = """
import {pathToFileURL} from 'node:url';
import {join} from 'node:path';
const module = await import(pathToFileURL(join(process.argv[1], 'products/frontier-mcp/core.mjs')));
console.log(JSON.stringify(module.getOpportunity({id:process.argv[2],lang:'en'})));
"""
    data = run(('node', '--input-type=module', '-e', script, str(root), opportunity),
               check=True, capture_output=True, timeout=20, env={'PATH': os.environ.get('PATH', '')}).stdout
    if not 0 < len(data) <= 64 * 1024:
        raise ValueError('FRONTIER returned an invalid public record size')
    record = json.loads(data)
    if record['id'] != opportunity or record['kind'] != known[opportunity] or not record['strongestAlternative']:
        raise ValueError('public opportunity differs from the frozen campaign')
    Path(destination).write_bytes(data)
    return {'revision': commit, 'id': record['id'], 'upstream_sha256': sha256(data).hexdigest(),
            'title': record['title'], 'scope': 'public catalogue'}
