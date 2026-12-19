    if(data[0]==='unlock'){
      if(globalThis.walletSeeds||guard)throw Error('Already open')
      const [_,secret,chain]=data
      const enc=new TextEncoder()
      const material=await crypto.subtle.importKey('raw',secret,'HKDF',false,['deriveBits'])
      secret.fill(0)
      globalThis.walletSeeds=new Map()
      for(const [name,n] of [['ml-dsa-65',32],['slh-dsa-sha2-128f',48]]){
        const bytes=await crypto.subtle.deriveBits({name:'HKDF',hash:'SHA-256',salt:enc.encode(chain),info:enc.encode('JOIN-1 / valueless TEST / wallet 1 / '+name)},material,n*8)
        walletSeeds.set(name,new Uint8Array(bytes))
      }
      postMessage({result:true})
      return
    }

