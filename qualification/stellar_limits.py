"""Inventory potential source and deployment bounds; classification is explicit and conservative."""

import argparse
import ast
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
from subprocess import check_output
import sys

ROOT = Path(__file__).resolve().parents[1]
SYMBOL = re.compile(r'MAX|LIMIT|BUDGET|CAPACITY|WINDOW|PAGE|ENVELOPE|RESERVE|DEPTH|TIMEOUT|FUEL|SLOT|BOUND|QUORUM|INTERVAL|WORKERS|BYTES')
TEXT = {'.c','.h','.cc','.cpp','.go','.rs','.java','.js','.jsx','.mjs','.cjs','.ts','.tsx',
        '.sol','.vy','.wat','.sh','.conf','.service','.timer','.toml','.yml','.yaml','.html',
        '.dockerfile','.smt2','.lean','.xml','.in'}
SOURCE_TOKENS = re.compile(
    r'\b(?:MAX_[A-Z_0-9]+|RLIMIT_[A-Z_0-9]+|SIZE_MAX|UINT(?:8|16|32|64)_MAX|setrlimit|'
    r'max(?:imum|Length|Items|Size|Bytes|Depth|Workers|Connections|Buffer|Pages|Gas|Fee|Value)|'
    r'timeout(?:-minutes)?|max-parallel|concurrency|runs-on|TasksMax|MemoryMax|CPUQuota|'
    r'Limit\w+|StartLimit\w+|Timeout\w+|RestartSec|OnUnitActiveSec|'
    r'gasLimit|gas_limit|memory\.grow|(?:i32|i64|u32|u64|uint\d+)\.(?:load|store|const)|'
    r'(?:size_t|usize|int(?:16|32|64)_t|uint(?:8|16|32|64|128|256)(?:_t)?|u(?:16|32|64|128)|'
    r'int(?:32|64))\b|(?:memory|table)\s+[0-9]+|(?:len|size|length)\b.{0,32}[<>]=?\s*\d+|'
    r'(?:length|maxlength|size|max|min)\s*=\s*["\']?\d+|\[[0-9]{2,}\]|#define\s+[A-Z_0-9]+\s+\d+)',
    re.IGNORECASE)
JSON_BOUNDS = {'minimum','maximum','exclusiveminimum','exclusivemaximum','maxitems','minitems','maxproperties',
               'maxdepth','maxbytes','maxsize','maxlength','minlength','timeout','fuel','gas','bound','capacity','pages'}
RUNTIME_KNOWN = {'MAX_DEPTH','MAX_FUEL','MAX_CODE','MAX_TRANSACTIONS','MAX_BYTES','MAX_STRING','MAX_ITEMS',
                 'MAX_DEPENDENCIES','MAX_EVENTS','MAX_ENVELOPE','MAX_HTTP_BYTES','PAGE_SIZE','PARTITION_ROWS',
                 'MAX_GAS','MAX_INPUT','MAX_RETURN_BYTES','PAGE_STEPS','MAX_LOG_BYTES','MAX_WORDS'}
DEPLOYED = {'MAX_ACCOUNTS','MAX_PAGES','MAX_PENDING','MAX_ACTIVE','MAX_ACTIVE_SLOTS','MAX_SLOTS','MAX_CONTRACTS'}


def classification(path, kind, name, excerpt):
    if kind == "external technology pin":
        return "technology replacement dependency"
    if path.startswith("tests/"):
        return "test assertion or fixture"
    if kind == "cardinality test" and re.fullmatch(r"len\(.+\) (?:==|!=) len\(.+\)", excerpt):
        return "relative shape invariant"
    if (path,name) in {('cryptogenesis/ledger.py','MAX_ACCOUNTS'),('cryptogenesis/evolution_registry.py','MAX_TRANSITIONS'),
                        ('sovereign_compute/runtime.py','MAX_CONTRACTS'),('sovereign_compute/native.py','MAX_CONTRACTS')}:
        return 'legacy compatibility'
    if path.startswith('.github/workflows/') or path.endswith(('.service','.timer')) or name in DEPLOYED:
        return 'deployment capacity'
    if name in RUNTIME_KNOWN or 'setrlimit(' in excerpt or 'RLIMIT_' in excerpt:
        return 'operation or local resource budget'
    if name == 'host physical observation' or 'os.cpu_count()' in excerpt or 'sysconf(' in excerpt or '/sys/class/powercap' in excerpt:
        return 'physical resource observation'
    return 'unresolved; human review'


def python_bounds(data):
    tree = ast.parse(data)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0],ast.Name):
            name = node.targets[0].id
            if name.isupper() and SYMBOL.search(name):
                yield node.lineno,'named policy',name,ast.unparse(node.value)
        elif isinstance(node,ast.Compare) and any(isinstance(child,ast.Call) and isinstance(child.func,ast.Name)
                    and child.func.id=='len' for child in ast.walk(node)):
            yield node.lineno,'cardinality test','',ast.unparse(node)
        elif isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr in ('cpu_count','sysconf','setrlimit'):
            yield node.lineno,'runtime resource interface','',ast.unparse(node)


def json_bounds(document, path=''):
    if isinstance(document, dict):
        for key,value in document.items():
            field = path+'/'+key.replace('~','~0').replace('/','~1')
            if str(key).lower() in JSON_BOUNDS and isinstance(value,(int,str)):
                yield 0,'JSON field',field,str(value)
            yield from json_bounds(value, field)
    elif isinstance(document, list):
        for i,value in enumerate(document):
            yield from json_bounds(value, path+'/'+str(i))


def wasm_bounds(data):
    if data[:8] != b'\x00asm\x01\x00\x00\x00':
        raise ValueError('unknown WebAssembly file')
    offset = 8
    while offset < len(data):
        kind, start = data[offset], offset
        offset += 1
        size = 0
        for i in range(5):
            byte = data[offset]
            offset += 1
            size |= (byte & 127) << (7*i)
            if not byte & 128:
                break
        else:
            raise ValueError('oversized WebAssembly section length')
        if offset+size > len(data):
            raise ValueError('truncated WebAssembly section')
        yield start,'Wasm binary section','section-'+str(kind),str(size)+' payload bytes'
        offset += size


def area(path):
    if path.startswith(('tests/','qualification/','research/','examples/')):
        return 'qualification, research or fixture'
    if path.startswith(('.github/','deploy/')) or path in ('Dockerfile','Makefile','pyproject.toml'):
        return 'build or operation'
    if path.startswith(('explorer/','participant/','docs/')):
        return 'public interface or documentation'
    return 'application or protocol'


def method(path):
    lower = path.lower()
    suffix = Path(lower).suffix
    if path.startswith('evidence/') or path in ('participant/history.js','explorer/history.js','explorer/ledger.jsonl'):
        return 'excluded: historical or generated evidence'
    if path in ('cryptogenesis/wallet_web/scan-qr.js','cryptogenesis/_wallet_qrcode.py'):
        return 'excluded: bundled external QR implementation'
    if suffix in ('.mod','.sum','.lock') or Path(path).name in ('package-lock.json','prague-requirements.txt','witness-requirements.txt'):
        return 'pinned external dependency manifest'
    if suffix=='.py':
        return 'Python AST'
    if suffix=='.wasm':
        return 'binary Wasm sections'
    if suffix=='.json':
        return 'JSON structure and named resource fields'
    if suffix in TEXT or Path(path).name.lower() in ('dockerfile','makefile'):
        return 'source or configuration lines'
    return 'excluded: documentation, media, archives or dependency pins'


def inspect(revision='HEAD'):
    revision = check_output(['git','-C',str(ROOT),'rev-parse','--verify',revision+'^{commit}'],text=True).strip()
    tracked = check_output(['git','-C',str(ROOT),'ls-tree','-r','-z',revision]).split(b'\x00')
    coverage, rows = {}, []
    for entry in tracked:
        if not entry:
            continue
        header, filename = entry.split(b'\t',1)
        path = filename.decode()
        route = method(path)
        coverage[path] = {'method':route,'git_object':header.decode().split()[-1],'area':area(path)}
        if route.startswith('excluded'):
            continue
        source = (ROOT/path).read_bytes()
        # Never silently emit a mixed-revision index for a locally changed source.
        expected = coverage[path]['git_object']
        from hashlib import sha1
        if sha1(b'blob '+str(len(source)).encode()+b'\0'+source).hexdigest()!=expected:
            raise ValueError('working source differs from selected revision: '+path)
        if route=='Python AST':
            found = python_bounds(source.decode())
        elif route=='binary Wasm sections':
            found = wasm_bounds(source)
        elif route=='pinned external dependency manifest':
            # The complete file is pinned in the coverage record, including transitive checksums.
            # List dependency version declarations without copying long per-file integrity tables.
            declared = re.compile(r'^(?:version\s*=|go\s+[0-9]|[^#\s]+==[0-9]|\s*[^\s]+\s+v[0-9.]+(?:$| \S+))')
            found = ((n,'external technology pin','',line.strip()) for n,line in enumerate(source.decode().splitlines(),1)
                     if declared.search(line) and len(line)<220 and not line.strip().endswith('/go.mod'))
        elif route.startswith('JSON'):
            found = json_bounds(json.loads(source))
        else:
            found = ((n,'source or configuration match','',line.strip()) for n,line in enumerate(
                     source.decode().splitlines(),1) if SOURCE_TOKENS.search(line))
        for line,kind,name,expression in sorted(found):
            # Generated lines can be very large. Full content stays addressable through the Git object.
            excerpt = expression if len(expression)<=360 else expression[:300]+'... SHA256 '+sha256(expression.encode()).hexdigest()
            rows.append((path,line,kind,name,classification(path,kind,name,expression),excerpt))
    return revision, coverage, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision',default='HEAD')
    parser.add_argument('--coverage',type=Path,help='write file-level coverage and explicit exclusions')
    args = parser.parse_args()
    revision, coverage, rows = inspect(args.revision)
    if args.coverage:
        report = {'source':revision,'files':coverage,'counts':dict(Counter(x['method'] for x in coverage.values())),
                  'observations':{key:sum(1 for row in rows if row[4]==key) for key in (
                      'legacy compatibility','deployment capacity','operation or local resource budget',
                      'physical resource observation','relative shape invariant','test assertion or fixture',
                      'technology replacement dependency','unresolved; human review')},
                  'scope':'Candidate static findings. Source coverage is not a dynamic, formal or third-party review.'}
        args.coverage.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    writer = csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(('source','line_or_wasm_byte','observation','symbol_or_pointer','classification','expression'))
    writer.writerows(rows)


if __name__ == '__main__':
    main()
