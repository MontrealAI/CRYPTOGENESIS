// Read the plain-text streams returned by PDF extraction, grouped by printed folio.
// Inputs are objects keyed by one-based PDF page number. Each value is the full
// extracted page, including running headers and footers, with horizontal spacing.
// Usage: node compare.mjs source.json illustrated-en.json illustrated-fr.json map-source.csv
import fs from 'node:fs'
const [C,E,F] = process.argv.slice(2,5).map(p=>JSON.parse(fs.readFileSync(p,'utf8')))
const squeezed = x => x.replace(/\s+/g,'')
const byCell = (a)=>a.split(/\n\s*\n/).map((p,i)=>{let cs=[];for(let line of p.split('\n')){for(let m of line.matchAll(/\S+(?: \S+)*/g)){let start=m.index;let c=cs.find(x=>Math.abs(x.start-start)<2);if(!c){c={start,s:''};cs.push(c)}c.s+=m[0]}}return cs.sort((a,b)=>a.start-b.start).map(x=>x.s).join('').replace(/\s+/g,'')})
const rows = []
for(let i=1;i<=239;i++){
 let a=squeezed(C[i])
 let p=Object.keys(E).find(p=>squeezed(E[p])===a)
 let order='flow'
 if(!p) {
   if(![73,74,79,80,81,82,105,108,110,111,112,113,114,115].includes(i))throw Error('unmatched '+i)
   p=i+10
   const x=byCell(C[i]).join(''),y=byCell(E[p]).join('')
   if(x!==y||x.length!==a.length||y.length!==squeezed(E[p]).length)throw Error('table difference '+i)
   order='columns'
 }
 if(!F[p]||i>1&&!F[p].endsWith(String(i).padStart(3,'0')))throw Error('French locator '+i)
 rows.push([i,+p,a.length,order,squeezed(F[p]).length])
}
if(new Set(rows.map(r=>r[1])).size!==239)throw Error('duplicate location')
const entries = fs.readFileSync(process.argv[5],'utf8').trim().split(/\r?\n/).slice(1)
if(entries.length!==434)throw Error('map length')
for(let l of entries){
 const [id,group,f,p]=l.split(',')
 if(rows[f-1][1]!==+p||![C[f],E[p],F[p]].every(t=>squeezed(t).includes(id)))throw Error('locator '+id)
}
console.log('Canonical folio,Illustrated page EN and FR,EN nonspace characters matched,EN comparison,FR nonspace characters located')
for(let r of rows)console.log(r.join(','))
