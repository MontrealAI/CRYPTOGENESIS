'use strict';
const assert = require('node:assert/strict');
const { test } = require('node:test');
const { createHash } = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const html = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
const style = html.match(/<style>([\s\S]*?)<\/style>/)[1];
test('single-file UI has exact script and style allowlist and forbids all network connections', () => {
  for (const [kind, contents] of [['script', script], ['style', style]]) {
    const pin = createHash('sha256').update(contents).digest('base64');
    assert.ok(html.includes(kind + "-src 'sha256-" + pin + "'"));
  }
  for (const directive of ["default-src 'none'", "connect-src 'none'", "base-uri 'none'", "form-action 'none'", "object-src 'none'"]) assert.ok(html.includes(directive));
  assert.doesNotMatch(html, /<(?:script|link|iframe|img|audio|video)\b[^>]*(?:src|href)\s*=/i);
  assert.doesNotMatch(script, /\b(fetch|WebSocket|XMLHttpRequest|EventSource|sendBeacon|localStorage|sessionStorage|indexedDB|serviceWorker)\b/);
  assert.match(script, /crypto\.subtle\.digest\('SHA-256', bytes\)/);
});
test('live gates cannot be satisfied by a local match', () => {
  assert.equal((html.match(/class="pill" data-t="unverified"/g) || []).length, 5);
  assert.match(script, /byId\('artifactPill'\)\.textContent = state === 'matched'/);
  assert.match(html, /id="launch" type="button" disabled/);
  assert.match(html, /id="stop" type="button" disabled/);
  assert.match(html, /No deployment authority is present/);
  assert.match(html, /Aucune autorité de déploiement/);
  assert.doesNotMatch(html, /<form\b/i);
});
test('all translatable elements have English and French strings and one initial profile', () => {
  const keys = [...html.matchAll(/data-t="(\w+)"/g)].map(m => m[1]);
  const [en, fr] = script.split('fr: {');
  for (const key of keys) {
    assert.match(en, new RegExp('\\b' + key + ':'));
    assert.match(fr, new RegExp('\\b' + key + ':'));
  }
  assert.equal((html.match(/name="profile"[^>]*checked/g) || []).length, 1);
  assert.match(html, /name="profile" value="aws" checked/);
});
test('actual inline UI logic executes against local DOM fixture: match, mismatch, language, STOP and recovery', async () => {
  const vm = require('node:vm');
  const { webcrypto } = require('node:crypto');
  class Element {
    constructor() {
      this.dataset = {}; this.listeners = {}; this.attrs = {}; this.files = []; this.value = '';
      this.classList = { toggle: () => {} };
    }
    addEventListener(type, listener) { this.listeners[type] = listener; }
    setAttribute(k, v) { this.attrs[k] = v; }
    fire(type) { return this.listeners[type]?.(); }
  }
  class FixtureFile {
    constructor(name, bytes) { this.name = name; this.size = bytes.length; this.bytes = bytes; }
    async arrayBuffer() { return Uint8Array.from(this.bytes).buffer; }
  }
  const ids = Object.fromEntries([...html.matchAll(/ id="([^"]+)"/g)].map(m => [m[1], new Element()]));
  const dictionaries = [...html.matchAll(/data-t="(\w+)"/g)].map(m => Object.assign(new Element(), { dataset: { t: m[1] } }));
  const profiles = Array.from({length:3}, () => new Element());
  const document = { getElementById: id => ids[id], querySelectorAll: selector => selector === '[data-t]' ? dictionaries : profiles, documentElement: {} };
  const context = vm.createContext({ document, File: FixtureFile, crypto: webcrypto });
  vm.runInContext(script, context);
  const state = () => ids.status.dataset.state;
  const bytes = Buffer.from('synthetic public file');
  const digest = createHash('sha256').update(bytes).digest('hex');
  assert.equal(state(), 'setup');
  assert.equal(ids.launch.disabled, true);
  ids.artifact.files = [new FixtureFile('fixture.tar', bytes)];
  ids.artifact.fire('change');
  ids.expected.value = digest;
  ids.expected.fire('input');
  assert.equal(state(), 'ready');
  await ids.launch.fire('click');
  assert.equal(state(), 'verified');
  assert.match(ids.digestResult.textContent, new RegExp(digest));
  assert.equal(ids.artifactPill.textContent, 'Hash matched');
  ids.french.fire('click');
  assert.equal(document.documentElement.lang, 'fr');
  assert.equal(ids.artifactPill.textContent, 'SHA-256 conforme');
  assert.equal(dictionaries.filter(e => e.textContent === 'Non vérifié').length, 5);
  profiles[1].fire('change');
  assert.equal(state(), 'ready');
  assert.equal(ids.digestResult.hidden, true);
  ids.expected.value = '0'.repeat(64);
  ids.expected.fire('input');
  await ids.launch.fire('click');
  assert.equal(state(), 'blocked');
  ids.expected.value = digest;
  ids.expected.fire('input');
  let resume;
  ids.artifact.files[0].arrayBuffer = () => new Promise(r => { resume = r; });
  const pending = ids.launch.fire('click');
  assert.equal(state(), 'checking');
  ids.stop.fire('click');
  assert.equal(state(), 'cancelled');
  resume(Uint8Array.from(bytes).buffer);
  await pending;
  assert.equal(state(), 'cancelled');
  assert.equal(ids.digestResult.hidden, true);
  ids.artifact.files[0].arrayBuffer = async () => { throw new Error('synthetic read error'); };
  await ids.launch.fire('click');
  assert.equal(state(), 'blocked');
  ids.recover.fire('click');
  assert.equal(state(), 'setup');
  assert.equal(ids.expected.value, '');
  assert.equal(ids.launch.disabled, true);
});
