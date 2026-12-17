// Private topology arithmetic. This never contacts a host or approves a deployment.
// Each path is an AND of required hosts, alternative paths are ORs. Include
// ingress, shared storage, discovery and any host needed to keep the route alive.
const roles = ['entry', 'discovery', 'direct', 'relay', 'admission']
const domains = ['host', 'operator', 'power', 'network']
const validId = id => typeof id === 'string' && /^[A-Za-z0-9_-]{1,48}$/.test(id)
function check(ok) { if (!ok) throw Error('Invalid placement / Affectation non valide') }
function unique(xs) {
  check(Array.isArray(xs) && xs.every(validId) && new Set(xs).size === xs.length)
  return xs
}

export function assess(plan) {
  const {hosts, paths, votingSets, profile} = plan
  check(['linked1','scenario'].includes(profile) && Array.isArray(hosts) && hosts.length)
  const ids = unique(hosts.map(h=>h.host))
  for (const h of hosts) {
    check(domains.every(d=>validId(h[d])) && typeof h.fullMirror === 'boolean')
    unique(h.seats)
    check(!h.fullMirror || !h.seats.length)
  }
  const seats = unique(hosts.flatMap(h=>h.seats))
  // Never infer a different quorum rule from spare hosts. The linked1 publisher
  // checks one exact certificate. Other voting sets are planning inputs only.
  if (profile === 'linked1') {
    check(JSON.stringify(votingSets) === '[["seat-a","seat-b","seat-c"]]')
    check(seats.every(s=>votingSets[0].includes(s)))
  }
  check(Array.isArray(votingSets) && votingSets.length)
  for (const set of votingSets) check(unique(set).length)
  check(Object.keys(paths).sort().join() === [...roles].sort().join())
  for (const role of roles) {
    check(Array.isArray(paths[role]))
    for (const path of paths[role]) {
      check(unique(path).length && path.every(id=>ids.includes(id)))
      if (role === 'direct' || role === 'relay') {
        check(hosts.find(h=>h.host===path.at(-1)).fullMirror)
      }
    }
  }
  const trials=[]
  for (const domain of domains) {
    for (const value of new Set(hosts.map(h=>h[domain]))) {
      const up=hosts.filter(h=>h[domain]!==value)
      const live=new Set(up.map(h=>h.host))
      const votes=new Set(up.flatMap(h=>h.seats))
      const quorum=votingSets.some(set=>set.every(s=>votes.has(s)))
      const missing=roles.filter(role=>!paths[role].some(path=>path.every(id=>live.has(id))))
      const copies=up.filter(h=>h.fullMirror).length
      trials.push({domain,value,copies,quorum,missing,
        covered:!!copies && quorum && missing.length===0})
    }
  }
  return {profile,hosts:ids.length,distinctAdministrators:new Set(hosts.map(h=>h.operator)).size,
    minimumCopies:Math.min(...trials.map(t=>t.copies)),
    uncovered:trials.filter(t=>!t.covered),trials,
    modelCovered:trials.every(t=>t.covered),fieldVerified:false,publicWrites:false}
}
