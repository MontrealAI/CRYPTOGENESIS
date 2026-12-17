import {readFile} from 'node:fs/promises'
import {createHash} from 'node:crypto'
import {cid,check} from '../core.mjs'
import {introductions,root,history} from './introduce.mjs'
function qrCheck(value){
 const m=drawQR({getContext:()=>({fillRect(){}})},value)
 let bits=''
 for(let pair=0;pair<18;pair++){
  const col=36-pair*2-(pair>=15?1:0)
  for(let j=0;j<37;j++){
   const y=pair%2?j:36-j
   for(let x=col;x>=col-1;x--){
    if(x===6||y===6||x<=8&&y<=8||x>=29&&y<=8||x<=8&&y>=29||Math.abs(x-30)<=2&&Math.abs(y-30)<=2)continue
    bits+=m[y][x]^Number((x+y)%2===0)
   }
  }
 }
 if(bits.length!==1079||bits.slice(0,4)!=='0100')throw Error('structure')
 const n=parseInt(bits.slice(4,12),2)
 if(bits.slice(12,12+8*n).match(/.{8}/g).map(v=>String.fromCharCode(parseInt(v,2))).join('')!==value)throw Error('payload')
 const words=bits.slice(0,1072).match(/.{8}/g).map(x=>parseInt(x,2))
 for(let i=0;i<26;i++){
  let s=0
  for(let b of words){for(let t=0;t<i;t++)s=s<128?s*2:s*2^285;s^=b}
  if(s)throw Error('parity')
 }
 return true
}
for(const [name,value] of [
 ['SOVEREIGN-Introduction-TEST.html','SHA256:c9ae5f3effd5baa643b7814b29f82e2727176bb7f73a3453174f348304cc59d7'],
 ['SOVEREIGN-Portable-TEST.html','SOV-TEST/1 '+history]
]){
 const html=await readFile(new URL(name,import.meta.url),'utf8')
 for(const tag of ['style','script']){
   const source=html.split('<'+tag+'>')[1].split('</'+tag+'>')[0]
   const digest=createHash('sha256').update(source).digest('base64')
   check(html.includes(tag+"-src 'sha256-"+digest+"'"),'CSP mismatch')
   if(tag==='script'){
     const code=source.slice(source.indexOf('function drawQR(')).split('return m\n}')[0]+'return m\n}'
     check(code===drawQR.toString(),'QR code changed')
     qrCheck(value)
   }
 }
}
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
const origins=['https://192.0.2.1','https://[2001:db8::1]']
const data=new TextEncoder().encode(JSON.stringify({version:1,history,root,from:10,until:20,origins}))
const policy={pin:cid(data),allowed:origins}
check(introductions(data,policy,10).length===2,'address forms')
for(const f of [()=>introductions(data,policy,20),()=>introductions(data,{...policy,allowed:[]},12),
 ()=>introductions(data.slice(1),policy,11)]){
 let refused=false
 try{f()}catch{refused=true}
 check(refused,'accepted invalid introduction')
}
console.log('CSP, QR and documentation-only route checks passed')
