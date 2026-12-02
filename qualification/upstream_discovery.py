"""Retain two revisions of one public file and replay exactly which declaration names changed."""
from argparse import ArgumentParser
from base64 import b64decode
from datetime import datetime, timezone
from hashlib import sha1
import json
from pathlib import Path
import re
from subprocess import check_output
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from cryptogenesis.research_storage import HEX, read_bounded, retain, retained, retain_bytes, sha256
from .upstream_catalogue import SCOPES

OID = re.compile(r'[a-f0-9]{40}\Z')
MAX_SOURCE = 768 * 1024
SCHEMA = 'public.upstream.observation.v1'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('public source moved; review catalogue before following a redirect')


def get(url, limit):
    request = Request(url, headers={'Accept':'application/vnd.github+json', 'User-Agent':'CRYPTOGENESIS-public-observer'})
    with build_opener(NoRedirect()).open(request, timeout=20) as response:
        data = response.read(limit + 1)
    if not 0 < len(data) <= limit:
        raise ValueError('upstream response outside supported size')
    return json.loads(data)


def blob(data):
    return sha1(f'blob {len(data)}\0'.encode() + data).hexdigest()


def read_git(checkout, scope, ref):
    def git(*args):
        return check_output(['git', '--no-replace-objects', '-C', str(checkout), '--no-pager', *args], timeout=30)
    tip = git('rev-parse', '--verify', '--end-of-options', ref + '^{commit}').decode().strip()
    if not OID.fullmatch(tip):
        raise ValueError('supported Git object format is SHA-1')
    for rev in reversed(git('log', '-2', '--format=%H', tip, '--', scope.path).decode().splitlines()):
        spec = f'{rev}:{scope.path}'
        if not 0 < int(git('cat-file', '-s', spec)) <= MAX_SOURCE:
            raise ValueError('source file exceeds bound')
        yield rev, git('rev-parse', spec).decode().strip(), git('cat-file', 'blob', spec)


def read_api(scope, fetch=get):
    endpoint = 'https://api.github.com/repos/' + scope.repository
    records = fetch(endpoint + '/commits?' + urlencode({'path':scope.path,'per_page':2}), 512*1024)
    if type(records) is not list or len(records) != 2:
        raise ValueError('need two public revisions touching the scoped path')
    for record in reversed(records):
        rev = record['sha']
        if not isinstance(rev, str) or not OID.fullmatch(rev):
            raise ValueError('invalid GitHub commit identifier')
        item = fetch(endpoint + '/contents/' + scope.path + '?ref=' + rev, 2 * MAX_SOURCE)
        if item['path'] != scope.path or item['type'] != 'file' or item['encoding'] != 'base64':
            raise ValueError('unexpected public file metadata')
        raw = b64decode(''.join(item['content'].split()), validate=True)
        if type(item['size']) is not int or item['size'] != len(raw):
            raise ValueError('public file size differs from its metadata')
        yield rev, item['sha'], raw


def comparison(scope, bodies):
    old, new = (set(scope.names(data)) for data in bodies)
    control = set(scope.names(scope.positive.encode()))
    if not old or not new or len(control) != 1 or control & (old | new) or scope.names(b''):
        raise ValueError('projection failed positive control, negative control or population check')
    if set(scope.names(bodies[-1] + b'\n' + scope.positive.encode())) - new != control:
        raise ValueError('positive control failed against the observed file')
    return {'old_count':len(old),'new_count':len(new),'added':sorted(new-old),'removed':sorted(old-new),
            'source_changed':bodies[0] != bodies[1], 'positive_control':next(iter(control))}


def observe(root, domain, revisions, transport):
    scope = SCOPES[domain]
    entries, bodies = [], []
    for rev, expected, raw in revisions:
        if len(entries) == 2 or not OID.fullmatch(rev) or not 0 < len(raw) <= MAX_SOURCE or blob(raw) != expected:
            raise ValueError('invalid source bytes or Git object identity')
        entries.append({'commit':rev,'git_blob':expected,'sha256':retain_bytes(root/'bodies',raw),'bytes':len(raw)})
        bodies.append(raw)
    if len(entries) != 2 or entries[0]['commit'] == entries[1]['commit']:
        raise ValueError('need two distinct commits touching the scoped file')
    report = {'schema':SCHEMA,'domain':domain,'repository':scope.repository,'path':scope.path,'transport':transport,
              'observed_utc':datetime.now(timezone.utc).isoformat(timespec='seconds'),'parents':entries,
              'projection':comparison(scope,bodies)}
    return retain(root/'reports',report)


def verify(root, receipt, checkout=None):
    report = retained(root/'reports',receipt)
    scope = SCOPES[report['domain']]
    if (report['schema'], report['repository'], report['path']) != (SCHEMA, scope.repository, scope.path):
        raise ValueError('receipt scope differs from enrolled public path')
    entries = report['parents']
    if len(entries) != 2 or entries[0]['commit'] == entries[1]['commit']:
        raise ValueError('expected two distinct recorded commits')
    bodies = []
    for row in entries:
        if not OID.fullmatch(row['commit']) or not HEX.fullmatch(row['sha256']):
            raise ValueError('invalid content or revision pin')
        data = read_bounded(root/'bodies'/(row['sha256']+'.bin'), MAX_SOURCE)
        if (sha256(data),len(data),blob(data)) != (row['sha256'],row['bytes'],row['git_blob']):
            raise ValueError('retained source differs from pinned bytes')
        bodies.append(data)
    if comparison(scope,bodies) != report['projection']:
        raise ValueError('declared change differs from retained source')
    if checkout is not None:
        local = list(read_git(checkout,scope,entries[-1]['commit']))
        if local != [(r['commit'],r['git_blob'],data) for r,data in zip(entries,bodies,strict=True)]:
            raise ValueError('selected repository differs from retained revision sequence')
    return report, bodies


def console_record(root, receipt):
    report, _ = verify(root,receipt)
    return {'receipt':receipt,'domain':report['domain'],'repository':report['repository'],'path':report['path'],
            'observed_utc':report['observed_utc'],'transport':report['transport'],
            'commits':[entry['commit'] for entry in report['parents']],
            'source_digests':[entry['sha256'] for entry in report['parents']],'projection':report['projection']}


def cycle(root, domains, fetch=get):
    names = sorted(set(domains))
    if not names or set(names) - SCOPES.keys():
        raise ValueError('choose one or more enrolled public scopes')
    receipts = {}
    for domain in names:
        receipts[domain] = observe(root, domain, read_api(SCOPES[domain],fetch), 'github-https')
    return retain(root/'cycles',{'schema':'public.upstream.cycle.v1','receipts':receipts})


def verify_cycle(root, pin):
    record = retained(root/'cycles',pin)
    if record['schema'] != 'public.upstream.cycle.v1' or not record['receipts']:
        raise ValueError('expected a bounded public observation cycle')
    if set(record['receipts']) - SCOPES.keys():
        raise ValueError('unknown scope in upstream cycle')
    rows = {}
    for domain, receipt in record['receipts'].items():
        row = console_record(root,receipt)
        if domain != row['domain']:
            raise ValueError('retained observation belongs to a different domain')
        rows[domain] = row
    return {'cycle':pin,'observations':rows}


def main():
    cli = ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest='action',required=True)
    sweep = sub.add_parser('cycle',help='perform one complete pass over the selected public scopes')
    sweep.add_argument('--state',type=Path,required=True)
    sweep.add_argument('--domains',nargs='+',choices=sorted(SCOPES),default=sorted(SCOPES))
    sweep_check = sub.add_parser('verify-cycle')
    sweep_check.add_argument('--state',type=Path,required=True)
    sweep_check.add_argument('--receipt',required=True)
    collect = sub.add_parser('observe')
    collect.add_argument('--domain',choices=sorted(SCOPES),required=True)
    collect.add_argument('--ref',default='HEAD',help='select an exact local Git revision when using --checkout')
    replay = sub.add_parser('verify')
    replay.add_argument('--receipt',required=True)
    for group in (collect,replay):
        group.add_argument('--state',type=Path,required=True)
        group.add_argument('--checkout',type=Path)
    args = cli.parse_args()
    if args.action in ('cycle','verify-cycle'):
        pin = cycle(args.state,args.domains) if args.action == 'cycle' else args.receipt
        print(json.dumps(verify_cycle(args.state,pin),sort_keys=True))
        return
    if args.action == 'observe':
        scope = SCOPES[args.domain]
        entries = read_git(args.checkout,scope,args.ref) if args.checkout else read_api(scope)
        receipt = observe(args.state,args.domain,entries,'selected-git-checkout' if args.checkout else 'github-https')
    else:
        receipt = args.receipt
    report, _ = verify(args.state,receipt,args.checkout)
    print(json.dumps({'receipt':receipt,**report},sort_keys=True))


if __name__ == '__main__':
    main()
