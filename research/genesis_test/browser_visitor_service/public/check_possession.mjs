// Offline possession proof. Pipe only to the local screen check. No submission.
import fs from 'node:fs'
import {createHash} from 'node:crypto'
import {operate,createRecovery} from './wallet.mjs'
const raw=fs.readFileSync(process.argv[2])
if(createHash('sha256').update(raw).digest('base64')!=='vkNGU4MlQuFbSIw3MRLC0m18SCCkdBJO93Hp6Hkuc48=')throw Error('runtime')
globalThis.self=globalThis
await import('data:text/javascript;base64,'+raw.toString('base64'))
const {chain}=JSON.parse(fs.readFileSync(process.argv[3]))
const secret=createRecovery()
try {
 const id=await operate(secret.slice(),chain,{kind:'identify'})
 const state={chain,height:5,sponsorBalance:9571,sponsorNonce:2,owner:null}
 const proof=await operate(secret,chain,{kind:'visitor_grant',account:id.account,ttlBlocks:12,state})
 process.stdout.write(JSON.stringify(proof))
} finally {secret.fill(0)}
