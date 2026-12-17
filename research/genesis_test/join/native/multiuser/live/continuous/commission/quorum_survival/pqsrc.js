import {ml_dsa65} from '@noble/post-quantum/ml-dsa.js'
import {slh_dsa_sha2_128f} from '@noble/post-quantum/slh-dsa.js'
const alg={'ml-dsa-65':ml_dsa65,'slh-dsa-sha2-128f':slh_dsa_sha2_128f}
const b=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0)),s=a=>btoa(String.fromCharCode(...a)),keys=new Map(),ctx=v=>({context:new TextEncoder().encode(v)})
window.pq={create(name){const id=crypto.randomUUID();keys.set(id,alg[name].keygen());return id},
pub(id){return s(keys.get(id).publicKey)},
sign(name,id,msg,c){return s(alg[name].sign(b(msg),keys.get(id).secretKey,ctx(c)))},
verify(name,pub,msg,sig,c){return alg[name].verify(b(sig),b(msg),b(pub),ctx(c))}}
