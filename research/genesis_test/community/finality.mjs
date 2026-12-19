// Bundled into the integrity-pinned app. No network, storage or secret inputs.
import { verifyQuorum } from './authority.mjs'
import { digest, transcript } from './wire.mjs'

self.onmessage=({data:{roster,page}})=>{
  try{
    const ids=page.map(({body,certificate})=>{
      verifyQuorum(roster,certificate,3n,transcript('CRYPTOGENESIS/finality/v1',body))
      return digest('block',body)
    })
    self.postMessage(ids)
  }catch{
    self.postMessage(null)
  }
}
