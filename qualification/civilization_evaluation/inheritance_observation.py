"""Descriptive public-source comparison separate from the preregistered C–D scientific test."""
import ast
from difflib import SequenceMatcher
from pathlib import Path
from .common import digest,file_hash,require


def functions(path):
    body=path.read_bytes();source=body.decode('utf-8');tree=ast.parse(source)
    rows=[]
    for n in ast.walk(tree):
        if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and len(n.body)>1:
            normalized=ast.dump(ast.Module(body=n.body,type_ignores=[]),include_attributes=False)
            rows.append({'name':n.name,'body_ast_sha256':digest(normalized.encode()),'statements':len(n.body),'start':n.lineno})
    return rows,source.splitlines()


def compare(parent,lockfile):
    from .successor import arm_files
    lock,arms=arm_files(lockfile);require(file_hash(parent)==lock['registered_parent_implementation_sha256'],'wrong native-retained parent')
    original,original_lines=functions(parent);ref={r['body_ast_sha256']:r for r in original};result={}
    for name,a in arms.items():
        source_by_name={};found=set()
        for label,p in a['files'].items():
            if (label!='entry' and not label.startswith('companion:')) or p.suffix!='.py':continue
            child,lines=functions(p);identical=[]
            for row in child:
                if row['body_ast_sha256'] in ref:
                    match=ref[row['body_ast_sha256']];identical.append({'candidate_function':row['name'],'parent_function':match['name'],'body_ast_sha256':row['body_ast_sha256']});found.add(match['name'])
            runs=[b for b in SequenceMatcher(None,original_lines,lines,autojunk=False).get_matching_blocks() if b.size>=4]
            source_by_name[label]={'sha256':file_hash(p),'byte_identical_parent_file':file_hash(p)==file_hash(parent),'exact_parent_function_bodies':identical,'four_or_more_consecutive_equal_lines_total':sum(b.size for b in runs),'longest_raw_line_match':max((b.size for b in runs),default=0)}
        result[name]={'assigned_authenticated_parent':name in ('D','E'),'shared_exact_body_count':len(found),'sources':source_by_name}
    return {'schema':'sovereign.civilization.public-source-overlap.v1','parent_sha256':file_hash(parent),'arm_lock_sha256':file_hash(lockfile),'observations':result,'interpretation':'Exact code overlap is a descriptive derivative indicator. Common idioms or independently written similar algorithms can match. An absent match cannot establish absence of learned ideas. The separately recorded builder input/read/retention traces and matched held-out experiment determine the stronger causal claim.'}

if __name__=='__main__':
    from argparse import ArgumentParser
    from .common import save
    p=ArgumentParser();p.add_argument('--parent',type=Path,required=True);p.add_argument('--lock',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();save(a.output,compare(a.parent,a.lock))
