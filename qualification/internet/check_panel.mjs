// Offline smoke test of the embedded report logic. No browser layout assertions.
import {readFileSync} from 'node:fs'
import {runInNewContext} from 'node:vm'
import assert from 'node:assert/strict'

const code = readFileSync(new URL('./panel.html', import.meta.url), 'utf8').split('<script>')[1].split('</script>')[0]
for (const mode of ['verified', 'expired', 'hold']) {
  const state = {}, lines = []
  const document = {
    querySelector: selector => selector === 'h2' ? state : {append: (...items) => lines.push(...items)},
    createElement: () => ({})
  }
  const report = {
    status: mode === 'hold' ? 'hold' : 'verified', chain: 'a'.repeat(193), failures: [], routes: [],
    verified: mode === 'hold' ? null : {height: 2, witnessed: 1, valid_until: mode === 'expired' ? 1 : 4102444800}
  }
  runInNewContext(code.replace('REPORT_DATA', Buffer.from(JSON.stringify(report)).toString('hex')),
    {document, setInterval: () => {}})
  assert.equal(state.textContent.startsWith('Verified'), mode === 'verified')
  assert.equal(lines.length, 14)
  assert.equal(lines[11].textContent, report.chain)
}
