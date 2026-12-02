"""Independently parse retained Python source and compare top-level and qualified declaration names."""
from argparse import ArgumentParser
import ast
import json
from pathlib import Path
from hashlib import sha256
from .upstream_catalogue import PYTHON, SCOPES
from .upstream_discovery import verify


def declarations(data):
    result = {}
    def visit(node, scope):
        if isinstance(node,(ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef)):
            scope = (*scope,node.name)
            result['.'.join(scope)] = sha256(ast.dump(node, include_attributes=False).encode()).hexdigest()
        for child in ast.iter_child_nodes(node):
            visit(child,scope)
    visit(ast.parse(data),())
    return result


def investigate(root, receipt, checkout=None):
    report, bodies = verify(root,receipt,checkout)
    if SCOPES[report['domain']].pattern != PYTHON:
        raise ValueError('independent AST investigation currently supports Python declaration scopes')
    first, second = map(declarations,bodies)
    lexical = report['projection']
    old, new = ({v.split('.')[-1] for v in names} for names in (first,second))
    agreement = (sorted(new-old),sorted(old-new),len(old),len(new)) == (
        lexical['added'],lexical['removed'],lexical['old_count'],lexical['new_count'])
    return {'schema':'public.upstream.investigation.v1','receipt':receipt,'domain':report['domain'],
            'qualified_added':sorted(second.keys()-first.keys()),'qualified_removed':sorted(first.keys()-second.keys()),
            'qualified_ast_modified':sorted(k for k in first.keys() & second.keys() if first[k] != second[k]),
            'declaration_projection_agrees':agreement,'code_executed':False}


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('--state',type=Path,required=True)
    cli.add_argument('--receipt',required=True)
    cli.add_argument('--checkout',type=Path)
    args = cli.parse_args()
    print(json.dumps(investigate(args.state,args.receipt,args.checkout),sort_keys=True))


if __name__ == '__main__':
    main()
