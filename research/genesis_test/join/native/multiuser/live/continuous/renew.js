async function credential(f){
 const key=f.renewal
 if(!rawID(key))throw Error('No witness checkpoint')
 const response=await fetch('/ipfs/'+key,{cache:'no-store',redirect:'error',credentials:'omit'})
 if(!response.ok)throw Error('Missing checkpoint')
 const data=await response.arrayBuffer()
 if(data.byteLength>1048576||await rawCID(data)!==key)throw Error('Checkpoint CID')
 return JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(data))
}
