"""Bounded authenticated checkpoint pages over the adaptive range laboratory.
No native ledger, issuance, wallet keys or claims of physical throughput.
"""
from bisect import bisect_left
from copy import deepcopy
from pathlib import Path
import json, random, struct, sys, tempfile, zlib

if __package__:
    from . import adaptive_ranges as ar
else:
    import adaptive_ranges as ar

POP = 10**14
PAGE_EXCEPTIONS = 512
PAGE_BYTES = 256*1024
need = ar.require


def tree_from_values(lo, hi, ids, values, start, stop):
    if start==stop:return ar.uniform(lo,hi)
    if hi-lo==1:
        need(stop-start==1 and ids[start]==lo,'bad explicit index')
        return ar.uniform(lo,hi,*values[lo])
    mid=(lo+hi)//2;cut=bisect_left(ids,mid,start,stop)
    return ar.join(tree_from_values(lo,mid,ids,values,start,cut),tree_from_values(mid,hi,ids,values,cut,stop))


def exceeds_exception_budget(root):
    # Count only to the local budget; never materialize the full exception list.
    stack=[root];count=0
    while stack:
        node=stack.pop()
        if node.head.uniform is None:
            a,b=ar.split(node);stack.extend((b,a))
        elif node.head.uniform!=(1,0):
            count+=1
            if count>PAGE_EXCEPTIONS:return True
    return False


def pages(root):
    """Emit the largest canonical pages that fit both budgets."""
    if not exceeds_exception_budget(root):
        record = [root.head.wire(), ar.checkpoint(root)]
        if len(ar.encode(record)) <= PAGE_BYTES:
            yield record
            return
    need(root.head.hi - root.head.lo > 1, 'singleton exceeds page byte budget')
    left, right = ar.split(root)
    yield from pages(left)
    yield from pages(right)


def empty_page_bytes(head):
    # The empty list contains its brackets. Fold row lengths and separators separately.
    packet = {
        'version': 1, 'lo': ar.integer(head.lo), 'hi': ar.integer(head.hi),
        'default': ['1', '0'], 'exceptions': [],
    }
    return len(ar.encode([head.wire(), packet]))


def parse_head(w):
    need(type(w) is list and len(w)==5,'malformed page head')
    a,b,total,h,u=w
    need(u is None or type(u) is list and len(u)==2,'malformed uniform page state')
    result=ar.Head(ar.decimal(a),ar.decimal(b),ar.decimal(total),h,None if u is None else tuple(map(ar.decimal,u)))
    ar.valid_head(result);return result


def verify_pages(pin, records):
    """Read one canonical page at a time; fold commitments, not all state nodes."""
    ar.valid_head(pin)
    iterator = iter(records)
    current = next(iterator, None)
    count = max_bytes = 0

    def consume(lo, hi):
        nonlocal current, count, max_bytes
        need(current is not None, 'missing page')
        need(type(current) is list and len(current) == 2, 'bad page record')
        head = parse_head(current[0])
        need(head.lo == lo and head.hi <= hi, 'wrong page order or overlap')
        if head.hi == hi:
            packet = current[1]
            need(type(packet) is dict and type(packet.get('exceptions')) is list,
                 'malformed page checkpoint')
            size = len(ar.encode(current))
            exception_count = len(packet['exceptions'])
            need(size <= PAGE_BYTES, 'page byte budget')
            need(exception_count <= PAGE_EXCEPTIONS, 'page exception budget')
            restored = ar.restore(head, packet)
            need(restored.head == head, 'page root mismatch')
            count += 1
            max_bytes = max(max_bytes, size)
            row_bytes = size - empty_page_bytes(head) - max(0, exception_count - 1)
            current = next(iterator, None)
            return head, exception_count, row_bytes

        need(hi - lo > 1, 'noncanonical leaf subdivision')
        mid = (lo + hi) // 2
        left, left_count, left_bytes = consume(lo, mid)
        right, right_count, right_bytes = consume(mid, hi)
        combined = ar.combine(left, right)
        if combined.uniform is None:
            exception_count = left_count + right_count
            row_bytes = left_bytes + right_bytes
        elif combined.uniform == (1, 0):
            exception_count, row_bytes = 0, 0
        else:
            row = [ar.integer(value) for value in (lo, hi, *combined.uniform)]
            exception_count, row_bytes = 1, len(ar.encode(row))
        combined_bytes = empty_page_bytes(combined) + row_bytes + max(0, exception_count - 1)
        need(exception_count > PAGE_EXCEPTIONS or combined_bytes > PAGE_BYTES,
             'unnecessary noncanonical subdivision')
        return combined, exception_count, row_bytes

    head, exception_count, _ = consume(pin.lo, pin.hi)
    need(current is None and head == pin, 'extra page or wrong trusted root')
    return {'pages': count, 'exceptions': exception_count, 'max_page_bytes': max_bytes,
            'root': head.digest}


def stream(path):
    with path.open('rb') as f:
        while True:
            line=f.readline(PAGE_BYTES+2)
            if not line:break
            need(len(line)<=PAGE_BYTES+1 and line.endswith(b'\n'),'oversized or truncated page')
            value=json.loads(line);need(ar.encode(value)+b'\n'==line,'noncanonical page encoding');yield value



def compressed_stream(path):
    with path.open('rb') as f:
        while True:
            header=f.read(4)
            if not header:break
            need(len(header)==4,'truncated frame length')
            (size,)=struct.unpack('>I',header);need(0<size<=PAGE_BYTES,'compressed frame budget')
            payload=f.read(size);need(len(payload)==size,'truncated frame')
            decoder=zlib.decompressobj()
            try:raw=decoder.decompress(payload,PAGE_BYTES+1)
            except zlib.error as error:raise ValueError('invalid compressed page') from error
            need(len(raw)<=PAGE_BYTES and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,'invalid or oversized decompression')
            row=json.loads(raw);need(ar.encode(row)==raw,'noncanonical compressed page');yield row


def scenario(label,ids,scratch):
    # Real simulated per-ID transfers; all distinct pairs so every nonce/balance diverges.
    need(len(ids)%2==0 and len(set(ids))==len(ids),'fixture not distinct')
    values={}
    for a,b in zip(ids[::2],ids[1::2],strict=True):
        need(values.get(a,(1,0))==(1,0) and values.get(b,(1,0))==(1,0),'fixture overlap')
        values[a]=(0,1);values[b]=(2,0)
    ordered=sorted(values);root=tree_from_values(0,POP,ordered,values,0,len(ordered))
    need(root.head.total==POP and all(ar.get(root,i)==values[i] for i in ordered),'individual state or supply mismatch')
    packet=ar.checkpoint(root);raw=ar.encode(packet)
    # Strong simple storage comparators: exact sorted point records in fixed-width binary, optionally deflated.
    packed=b''.join(struct.pack('>QQQ',i,*values[i]) for i in ordered)
    need({i:(v,n) for i,v,n in struct.iter_unpack('>QQQ',packed)}==values,'binary comparator not lossless')
    zipped=zlib.compress(packed,9);need(zlib.decompress(zipped)==packed,'deflate mismatch')
    path=scratch/(label+'.jsonl')
    with path.open('xb') as f:
        for row in pages(root):f.write(ar.encode(row)+b'\n')
    replay=verify_pages(root.head,stream(path));need(replay['exceptions']==len(packet['exceptions']),'exception total mismatch')
    compressed=scratch/(label+'.zpages')
    with compressed.open('xb') as f:
        for row in stream(path):
            payload=zlib.compress(ar.encode(row),9);need(len(payload)<=PAGE_BYTES,'compressed frame budget')
            f.write(struct.pack('>I',len(payload))+payload)
    need(verify_pages(root.head,compressed_stream(compressed))==replay,'compressed page replay differs')
    over_guard=len(packet['exceptions'])>4096
    if over_guard:ar.refused(lambda:ar.restore(root.head,packet))
    else:need(ar.restore(root.head,packet).head==root.head,'unpaged replay mismatch')
    records=list(stream(path));need(len(records)>1,'missing page split coverage')
    negative=0
    negative+=ar.refused(lambda:verify_pages(root.head,records[:-1]))
    negative+=ar.refused(lambda:verify_pages(root.head,[records[0],*records]))
    negative+=ar.refused(lambda:verify_pages(root.head,list(reversed(records))))
    negative+=ar.refused(lambda:verify_pages(ar.uniform(0,POP).head,records))
    changed=deepcopy(records);idx=next(i for i,r in enumerate(changed) if r[1]['exceptions']);changed[idx][1]['exceptions'][0][2]='99'
    negative+=ar.refused(lambda:verify_pages(root.head,changed))
    bad=scratch/'bad.zpages';bad.write_bytes(compressed.read_bytes()[:-1])
    negative+=ar.refused(lambda:verify_pages(root.head,compressed_stream(bad)))
    bomb=zlib.compress(b'0'*(PAGE_BYTES+1));bad.write_bytes(struct.pack('>I',len(bomb))+bomb)
    negative+=ar.refused(lambda:verify_pages(root.head,compressed_stream(bad)))
    for i in ordered[:16]+ordered[-16:]:need(ar.verify(root.head,i,ar.prove(root,i))==values[i],'membership proof mismatch')
    return {'scenario':label,'logical_population':str(POP),'simulated_transfers':len(ids)//2,'individual_states_checked':len(ids),'unpaged_exceptions':len(packet['exceptions']),'unpaged_guard_refuses':over_guard,'unpaged_json_bytes':len(raw),'packed_point_records_bytes':len(packed),'packed_deflate_bytes':len(zipped),'paged_stream_bytes':path.stat().st_size,'compressed_paged_stream_bytes':compressed.stat().st_size,'negative_controls':negative,'proofs_checked':32,**replay}


def main():
    rng=random.Random(20261204)
    with tempfile.TemporaryDirectory(prefix='sovereign-pages-') as tmp:
        scratch=Path(tmp)
        dense=list(range(8192));rng.shuffle(dense)
        sparse=rng.sample(range(POP),2048)
        rows=[scenario('dense_local',dense,scratch),scenario('scattered',sparse,scratch)]
    report={'schema':'sovereign.bounded-range-pages.v1','status':'PASS_MODEL_ONLY','scope':'Actual SHA-384 state commitments and simulated transfer fixtures; no native consensus, individual authorization or throughput','page_exception_budget':PAGE_EXCEPTIONS,'page_byte_budget':PAGE_BYTES,'results':rows}
    data=json.dumps(report,indent=2,sort_keys=True)+'\n';need(len(data.encode())<=16384,'report budget')
    if len(sys.argv)==3 and sys.argv[1]=='--verify':need(Path(sys.argv[2]).read_bytes()==data.encode(),'report differs');print('PASS_MODEL_ONLY: exact paged state replay')
    elif len(sys.argv)==3 and sys.argv[1]=='--output':
        with Path(sys.argv[2]).open('x',encoding='utf-8') as f:f.write(data)
    elif len(sys.argv)==1:print(data,end='')
    else:raise ValueError('usage: bounded_pages.py [--verify FILE | --output NEWFILE]')

if __name__=='__main__':main()
