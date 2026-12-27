// Exercise both languages and state transitions with a small DOM double.
// Real HTTP authorization and STOP durability are covered in test_preview.py.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const html = readFileSync('index.html', 'utf8');
const source = readFileSync('app.js', 'utf8');
for (const network of ['community-00001', 'constitutional-v333']) {
  const elements = {};
  for (const match of html.matchAll(/<[^>]+id="([^"]+)"[^>]*>/g)) {
    elements[match[1]] = {disabled: match[0].includes('disabled'), textContent: ''};
  }
  const document = {documentElement: {}, getElementById: id => elements[id]};
  let stopped = false;
  const fetch = async (url, options) => {
    assert.equal(options.redirect, 'error');
    if (url === '/stop') {
      assert.equal(options.headers.Authorization, 'Bearer local-fixture');
      stopped = true;
      return {ok: true};
    }
    assert.equal(url, '/status');
    return {ok: true, json: async () => ({network, status: 'LOCKED', preview: true, stop_requested: stopped})};
  };
  const load = async () => {
    vm.runInNewContext(source, {document, URLSearchParams, location: {search: '?lang=fr'}, fetch, setInterval() {}});
    await new Promise(resolve => setImmediate(resolve));
  };
  await load();
  assert.equal(document.documentElement.lang, 'fr');
  assert.equal(elements.status.textContent, 'Aperçu verrouillé');
  assert.equal(elements.launch.disabled && elements.recover.disabled, true);
  assert.equal(elements.stop.disabled, false);
  assert.equal(elements['token-path'].textContent, 'runtime/' + network + '/operator');
  elements.lang.onclick();
  assert.equal(elements.status.textContent, 'Locked preview');
  elements.auth.value = 'local-fixture';
  await elements.stop.onclick();
  assert.equal(elements.auth.value, '');
  assert.equal(elements.persisted.textContent, 'Local STOP recorded');
  await load();
  assert.equal(elements.persisted.textContent, 'Arrêt local enregistré');
  assert.equal(elements.stop.disabled, true);
  console.log(network, 'PASS · FR / EN · local STOP · reload');
}
