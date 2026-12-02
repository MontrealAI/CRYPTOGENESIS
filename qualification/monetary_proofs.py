"""Run the two enrolled monetary arithmetic models and cold-check their complete result vectors."""
from argparse import ArgumentParser
import ctypes
from ctypes.util import find_library
from hashlib import sha256
from importlib.resources import files
import json
from pathlib import Path
from shutil import which
import subprocess
import sys

from cryptogenesis.codec import loads
from cryptogenesis.research_storage import read_bounded

SCHEMA = 'public.monetary.smt-arithmetic.v1'
MODELS = {
    'conservation.smt2': (
        'af0a4b25a99e2add8219d04ec2a44310e97d28c8cd59f1a17f73029388a31a98',
        (('genesis-invariant','unsat'), ('positive-award-reachable','sat'), ('transition-induction','unsat'),
         ('excess-supply','unsat'), ('weakened-unfunded-issuance','sat'), ('repeated-job-or-artifact','unsat'),
         ('weakened-artifact-guard','sat'))),
    'active_and_annual_bounds.smt2': (
        '82fdbba7d82989ef4596c0afc43aab8c27f5593296d56e039c1774dc3d96d67b',
        (('funded-obligation','unsat'), ('payment-or-return','unsat'), ('year-rollover','unsat'),
         ('page-growth','unsat'), ('available-slot','unsat'), ('combined-cap-exhaustion','unsat'),
         ('weakened-separate-source-caps','sat')))
}
BACKENDS = ('auto','z3','libz3')


def model_bytes(name):
    data = files('qualification.monetary').joinpath(name).read_bytes()
    if sha256(data).hexdigest() != MODELS[name][0]:
        raise ValueError(f'enrolled model bytes differ for {name}')
    return data


def query_vector(name, output):
    expected = MODELS[name][1]
    actual = output.strip().splitlines()
    if actual != [answer for _,answer in expected]:
        raise ValueError(f'{name} returned {actual!r}, expected {[answer for _,answer in expected]!r}')
    return [{'query':label,'result':answer} for label,answer in expected]


def library_result(name):
    """Run the C API only in the isolated worker, on content-addressed bundled inputs."""
    path = find_library('z3')
    if not path:
        raise ValueError('cannot find the Z3 shared library')
    lib = ctypes.CDLL(path)
    ptr, string = ctypes.c_void_p, ctypes.c_char_p
    def function(name, result, *arguments):
        call = getattr(lib,name)
        call.argtypes = list(arguments)
        call.restype = result
        return call
    create_config = function('Z3_mk_config',ptr)
    delete_config = function('Z3_del_config',None,ptr)
    create_context = function('Z3_mk_context',ptr,ptr)
    delete_context = function('Z3_del_context',None,ptr)
    evaluate = function('Z3_eval_smtlib2_string',string,ptr,string)
    version = function('Z3_get_full_version',string)
    cfg = create_config()
    try:
        ctx = create_context(cfg)
        try:
            return {'version':version().decode('ascii'), 'output':evaluate(ctx,model_bytes(name)).decode('ascii')}
        finally:
            delete_context(ctx)
    finally:
        delete_config(cfg)


def execute(backend):
    binary = which('z3')
    if backend == 'auto':
        backend = 'z3' if binary else 'libz3'
    if backend not in BACKENDS[1:] or backend == 'z3' and not binary:
        raise ValueError('requested Z3 executable is unavailable')
    versions = set()
    rows = {}
    for name,(checksum,_) in MODELS.items():
        data = model_bytes(name)
        if backend == 'z3':
            version = subprocess.check_output([binary,'-version'],text=True,timeout=10).strip()
            proc = subprocess.run([binary,'-in','-smt2'],input=data,capture_output=True,check=True,timeout=30)
            if proc.stderr.strip():
                raise ValueError('solver reported diagnostics for an enrolled model')
            output = proc.stdout.decode('ascii')
        else:
            worker = subprocess.run([sys.executable,'-m','qualification.monetary_proofs','_lib',name],
                                    capture_output=True,check=True,timeout=30)
            if worker.stderr.strip():
                raise ValueError('Z3 shared library reported diagnostics for an enrolled model')
            record = json.loads(worker.stdout)
            version, output = record['version'], record['output']
        versions.add(version)
        rows[name] = {'sha256':checksum,'checks':query_vector(name,output)}
    if len(versions) != 1:
        raise ValueError('solver build changed during qualification')
    return {'schema':SCHEMA,'solver':{'backend':backend,'version':versions.pop()},'models':rows}


def cold_verify(archive, backend):
    raw = read_bounded(archive,32*1024)
    original = loads(raw)
    if (type(original) is not dict or set(original) != {'schema','solver','models'} or original['schema'] != SCHEMA
            or type(original['solver']) is not dict or set(original['solver']) != {'backend','version'}
            or original['solver']['backend'] not in BACKENDS[1:] or type(original['solver']['version']) is not str
            or not 1 <= len(original['solver']['version']) <= 160):
        raise ValueError('unrecognized monetary proof archive')
    fresh = execute(backend)
    if original['models'] != fresh['models']:
        raise ValueError('archive differs from the freshly solved enrolled models')
    return {'schema':'public.monetary.smt-cold-replay.v1','archive_sha256':sha256(raw).hexdigest(),
            'producer':original['solver'],'verifier':fresh['solver'],'models':fresh['models']}


def main():
    if len(sys.argv) == 3 and sys.argv[1] == '_lib' and sys.argv[2] in MODELS:
        print(json.dumps(library_result(sys.argv[2])))
        return
    cli = ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest='action',required=True)
    create = commands.add_parser('prove')
    create.add_argument('--output',type=Path,help='create a new proof archive at this path')
    verify = commands.add_parser('verify')
    verify.add_argument('archive',type=Path)
    for command in (create,verify):
        command.add_argument('--backend',choices=BACKENDS,default='auto')
    args = cli.parse_args()
    try:
        result = execute(args.backend) if args.action == 'prove' else cold_verify(args.archive,args.backend)
        content = json.dumps(result,sort_keys=True,indent=2)+'\n'
        if args.action == 'prove' and args.output:
            with args.output.open('x',encoding='utf-8') as stream:
                stream.write(content)
        sys.stdout.write(content)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        cli.exit(1, f'monetary proof qualification failed: {error}\n')


if __name__ == '__main__':
    main()
