// Exercise the exact browser pump under a deterministic burst. No native votes.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const install = eval('(' + fs.readFileSync(__dirname + '/round.js', 'utf8') + ')')
let socket
global.WebSocket = class {
  constructor() {
    socket = this
    this.readyState = 1
    this.bufferedAmount = 0
    queueMicrotask(() => this.onopen())
  }
  close() { this.readyState = 3 }
  send() { throw Error('unexpected send') }
}
global.window = global
async function main() {
  window.probe = async (op, batch) => {
    assert.equal(op, 'step')
    assert.deepEqual(batch, [99, 100, 101])
    return {seal:'synthetic'}
  }
  await install('local')
  for (let i = 0; i < 102; i++) socket.onmessage({data:String(i % 3) + JSON.stringify(i)})
  const result = await window.runRound()
  assert.equal(result.replaced, 99)
  assert.equal(result.received, 3)
  await window.stopRound()
  await install('local')
  for (let i = 0; i < 3; i++) socket.onmessage({data:String(i) + 'x'.repeat(3 * 1024 * 1024)})
  await assert.rejects(window.runRound(), /over budget/)
  await window.stopRound()
  console.log('PASS 99 superseded snapshots, 3 current, aggregate overflow refused')
}
main().catch(e => { console.error(e); process.exitCode = 1 })
