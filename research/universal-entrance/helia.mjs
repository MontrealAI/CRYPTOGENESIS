// Pass the existing retention installation's CID class and an isolated
// Helia Light instance with no brokers, public routing or automatic GC.
import {check,cid} from './core.mjs'
export function heliaStore(node,CID,reserve) {
  return {
    async read(key,max) {
      const b=new Uint8Array(max)
      let n=0
      for await (const part of node.blockstore.get(CID.parse(key),{offline:true})) {
        b.set(part,n)
        n+=part.length
      }
      return b.slice(0,n)
    },
    async put(key,b) {
      check(cid(b)===key,'block')
      const id=CID.parse(key)
      if (await node.blockstore.has(id,{offline:true})) {
        const existing=await this.read(key,b.length)
        if (cid(existing)===key) return
      }
      check(await reserve(key,b.length)===true,'storage quota')
      await node.blockstore.put(id,b)
    }
  }
}

// Mount only on an explicitly approved, signer-free block origin. No listener
// is created. Edge must enforce connection, rate and total wire-byte budgets.
export function rawHandler(read) {
  return async (req,res)=>{
    const match=/^\/ipfs\/(bafkrei[a-z2-7]{52})\?format=raw$/.exec(req.url)
    if (req.method==='GET' && match) {
      try {
        const b=await read(match[1])
        res.writeHead(200,{'Content-Type':'application/vnd.ipld.raw',
          'Access-Control-Allow-Origin':'*','X-Content-Type-Options':'nosniff',
          'Content-Length':b.length,'Cache-Control':'no-store'})
        res.end(b)
        return
      } catch { /* no details about local storage */ }
    }
    res.writeHead(404)
    res.end()
  }
}
