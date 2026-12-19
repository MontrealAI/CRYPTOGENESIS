// Closed, disposable browser experiment. Never accepts native SOVEREIGN packets.
function ledger() {
  const scope='browser-genesis-isolated-test-1'
  const bytes=x=>new TextEncoder().encode(JSON.stringify(x))
  const hex=b=>Array.from(new Uint8Array(b),x=>x.toString(16).padStart(2,'0')).join('')
  const need=x=>{if(!x) throw Error('Invalid TEST evidence')}
  const raw=(x,n)=>{
    need(typeof x==='string' && x.length===2*n && /^[0-9a-f]+$/.test(x))
    return Uint8Array.from(x.match(/../g),s=>parseInt(s,16))
  }
  const hash=async x=>hex(await crypto.subtle.digest('SHA-256',bytes(x)))
  const check=async (key,kind,data,sig)=>{
    const k=await crypto.subtle.importKey('raw',raw(key,32),'Ed25519',false,['verify'])
    need(await crypto.subtle.verify('Ed25519',k,raw(sig,64),bytes([scope,kind,data])))
  }
  async function identity(){
    const pair=await crypto.subtle.generateKey('Ed25519',false,['sign','verify'])
    return {key:hex(await crypto.subtle.exportKey('raw',pair.publicKey)),
      sign:async(kind,data)=>hex(await crypto.subtle.sign('Ed25519',pair.privateKey,bytes([scope,kind,data])))}
  }
  function tuple(x,n){ need(Array.isArray(x)&&x.length===n);return x }
  async function initial(genesis,pin){
    const [version,wallets,voters]=tuple(genesis,3)
    need(version===scope && await hash(genesis)===pin)
    const keys=[...tuple(wallets,2),...tuple(voters,4)]
    need(new Set(keys).size===6)
    keys.forEach(k=>raw(k,32))
    return {wallets,voters,pin,tip:pin,height:0,balance:[100,0],nonces:[0,0]}
  }
  async function execute(s,payment){
    const [tx,sig]=tuple(payment,2)
    const [pin,prev,height,from,to,amount,nonce]=tuple(tx,7)
    need(s.height<32 && pin===s.pin && prev===s.tip && height===s.height+1)
    need((from===0||from===1)&&to===1-from&&nonce===s.nonces[from]+1)
    need(Number.isSafeInteger(amount)&&amount>0&&amount<=s.balance[from])
    await check(s.wallets[from],'payment',tx,sig)
    const balance=s.balance.slice(),nonces=s.nonces.slice()
    balance[from]-=amount
    balance[to]+=amount
    nonces[from]++
    const tip=await hash([scope,'block',payment,balance,nonces])
    return {...s,height,tip,balance,nonces}
  }
  async function replay(proof,pin){
    const [g,blocks]=tuple(proof,2)
    need(Array.isArray(blocks)&&blocks.length<=32)
    let s=await initial(g,pin)
    for(const block of blocks){
      const [payment,votes]=tuple(block,2)
      s=await execute(s,payment)
      const used=new Set()
      need(Array.isArray(votes)&&votes.length>=3&&votes.length<=4)
      for(const vote of votes){
        const [key,sig]=tuple(vote,2)
        need(s.voters.includes(key)&&!used.has(key))
        used.add(key)
        await check(key,'vote',s.tip,sig)
      }
    }
    return s
  }
  return {scope,identity,hash,replay,execute,need}
}
