/* Independent byte-oriented P/Q repair reader. Inputs are surviving compressed streams only.
   It neither imports the producer nor reads original files. Verified in Chromium and Node. */
async function recoverTwo(source, streams, packet) {
  const hash = async x => Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', x)), b=>b.toString(16).padStart(2,'0')).join('');
  const need=(ok,msg)=>{if(!ok)throw Error(msg)};
  const bytes = s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
  const data=bytes(packet);
  need(await hash(data)===source.sha,'packet');
  const view=new DataView(data.buffer), u=view.getUint32(0), v=view.getUint32(4);
  need(data.length===8+u+v&&u>=v&&v>0,'bounds');
  const a=data.slice(8,8+u),b=data.slice(8+u);
  // Precomputed powers of two in the standard byte field used for parity.
  const ex=new Uint8Array(510),log=new Uint8Array(256);
  for(let n=1,k=0;k<255;k++){ex[k]=ex[k+255]=n;log[n]=k;n*=2;if(n>=256)n^=0x11d}
  const mul=(x,y)=>x&&y?ex[log[x]+log[y]]:0;
  const lost=[];
  need(Object.keys(streams).every(k=>source.list.some(o=>o.name===k)),'unknown member');
  for(let k=1;k<=source.list.length;k++){
    const row=source.list[k-1], value=streams[row.name];
    if(!value){lost.push(k);continue}
    const s=bytes(value);
    need(await hash(s)===row.zsha&&s.length===row.len,'survivor');
    for(let i=0;i<s.length;i++){a[i]^=s[i];if(i<v)b[i]^=mul(s[i],k)}
  }
  need(lost.length===2,'two erasures required');
  const [left,right]=lost, m=source.list[left-1], n=source.list[right-1],out=[new Uint8Array(m.len),new Uint8Array(n.len)];
  const divisor=ex[255-log[left^right]];
  for(let i=0;i<u;i++){
    const x=i<v?mul(divisor,b[i]^mul(right,a[i])):(i<m.len?a[i]:0);
    const y=x^a[i];
    if(i<m.len)out[0][i]=x;else need(x===0,'padding');
    if(i<n.len)out[1][i]=y;else need(y===0,'padding');
  }
  return Promise.all(out.map(async (z,k)=>{
    const row=[m,n][k];
    need(await hash(z)===row.zsha,'stream');
    const reader=new Blob([z]).stream().pipeThrough(new DecompressionStream('deflate'));
    const raw=new Uint8Array(await new Response(reader).arrayBuffer());
    need(raw.length===row.bytes&&await hash(raw)===row.sha256,'restored member');
    return {name:row.name,bytes:raw,hash:row.sha256}
  }));
}
if(typeof module!=='undefined')module.exports=recoverTwo;
