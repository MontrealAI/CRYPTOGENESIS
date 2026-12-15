import {ml_dsa65} from '@noble/post-quantum/ml-dsa.js'
import {slh_dsa_sha2_128f} from '@noble/post-quantum/slh-dsa.js'
const suites = new Map([['ml-dsa-65',ml_dsa65],['slh-dsa-sha2-128f',slh_dsa_sha2_128f]])
const keys = new Map()
const bytes = s => Uint8Array.from(atob(s), x=>x.charCodeAt(0))
const encode = a => btoa(String.fromCharCode(...a))
const opts = s => ({context:new TextEncoder().encode(s)})
globalThis.pq = Object.freeze({
  create(name) {
    const id = crypto.randomUUID()
    keys.set(id,{name,...suites.get(name).keygen()})
    return id
  },
  pub(id){return encode(keys.get(id).publicKey)},
  sign(name,id,msg,ctx) {
    const key=keys.get(id)
    if(key.name!==name) throw Error('Wrong suite')
    return encode(suites.get(name).sign(bytes(msg),key.secretKey,opts(ctx)))
  },
  verify(name,pk,msg,sig,ctx) {
    return suites.get(name).verify(bytes(sig),bytes(msg),bytes(pk),opts(ctx))
  }
})
