import {readFile, writeFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {webcrypto} from 'node:crypto';

const [corePath, registerPath, output] = process.argv.slice(2);
const actual = await import(pathToFileURL(corePath));
const text = await readFile(registerPath, 'utf8');
const authored = JSON.parse(text);
let portfolio = actual.createPortfolio();
for (const [candidateIndex, entry] of authored.opportunities.entries()) {
  const {beneficiary, ...row} = entry;
  const origin = await actual.createDiscoveryOrigin(text, {candidateIndex}, webcrypto);
  portfolio = actual.upsertOpportunity(portfolio, {...row, revision: 1, origin});
}
portfolio = actual.setPortfolioFocus(portfolio, authored.focus);
const serialized = actual.exportPortfolio(portfolio);
const reopened = actual.parsePortfolio(serialized);
if (reopened.focusOpportunityId !== authored.focus || reopened.opportunities.length !== 3) throw Error('FRONTIER public portfolio did not round-trip');
await writeFile(output, serialized);
