"""Drive the retained reader two ways and require the same signed 256+ block chain."""
import sys,asyncio,json,tempfile,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'survive'))
from history_test import test,build


async def main(folder,out):
    index=json.loads((folder/'index.json').read_text())
    if len(index)<256:
        raise ValueError('Short input')
    with tempfile.TemporaryDirectory() as tmp:
        files=build(tmp)
        bundle=hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()
        async def verify(name):
            record=await test(folder,Path(tmp),name)
            for step in ('extended','cold'):
                assert record[step]['height']==len(index)
                assert record[step]['found']['id']==index[4]['id']
            record['bundle']=bundle
            (out/(name+'-history.json')).write_text(json.dumps(record,indent=2)+'\n')
            return record
        a,b=await asyncio.gather(*(verify(name) for name in ['chromium','webkit']))
        assert all(a['cold'][k]==b['cold'][k] for k in ['height','tip','head','balance','nonce','found'])


if __name__=='__main__':
    asyncio.run(main(Path(sys.argv[1]),Path(sys.argv[2])))
