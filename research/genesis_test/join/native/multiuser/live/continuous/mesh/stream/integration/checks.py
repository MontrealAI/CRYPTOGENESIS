"""Adapt #205 checks to a retained prefix and the #200 signed directory."""
def adapt(test, gap):
    pre = """import os
from pathlib import Path
from collections import Counter
OUT = Path(os.environ['JOIN_SPOOL'])/'out'
BEFORE = json.loads((OUT/'feed').read_bytes())['entries']
"""
    test = test.replace('async def main(chrome,mode):',pre+'\nasync def main(chrome,mode):')
    test = test.replace("assert len(first)==4", "assert first[:-3]==BEFORE and len(first)==len(BEFORE)+3")
    test = test.replace("=='#4'", "=='#'+str(len(first))")
    test = test.replace('final[:4]==first and len(final)==7','final[:-3]==first and len(final)==len(first)+3')
    test = test.replace("entry['height']<=4","entry['height']<=len(first)")
    test = test.replace("reads.append(r.status)", "reads.append((r.status,r.url.split('/ipfs/')[1].split('?')[0]))")
    test = test.replace("textContent==='#7'", "textContent==='#%d'").replace(
        """hasAttribute('href')")""", """hasAttribute('href')"%len(final))""")
    test = test.replace("'CATCH-UP',4,7", "'CATCH-UP',len(first),len(final)")
    test = test.replace('    assert reads==[200]*11,reads', """    feed=json.loads((OUT/'feed').read_bytes())
    head=final[-1]['cid']
    m=json.loads((OUT/head).read_bytes())
    required=[head,feed['renewal']]+[k for part in ('seals','receipts','checkpoints') for k in m[part][-3:]]
    observed=Counter(k for status,k in reads if status==200)
    assert len(reads)==sum(observed.values()) and observed in (
        Counter(required),Counter(required+[first[0]['cid']])), (observed,required)
    print('READ-SET',len(required),'required, signed directory prefix reads',observed[first[0]['cid']])""")
    gap = gap.replace('async def trial(browser):', pre+'\nasync def trial(browser):')
    gap = gap.replace('len(first)==3', 'first[:-2]==BEFORE')
    gap = gap.replace("=='#3'", "=='#'+str(len(first))")
    gap = gap.replace("'count=1 height=4 balance=70'","'count=1 height',len(final),'balance=70'")
    gap = gap.replace("    reader=await browser.new_page()", """    await p.wait_for_function("document.querySelector('#balance').textContent==='—' && document.querySelector('#pay').disabled")
    print('PAUSED-BALANCE-HIDDEN')
    reader=await browser.new_page()""")
    return test, gap
