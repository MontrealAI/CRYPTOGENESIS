// QR version 5-L, byte mode, mask 0. One 108 + 26 codeword block.
function drawQR(canvas,value){
 const raw=new TextEncoder().encode(value)
 if(raw.length>106)throw Error('QR capacity')
 let bits='0100'+raw.length.toString(2).padStart(8,'0')
 for(const b of raw)bits+=b.toString(2).padStart(8,'0')
 bits+='0000'
 let data=bits.match(/.{8}/g).map(x=>parseInt(x,2))
 for(let pad=0;data.length<108;pad++)data.push(pad%2?17:236)
 function mul(a,b){let z=0;while(b){if(b&1)z^=a;b>>=1;a=a*2^(a&128?285:0)}return z}
 let g=[1],r=1
 for(let i=0;i<26;i++){
   const t=[...g,0]
   g.forEach((x,j)=>t[j+1]^=mul(x,r));g=t;r=mul(r,2)
 }
 const rem=Array(26).fill(0)
 for(const x of data){
   const f=x^rem.shift();rem.push(0)
   for(let j=0;j<26;j++)rem[j]^=mul(g[j+1],f)
 }
 data=data.concat(rem)
 const n=37,m=Array.from({length:n},()=>Array(n).fill(null))
 for(let i=0;i<n;i++)m[i][6]=m[6][i]=!(i%2)
 for(const [x,y] of [[3,3],[33,3],[3,33],[30,30]]){
   const a=x===30?2:4
   for(let i=-a;i<=a;i++)for(let j=-a;j<=a;j++){
     const d=Math.max(Math.abs(i),Math.abs(j))
     if(m[y+i]&&x+j>=0&&x+j<n)m[y+i][x+j]=a===2?d!==1:d!==2&&d!==4
   }
 }
 const fmt=i=>(0x77c4>>i)&1
 for(let i=0;i<15;i++){
   if(i<8)m[i<6?i:i+1][8]=fmt(i)
   else m[8][i===8?7:14-i]=fmt(i)
   if(i<8)m[8][36-i]=fmt(i)
   else m[22+i][8]=fmt(i)
 }
 m[29][8]=1
 let k=0,up=true
 for(let j=36;j>0;j-=2){
   if(j===6)j--
   for(let i=0;i<n;i++)for(let x=j;x>=j-1;x--){
     const y=up?36-i:i
     if(m[y][x]!==null)continue
     m[y][x]=((data[k>>3]>>(7-k%8))&1)^Number((x+y)%2===0);k++
   }
   up=!up
 }
 if(k!==1079)throw Error('layout')
 const ctx=canvas.getContext('2d')
 canvas.height=canvas.width=270
 ctx.fillStyle='white';ctx.fillRect(0,0,270,270);ctx.fillStyle='black'
 m.forEach((row,y)=>row.forEach((b,x)=>{if(b)ctx.fillRect((4+x)*6,(4+y)*6,6,6)}))
 return m
}