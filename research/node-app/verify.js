// Exact historical TEST example only. Content and accounting checks are independent
// of a server. Native signature verification lives in the separate lab replay.
async function verifySample(onProgress, file) {
  'use strict'
  const expected = /*ANCHORS*/
  const sample = '/*SAMPLE*/'
  const size = 7246153
  const require = ok => { if (!ok) throw new Error('Unexpected TEST history') }
  const encode = new TextEncoder()
  const same = (a,b) => JSON.stringify(a) === JSON.stringify(b)
  const hash = async data => new Uint8Array(await crypto.subtle.digest('SHA-256', data))
  const hex = bytes => Array.from(bytes, n => n.toString(16).padStart(2,'0')).join('')
  const digest = obj => hash(encode.encode(JSON.stringify(obj)))
  async function cid(obj) {
    const alphabet = 'abcdefghijklmnopqrstuvwxyz234567'
    let output = 'b', bits = 0, value = 0
    for (const byte of [1,85,18,32,...await digest(obj)]) {
      value = (value << 8) | byte
      bits += 8
      while (bits >= 5) {
        bits -= 5
        output += alphabet[(value >>> bits) & 31]
      }
    }
    return output + (bits ? alphabet[(value << (5-bits)) & 31] : '')
  }
  require(file ? file.size === size : sample.length > 0)
  const bytes = file ? await file.arrayBuffer() : encode.encode(sample)
  // Bound and authenticate the canonical ASCII encoding before parsing anything.
  require(bytes.byteLength === size &&
    hex(await hash(bytes)) === 'b5bafddc1812515c82c1ea62560b8e3aed0c840b972b57a89437dd860ae6e391')
  const {pins, target, rows, profile} = JSON.parse(new TextDecoder().decode(bytes))
  const {ledger, links} = expected
  const network = ledger.chain
  require(pins.chain === network && profile.chain === network && target.chain === network &&
    pins.pin === profile.pin && pins.cid === ledger.first && pins.cid === target.first &&
    target.schema === 'node-native-target-1' && rows.length === 11 && target.height === 11)
  const profileId = await cid(profile)
  const manifests = {checkpoints:[], profile:profileId, receipts:[], schema:'join-native-history-1', seals:[]}
  const accounts = new Map(Object.entries(profile.genesis.accounts).map(([k,v]) => [k,[v.balance,0]]))
  const roster = new Set(Object.keys(profile.genesis.validators))
  let previous = null, parent
  const receipts = [], seen = new Set()
  for (const [i, row] of rows.entries()) {
    const height = i + 1, event = ledger.events[i], link = links[i]
    const {seals:s, checkpoints:cp, receipts:packets} = row
    const {body:block, certificate} = s.native_block
    const statement = cp.statement
    require(block.height === height && height === statement.height && height === link.height &&
      height === event.height && block.chain_id === network && statement.chain_id === network &&
      block.state_root === statement.state_root && s.anchor.parent === block.parent_hash &&
      (!i || parent === block.parent_hash) && Object.keys(cp.approvals).length === 2)
    parent = statement.block_id
    for (const group of [s.prevotes.signatures, s.precommits.signatures, certificate]) {
      const voters = Object.keys(group).sort()
      require(roster.size === 4 && voters.length === 3 && voters.every(v => roster.has(v)) &&
        same(voters, event.votes))
    }
    require(s.proposal.round === event.round && s.proposal.validator === event.proposer)
    require(packets.length === 1 && block.transactions.length === 1)
    const {packet} = packets[0]
    const tx = hex(await digest(block.transactions[0]))
    require(!seen.has(tx) && tx === event.tx && tx === link.transaction && tx === packet.id &&
      packet.schema === 'cryptogenesis.wallet.browser-settlement.v1' &&
      same(packet.blocks,[block]) && same(packet.checkpoint,cp) && same(packets[0].certificate,certificate))
    seen.add(tx)
    const {actor, nonce, kind, payload:p, chain_id:chain} = block.transactions[0].body
    require(kind === event.kind && chain === network)
    let description
    if (height === 1) {
      require(kind === 'advance_profile' && p.stage === 'compute')
      description = {en:'The TEST profile advanced to Compute.', fr:'Le profil TEST est passé à l’étape de calcul.'}
    } else if (height === 10) {
      require(kind === 'replace_validator' && p.incoming === 'seat-e' && p.outgoing === 'seat-d' &&
        roster.delete(p.outgoing))
      roster.add(p.incoming)
      description = {en:'A validator was replaced.', fr:'Un validateur a été remplacé.'}
    } else {
      const payer = accounts.get(actor)
      require(payer && nonce === payer[1] && payer[0] >= p.amount + p.fee)
      if (height <= 4) {
        require(kind === 'sponsor_account' && actor === 'sponsor' && !accounts.has(p.account) &&
          p.amount === 100 && p.fee === 14)
        accounts.set(p.account,[p.amount,0])
        description = {en:'A new account received 100 TEST. Fee paid by the sponsor: 14 TEST.',
          fr:'Un nouveau compte a reçu 100 TEST. Le parrain a payé 14 TEST de frais.'}
      } else {
        require(kind === 'transfer' && p.amount === height && p.fee === 9 && p.to === 'bob')
        accounts.get(p.to)[0] += p.amount
        description = {en:`Bob received ${p.amount} TEST. The sender paid a 9 TEST fee.`,
          fr:`Bob a reçu ${p.amount} TEST. L’expéditeur a payé 9 TEST de frais.`}
      }
      payer[0] -= p.amount + p.fee
      payer[1]++
      accounts.get('fees')[0] += p.fee
    }
    require([...accounts.values()].reduce((a,v) => a + v[0],0) === 10000)
    const [checkpoints,receipt,seals] = await Promise.all([cp,packets,s].map(cid))
    manifests.checkpoints.push(checkpoints)
    manifests.receipts.push(receipt)
    manifests.seals.push(seals)
    const manifest = await cid(manifests)
    previous = await cid({checkpoints,height,previous,profile:profileId,receipts:receipt,
                          schema:'node-native-chunk-1',seals})
    require(manifest === link.manifest && (i || manifest === pins.cid) &&
      previous === event.chunk && receipt === event.receipt)
    receipts.push({height,tx,receipt,description})
    onProgress(height,rows.length)
  }
  require(previous === target.root && parent === target.tip && same(accounts.get('bob'),ledger.recipient) &&
    accounts.get('fees')[0] === ledger.fees && ledger.current_balance === null)
  return {height:11, network, root:previous, receipts}
}
