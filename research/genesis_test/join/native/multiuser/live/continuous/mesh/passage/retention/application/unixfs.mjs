// Single-level UnixFS files with raw leaves and sorted directory links.
import { CID } from 'multiformats/cid'
import { sha256 } from 'multiformats/hashes/sha2'
import * as pb from '@ipld/dag-pb'
import * as cbor from '@ipld/dag-cbor'
import { need } from '../archive.mjs'

export const chunk = 262144
export function uint(n) {
  const a = []
  while (n >= 128) { a.push(128 | (n & 127)); n = Math.floor(n / 128) }
  return [...a,n]
}
export async function pack(files) {
  const blocks = new Map(), tree = new Map(), entries = []
  async function add(code, bytes, children = 0) {
    const id = CID.createV1(code, await sha256.digest(bytes))
    blocks.set(String(id), Buffer.from(bytes))
    return { Hash:id, Tsize:bytes.length + children }
  }
  function parent(Data, Links) {
    return add(pb.code, pb.encode(pb.prepare({Data:Uint8Array.from(Data), Links})),
      Links.reduce((s,x)=>s+x.Tsize,0))
  }
  for (const name of [...files.keys()].sort()) {
    need(/^[A-Za-z0-9_][A-Za-z0-9_.-]*(\/[A-Za-z0-9_][A-Za-z0-9_.-]*)*$/.test(name),'Path')
    let dir = tree
    const parts = name.split('/'), leaf = parts.pop()
    for (const part of parts) {
      if (!dir.has(part)) dir.set(part,new Map())
      dir = dir.get(part)
    }
    const data = files.get(name), links = []
    need(data.length > 0,'Empty asset')
    for (let i=0;i<data.length;i+=chunk)
      links.push({Name:'',...await add(85,data.subarray(i,i+chunk))})
    entries.push([name,data.length,links.map(l=>String(l.Hash))])
    const file = links.length===1 ? links[0] : await parent(
      [8,2,24,...uint(data.length),...links.flatMap(l=>[32,...uint(l.Tsize)])], links)
    dir.set(leaf,file)
  }
  async function directory(dir) {
    const links = []
    for (const [Name,v] of dir)
      links.push({...await (v instanceof Map ? directory(v) : v),Name})
    return parent([8,1],links)
  }
  const root = (await directory(tree)).Hash
  return {root:String(root), entries, blocks}
}
export function car({root,blocks}) {
  const header = cbor.encode({roots:[CID.parse(root)],version:1})
  const out = [Buffer.from(uint(header.length)),header]
  for (const [name,b] of blocks) {
    const cid = CID.parse(name).bytes
    out.push(Buffer.from(uint(cid.length+b.length)),cid,b)
  }
  return Buffer.concat(out)
}
