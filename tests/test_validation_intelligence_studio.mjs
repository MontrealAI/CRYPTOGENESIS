import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import test from 'node:test';
import {reconcile} from '../qualification/validation_intelligence/studio/escrow.mjs';

test('browser verdicts and exact totals match the installed verifier contract', () => {
  const values = ['1', '100000000000000000003', '9'.repeat(78)];
  const cases = [];
  for (const funded of values) {
    const claim = {kind: 'escrow-reconciliation', funded, phase: 'closed'};
    const complete = {effects: [{id: 'service-01', kind: 'payment', amount: funded}], outstanding: '0'};
    cases.push([claim, complete], [claim, {...complete, outstanding: '1'}],
               [claim, {...complete, effects: complete.effects.concat(complete.effects)}],
               [claim, {...complete, effects: [{id: 'service-01', kind: 'payment', amount: '01'}]}],
               [{...claim, phase: 'open'}, complete]);
  }
  const python = spawnSync('python3', ['-c', `
import json, sys
from qualification.validation_intelligence.engine import evaluate
print(json.dumps([evaluate({'version': 1, 'id': 'case', 'purpose': 'Browser parity check.', 'claim': claim}, data)
                  for claim, data in json.load(sys.stdin)]))
`], {input: JSON.stringify(cases), encoding: 'utf8'});
  assert.equal(python.status, 0, python.stderr);
  const oracle = JSON.parse(python.stdout);
  cases.forEach(([claim, data], index) => {
    const browser = reconcile(claim, data);
    const exact = oracle[index];
    assert.equal(browser.status, exact.status);
    assert.equal(browser.reason, exact.reason);
    if (browser.accounted !== undefined) assert.equal(browser.accounted, exact.observation.accounted);
  });
});
