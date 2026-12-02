"""One-shot reconstruction and publication of the sealed valueless public foundation prerelease."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from time import sleep
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile

REPO = 'MontrealAI/CRYPTOGENESIS'
SOURCE = '08562f88484bd1a6dac7dba82e137e10ca53f17b'
TREE = '3885b1314e66556f1730532d197070b8286abe44'
TAG = 'sovereign-foundation-v0.1.0-alpha.1'
TITLE = 'SOVEREIGN Ω Foundation — valueless alpha 1'
DRAFT_ALIAS = 'untagged-8f878589720a6629ff6f'
RUN = 46929544353
MANIFEST = 'a0f5dd9d58d758297e977f3ce747f3ec7b084522a4d1ffd41a0887e3036b1a2d'
RECORDS = Path(__file__).resolve().parent / 'records'
API = 'https://api.github.com/repos/' + REPO
UPLOADS = 'https://uploads.github.com/repos/' + REPO
DOCS = 'foundation-operator-and-network-001.zip'
NOTES_SHA256 = 'de91707491394ac931efa98af275511f7a0fa0c2dbc306bb4c691f8e119e40f8'
MEMBER_RECORDS = ('FOUNDATION-START-HERE.md', 'foundation-provenance.json', 'foundation-verification.json', 'SHA256SUMS')


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError(f'expected a regular file: {path.name}')
    with path.open('rb') as stream:
        value = sha256()
        for chunk in iter(lambda: stream.read(1024*1024), b''):
            value.update(chunk)
    return value.hexdigest()


def expected():
    path = RECORDS / 'SHA256SUMS'
    check(digest(path) == MANIFEST, 'incorrect sealed checksum file')
    result = {}
    for line in path.read_text('ascii').splitlines():
        match = re.fullmatch(r'([a-f0-9]{64})  ([A-Za-z0-9][A-Za-z0-9_.-]*)', line)
        check(match and match[2] not in result, 'noncanonical sealed manifest')
        result[match[2]] = match[1]
    check(len(result) == 14 and 'SHA256SUMS' not in result, 'foundation asset count differs')
    return {**result, 'SHA256SUMS': MANIFEST}


def provenance():
    checks = expected()
    for name in MEMBER_RECORDS:
        check(digest(RECORDS/name) == checks[name], 'release-side record differs')
    data = json.loads((RECORDS/'foundation-provenance.json').read_bytes())
    check((data['repository'],data['source'],data['tree'],data['tag']) == (REPO,SOURCE,TREE,TAG)
          and data['financial_activation'] is False and data['custody_and_capital_activation'] == 'unauthorized',
          'source or valueless qualification differs')
    return data


def verify_output(output):
    checks = expected()
    check(not output.is_symlink() and set(p.name for p in output.iterdir()) == checks.keys(), 'unexpected payload directory')
    for name, checksum in checks.items():
        check(digest(output/name) == checksum, f'sealed asset differs: {name}')
    return checks


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError('unexpected authenticated API redirect')


def api(path, *, method='GET', body=None, upload=None, missing=False):
    token = os.environ['GH_TOKEN']
    url = (UPLOADS if upload else API) + '/' + path
    headers = {'Authorization':'Bearer ' + token,'X-GitHub-Api-Version':'2022-11-28','Accept':'application/vnd.github+json',
               'User-Agent':'CRYPTOGENESIS-foundation-release'}
    data = None
    if body is not None:
        data = json.dumps(body).encode('utf-8')
        headers['Content-Type']='application/json'
    if upload:
        data = upload.open('rb')
        headers.update({'Content-Type':'application/octet-stream','Content-Length':str(upload.stat().st_size)})
    try:
        request = Request(url, method=method, headers=headers, data=data)
        with build_opener(NoRedirect()).open(request,timeout=180) as response:
            raw = response.read(4*1024*1024 + 1)
            check(len(raw) <= 4*1024*1024, 'unexpected API response size')
            return json.loads(raw)
    except HTTPError as error:
        if missing and error.code == 404:
            return None
        raise ValueError(f'GitHub returned HTTP {error.code} on {method} {path.split("?")[0]}') from None
    finally:
        if upload:
            data.close()


def validate_run(run):
    check((run['id'], run['head_sha'], run['head_branch'], run['event'],run['run_attempt'],
           run['status'],run['conclusion'],run['path'],run['repository']['full_name']) ==
          (RUN,SOURCE,'main','push',1,'completed','success','.github/workflows/qualification.yml',REPO),
          'canonical source qualification differs')


def artifact_rows():
    data = provenance()
    wanted = {row['artifact'] for row in data['files'].values() if 'artifact' in row}
    artifacts = data['canonical_qualification']['artifacts']
    return {row['id']:row for row in artifacts if row['id'] in wanted}


def fetch(cache):
    validate_run(api(f'actions/runs/{RUN}'))
    cache.mkdir(parents=True, exist_ok=False)
    for identifier, row in artifact_rows().items():
        metadata = api(f'actions/artifacts/{identifier}')
        parent = metadata['workflow_run']
        check((metadata['id'],metadata['name'],metadata['digest'],metadata['size_in_bytes'],metadata['expired'],
               parent['id'],parent['head_sha']) ==
              (identifier,row['name'],row['digest'],row['bytes'],False,RUN,SOURCE), 'upstream artifact identity differs')
        # gh handles the short-lived signed download URL. Only pinned original ZIP bytes reach assembly.
        out = cache/(row['name']+'.zip')
        with out.open('xb') as stream:
            subprocess.run(['gh','api','--hostname','github.com',f'repos/{REPO}/actions/artifacts/{identifier}/zip'],
                           check=True,stdout=stream,timeout=300)
        check(digest(out) == row['digest'].removeprefix('sha256:'), 'upstream container digest differs')


def assemble(source, cache, output):
    data = provenance()
    revision = subprocess.check_output(['git','--no-replace-objects','-C',str(source),'rev-parse','HEAD','HEAD^{tree}'],text=True).splitlines()
    check(revision == [SOURCE,TREE], 'select the exact canonical source checkout and tree')
    output.mkdir(parents=True, exist_ok=False)
    rows = artifact_rows()
    for identifier, row in rows.items():
        path = cache/(row['name']+'.zip')
        check(path.stat().st_size == row['bytes'] and 'sha256:'+digest(path) == row['digest'], 'upstream archive differs')
        with ZipFile(path) as archive:
            members = archive.namelist()
            for name, spec in data['files'].items():
                if spec.get('artifact') != identifier:
                    continue
                if 'path' not in spec:
                    shutil.copyfile(path,output/name)
                    continue
                member = spec['path']
                check(members.count(member) == 1 and archive.getinfo(member).file_size == spec['bytes'],
                      'selected archive member is ambiguous or differs in length')
                with archive.open(member) as original, (output/name).open('xb') as target:
                    shutil.copyfileobj(original,target)
    with (output/DOCS).open('xb') as stream:
        subprocess.run(['git','--no-replace-objects','-C',str(source),'archive','--format=zip','--prefix=SOVEREIGN/',SOURCE,
                        '--',*data['files'][DOCS]['git_paths']], stdout=stream,check=True,env={**os.environ,'TZ':'America/Toronto'})
    for name in MEMBER_RECORDS:
        shutil.copyfile(RECORDS/name,output/name)
    return verify_output(output)


def notes():
    path = RECORDS.parent / 'release-notes.md'
    check(digest(path) == NOTES_SHA256,'approved release notes differ')
    return path.read_text(encoding='utf-8')


def same_notes(body):
    return isinstance(body,str) and body.replace('\r\n','\n').rstrip('\n') == notes().rstrip('\n')


def same_draft(identifier):
    release = api(f'releases/{identifier}')
    allowed_tag = release['tag_name'] == TAG or (
        release['draft'] is True and release['tag_name'] == DRAFT_ALIAS and release['target_commitish'] == SOURCE)
    check(release['id'] == identifier and allowed_tag and (release['name'],release['prerelease']) == (TITLE,True),
          'reserved prerelease identity differs')
    check(same_notes(release.get('body')), 'release body differs from the approved operator notes')
    ref = api('git/ref/tags/'+TAG,missing=True)
    if ref is None:
        check(release['draft'] is True and release['target_commitish'] == SOURCE,
              'draft without a published tag must explicitly target the frozen commit')
    else:
        obj = ref['object']
        if obj['type'] == 'tag':
            obj = api('git/tags/'+obj['sha'])['object']
        check((obj['type'],obj['sha']) == ('commit',SOURCE), 'tag differs from canonical foundation source')
    return release


def reserved_id(selected=None, *, allow_absent=False):
    matched = []
    page = 1
    while True:
        releases = api(f'releases?per_page=100&page={page}')
        for item in releases:
            if item['tag_name'] in (TAG,DRAFT_ALIAS) or item['name'] == TITLE:
                check(item['tag_name'] in (TAG,DRAFT_ALIAS) and item['name'] == TITLE,'another release occupies the reserved tag or name')
                matched.append(item['id'])
        if len(releases) < 100:
            break
        page += 1
    if not matched and allow_absent:
        return None
    check(len(matched) == 1 and (selected is None or matched == [selected]),'no unique intended existing release ID')
    return matched[0]


def create_or_resume(selected):
    current = reserved_id(selected,allow_absent=selected is None)
    if current is not None:
        return current
    check(api('git/ref/tags/'+TAG,missing=True) is None and api('releases/tags/'+TAG,missing=True) is None,
          'reserved release tag is already occupied; no draft created')
    current = reserved_id(allow_absent=True)
    if current is not None:
        return current
    body = {'tag_name':TAG,'target_commitish':SOURCE,'name':TITLE,'body':notes(),'draft':True,
            'prerelease':True,'make_latest':'false'}
    created = api('releases',method='POST',body=body)
    identifier = created.get('id')
    check(type(identifier) is int and identifier > 0 and created.get('draft') is True and created.get('prerelease') is True
          and (created.get('tag_name'),created.get('name'),created.get('target_commitish')) == (TAG,TITLE,SOURCE)
          and same_notes(created.get('body')), 'GitHub returned an unexpected draft identity')
    # Reconcile the API-returned ID with a fresh authenticated listing before any asset transfer.
    for attempt in range(6):
        matched = reserved_id(identifier,allow_absent=True)
        if matched == identifier:
            same_draft(identifier)
            return identifier
        if attempt < 5:
            sleep(2)
    raise ValueError('new draft could not be verified in the authenticated listing; no assets transferred')


def listed(identifier, checks, output):
    rows = api(f'releases/{identifier}/assets?per_page=100')
    result = {}
    check(isinstance(rows,list) and len(rows) <= len(checks), 'unexpected release attachment count')
    for row in rows:
        name = row['name']
        check(name in checks and name not in result and row['state'] == 'uploaded'
              and row['size'] == (output/name).stat().st_size and row['digest'] == 'sha256:'+checks[name],
              'existing attachment differs; leave the draft intact for inspection')
        result[name] = row['id']
    return result


def publish(output, identifier, *, finish):
    checks = verify_output(output)
    identifier = create_or_resume(identifier)
    release = same_draft(identifier)
    known = listed(identifier,checks,output)
    if not release['draft']:
        check(release['immutable'] is True and set(known) == set(checks), 'published prerelease differs')
        return
    for name in sorted(checks.keys()-known.keys()):
        # A retry or concurrent UI operation can already have attached the same bytes.
        check(same_draft(identifier)['draft'] is True, 'draft was published during preparation')
        if name in listed(identifier,checks,output):
            continue
        result = api(f'releases/{identifier}/assets?name='+quote(name,safe=''),method='POST',upload=output/name)
        check((result['name'],result['digest'],result['state']) == (name,'sha256:'+checks[name],'uploaded'),
              'uploaded attachment differs')
    check(set(listed(identifier,checks,output)) == checks.keys(), 'remote asset set incomplete')
    if finish:
        # The owner independently confirmed repository immutability before this exact draft.
        check(reserved_id(identifier) == identifier and same_draft(identifier)['draft'] is True, 'draft has changed before publication')
        api(f'releases/{identifier}',method='PATCH',body={'draft':False,'prerelease':True,'make_latest':'false','target_commitish':SOURCE,'tag_name':TAG})
        result = same_draft(identifier)
        check(result['draft'] is False and result['immutable'] is True and set(listed(identifier,checks,output)) == checks.keys(),
              'published immutable prerelease has not been verified')


def main():
    args = ArgumentParser(description=__doc__)
    commands = args.add_subparsers(dest='action',required=True)
    download = commands.add_parser('fetch')
    download.add_argument('cache',type=Path)
    build = commands.add_parser('assemble')
    build.add_argument('source',type=Path)
    build.add_argument('cache',type=Path)
    build.add_argument('output',type=Path)
    for name in ('verify','publish','attach'):
        sub = commands.add_parser(name)
        sub.add_argument('output',type=Path)
        if name != 'verify':
            sub.add_argument('--release-id',type=int)
    opts=args.parse_args()
    if opts.action == 'fetch':
        fetch(opts.cache)
    elif opts.action == 'assemble':
        assemble(opts.source,opts.cache,opts.output)
    elif opts.action == 'verify':
        verify_output(opts.output)
    else:
        check(opts.release_id is None or opts.release_id > 0,'select the intended draft ID')
        publish(opts.output,opts.release_id,finish=opts.action=='publish')


if __name__ == '__main__':
    main()
