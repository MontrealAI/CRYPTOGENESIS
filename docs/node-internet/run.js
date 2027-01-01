const fs=require('node:fs'),path=require('node:path'),os=require('node:os')
const {parseArgs}=require('node:util')
const {randomUUID}=require('node:crypto')
const {values:a}=parseArgs({options:{home:{type:'string'},receipt:{type:'string'},mirror:{type:'string',multiple:true},
 ipfs:{type:'string',multiple:true},only:{type:'boolean'},watch:{type:'boolean'},restore:{type:'string'},
 export:{type:'string'},help:{type:'boolean'}}})
function read(file,size){
 const fd=fs.openSync(file,fs.constants.O_RDONLY|(fs.constants.O_NOFOLLOW||0)|(fs.constants.O_NONBLOCK||0))
 try{const s=fs.fstatSync(fd);accept(s.isFile()&&s.size===size)
 const b=Buffer.alloc(size);let i=0
 while(i<size){let n=fs.readSync(fd,b,i,size-i,i);accept(n);i+=n}
 return b}finally{fs.closeSync(fd)}
}
function write(file,data){
 const tmp=file+'.'+randomUUID()+'.tmp'
 fs.writeFileSync(tmp,data,{flag:'wx',mode:0o600,flush:true})
 try{
  fs.renameSync(tmp,file)
  if(process.platform!=='win32'){const f=fs.openSync(path.dirname(file),'r');try{fs.fsyncSync(f)}finally{fs.closeSync(f)}}
 }finally{fs.rmSync(tmp,{force:true})}
}
function privateDir(d){
 fs.mkdirSync(d,{mode:0o700,recursive:true})
 const s=fs.lstatSync(d)
 accept(s.isDirectory()&&!s.isSymbolicLink())
 if(process.getuid)accept(s.uid===process.getuid()&&!(s.mode&0o077))
}
function external(s,kind,i){
 const u=new URL(s)
 accept(u.protocol==='https:'&&!u.username&&!u.password&&!u.hash&&!u.search&&u.pathname.endsWith('/'))
 return {url:u.href,tag:kind+'-'+i,kind}
}
async function main(){
 if(a.help)return console.log('node Internet.cjs [--home PRIVATE] [--mirror https://YOUR-HOST/records/] [--ipfs https://YOUR-HOST/ipfs/] [--only] [--receipt ID] [--restore TEST-Y-H15.zip] [--export NEW-DIR] [--watch]')
 accept(!a.receipt||/^[a-f0-9]{64}$/.test(a.receipt))
 accept(!a.watch||(!a.export&&!a.restore))
 const home=path.resolve(a.home||path.join(os.homedir(),'.omega-public-h15'))
 privateDir(home)
 const file=h=>path.join(home,h+'.bin')
 const store={read:(h,n)=>fs.existsSync(file(h))?read(file(h),n):null,write:(h,b)=>write(file(h),b)}
 const sources=[...(a.mirror||[]).map((x,i)=>external(x,'records',i)),...(a.ipfs||[]).map((x,i)=>external(x,'ipfs',i)),...(a.only?[]:defaultSites)]
 let retry=5
 do{
  let last={}
  const options={sources,store,signal:AbortSignal.timeout(125000),progress:p=>{last=p},
   offline:a.restore?read(path.resolve(a.restore),pin.bytes):null,
   verified:async(bytes,v,s)=>{
    if(s.readOnly)throw Error()
    const archive=path.join(home,'TEST-Y-H15.zip')
    let same=false
    try{same=await sum(read(archive,pin.bytes))===pin.sha256}catch{}
    if(!same)write(archive,bytes)
    if(a.export){
     const d=path.resolve(a.export);fs.mkdirSync(d,{mode:0o700})
     for(const [name,at,n,h] of pin.files)write(path.join(d,name),bytes.slice(at,at+n))
     write(path.join(d,'TEST-Y-H15.zip'),bytes)
     write(path.join(d,'raw-cids.json'),Buffer.from(JSON.stringify(Object.fromEntries(pin.files.map(([n,,,h])=>[n,cid(h)])))))
    }
   }}
  try{
   const r=await synchronize(options)
   if(a.receipt){
    r.receipts=r.receipts.filter(x=>x.id===a.receipt)
    r.status=r.receipts.length?'TRANSFER_IN_PREFIX':'UNRESOLVED'
   }
   r.retryPayment=false
   write(path.join(home,'verified.json'),Buffer.from(JSON.stringify({...r,receipts:[],status:'VERIFIED_PREFIX'})))
   console.log(JSON.stringify(r))
   process.exitCode=r.status==='UNRESOLVED'?4:0;retry=5
   if(!a.watch)return
   await new Promise(done=>setTimeout(done,300000))
  }catch{
   console.log(JSON.stringify({status:'HOLD',freshness:'UNKNOWN',retryPayment:false,permissions:[],transport:last}))
   process.exitCode=2
   if(!a.watch)return
   await new Promise(done=>setTimeout(done,1000*retry));retry=Math.min(300,retry*2)
  }
 }while(a.watch)
}
main().catch(()=>{console.log(JSON.stringify({status:'SETUP_ERROR',permissions:[],retryPayment:false}));process.exitCode=3})
