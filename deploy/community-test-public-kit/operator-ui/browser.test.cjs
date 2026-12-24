'use strict';
const assert = require('node:assert/strict');
const { test } = require('node:test');
const { createHash } = require('node:crypto');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');

test('offline operator UX through the actual file:// entry point', async () => {
  const browser = await chromium.launch({
    ...(process.env.CHROMIUM_BIN ? { executablePath: process.env.CHROMIUM_BIN } : {}),
    headless: true,
    chromiumSandbox: true
  });
  try {
    const page = await browser.newPage({ viewport: { width: 375, height: 700 }, offline: true });
    const errors = [], requests = [];
    page.on('pageerror', e => errors.push(e.message));
    page.on('request', r => requests.push(r.url()));
    const entry = pathToFileURL(path.join(__dirname, 'index.html')).href;
    await page.goto(entry);
    const status = page.locator('#status'), launch = page.locator('#launch');
    const waitFor = state => page.locator('#status[data-state="' + state + '"]').waitFor();
    assert.equal(await status.getAttribute('data-state'), 'setup');
    assert.equal(await launch.isDisabled(), true);
    assert.equal(await page.locator('input[value=aws]').isChecked(), true);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    const sample = Buffer.from('offline public synthetic fixture\n');
    const expected = createHash('sha256').update(sample).digest('hex');
    const upload = filename => page.locator('#artifact').setInputFiles({ name: filename, mimeType: 'application/x-tar', buffer: sample });
    await upload('fixture.txt');
    await page.locator('#expected').fill(expected);
    assert.equal(await launch.isDisabled(), true);
    await upload('fixture.tar');
    await waitFor('ready');
    assert.equal(await launch.isEnabled(), true);
    await launch.click();
    await waitFor('verified');
    assert.match(await page.locator('#digestResult').innerText(), new RegExp(expected));
    assert.equal(await page.getByText('Not verified', {exact:true}).count(), 5);
    await page.locator('#french').click();
    assert.equal(await page.locator('html').getAttribute('lang'), 'fr');
    assert.equal(await page.getByText('Non vérifié', {exact:true}).count(), 5);
    assert.match(await page.locator('#headline').innerText(), /conforme/);
    await page.locator('input[value=hybrid]').check();
    await waitFor('ready');
    assert.equal(await page.locator('#digestResult').isHidden(), true);
    await page.locator('input[value=self]').check();
    await page.locator('#english').click();
    await page.locator('#expected').fill('0'.repeat(64));
    await launch.click();
    await waitFor('blocked');
    assert.match(await page.locator('#headline').innerText(), /mismatch/);
    await page.locator('#recover').click();
    await waitFor('setup');
    assert.equal(await page.locator('#expected').inputValue(), '');
    assert.equal(await page.locator('#artifact').inputValue(), '');
    await upload('fixture.tar');
    await page.locator('#expected').fill(expected);
    await page.evaluate(() => {
      const original = File.prototype.arrayBuffer;
      File.prototype.arrayBuffer = async function () {
        await new Promise(r => setTimeout(r, 600));
        return original.call(this);
      };
    });
    await launch.click();
    await waitFor('checking');
    await page.locator('#stop').click();
    await waitFor('cancelled');
    await page.waitForTimeout(800);
    assert.equal(await status.getAttribute('data-state'), 'cancelled');
    assert.equal(await page.locator('#digestResult').isHidden(), true);
    assert.equal(await page.getByText('Not verified', {exact:true}).count(), 5);
    // Simulated local read error checks fail-closed UI; does not model any external system.
    await page.evaluate(() => { File.prototype.arrayBuffer = async () => { throw new Error('synthetic read failure'); }; });
    await launch.click();
    await waitFor('blocked');
    assert.match(await page.locator('#headline').innerText(), /Local check failed/);
    assert.deepEqual(errors, []);
    assert.ok(requests.length > 0);
    assert.ok(requests.every(url => url === entry), 'only the local entry was requested');
  } finally {
    await browser.close();
  }
});
