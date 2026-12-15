'use strict';
const pins = Object.freeze({
  "bundle": "cd38c3b006d2d273c05de34aeac719528845cd6c9f8bd76124f91dfa2d66a2fc",
  "size": 9422045,
  "source": "552b04f417dc5202360b0850f0b0db3ae6efc437",
  "wheel": "58fccdcc5e838da01b4bfcd63cadc4f41a3ca7aef6f83f90bea953a9c5d2da0b",
  "initial": "dbe9efaca84c8f0db03cc83fefea9fd7c8e1f25d2655e2a9d5c67e5dec1d1356",
  "policy": "36825331ba46a59f7dea485e4aa7c064950bca506f4713aa9be3e00438a23d7c",
  "final": "f9638459591be2de950b54535ce54dad5fbeb0cf66379d0e7aeae6cc2ba6c09b",
  "history": "805eae5f65f2e3485631533fa776f4ddacada6f4ef85c07b41213c410727f755",
  "tx": "cb3cfdbff7cf3ec5ca464daba01296cd6fe669402253e183984e37dcb3c77556",
  "tip": "d0592910d95e05ff9c46cb102ee4a70db8a234ba3f6b918d71f1de5ce70d584dc3ea170192260b93a06d8f6f1fa1a712:6d85155e12b51795f2f18cf84d63f488d1c5a8717d133655731fb798a4df74072c1a1d4a4e1cd38bcf8fb74c8b872f8d",
  "root": "b89f1109eecbbd7d13c3bbd4d0b58ca763b44d435633765dac47882ece16ee16ca889329d49432af96fc47068ae9dc37:38dae05161ce5780064b6ef9283b70c04b72dc8b6ef348f036e102d85901a5a3cdbd356b4955125db17e47d9ffb02960",
  "module": "0abaccaeaa974d01cec3c573db92a417c40922762b7813b9acd39efc713e71fb",
  "chain": "cd298313c77d9258d95dd410cc0a98a2a9fd65764703de3a1f7c4147ba955d9102ae1ba6c54bde3eee2eb42e1fca5957:bb866d13802be65685a74e20936ac698c568482495a5a355dea7a89cfba48eaaf47a07d572dda26757605a31ef3c7b5a",
  "start": "338631aff4995a461a15e39b53cd96b296b3b50d1542735271103dc7819792b68244a3fa09b751502bea7d66a2be300f:38e6ac69d1ae6b6f880ae3e07a82efc737f1449581d5a019a990fd9dfcbc6a16f216fbc38932b3577dc62dc98e99cb74"
});
const fr = document.documentElement.lang === 'fr';
const button = document.querySelector('#verify');
const state = document.querySelector('#result');
const local = document.querySelector('#local');
const encoder = new TextEncoder();

function requireMatch(value) {
  if (!value) throw new Error('Evidence mismatch');
}

async function hash(data, algorithm = 'SHA-256') {
  const bytes = typeof data === 'string' ? encoder.encode(data) : data;
  const digest = await crypto.subtle.digest(algorithm, bytes);
  return Array.from(new Uint8Array(digest), n => n.toString(16).padStart(2, '0')).join('');
}

async function inspectBundle(bytes) {
  requireMatch(bytes.byteLength === pins.size && await hash(bytes) === pins.bundle);
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  const text = await new Response(stream).text();
  const cut = text.indexOf('\n');
  const m = JSON.parse(text.slice(0, cut));
  const archive = text.slice(cut + 1);
  requireMatch(m.schema === 'sovereign.continuity.v1' && m.scope === 'local TEST'
    && m.source === pins.source && m.wheel === pins.wheel && await hash(archive) === pins.history);
  for (const k of ['initial', 'final', 'policy']) {
    requireMatch(await hash(JSON.stringify(m[k])) === pins[k]);
  }
  const first = m.initial.statement;
  const last = m.final.statement;
  requireMatch(first.height === 7 && first.block_id === pins.start && last.height === 41
    && last.block_id === pins.tip && last.state_root === pins.root
    && [first, last, m.policy].every(x => x.chain_id === pins.chain));
  const lines = archive.split('\n');
  requireMatch(lines.length === 44 && lines[43] === ''
    && JSON.parse(lines[0]).format === 'cryptogenesis.archive.v1');
  const footer = JSON.parse(lines[42]);
  requireMatch(footer.format === 'cryptogenesis.archive.end.v1' && footer.height === 41
    && footer.chain_id === pins.chain && footer.tip === pins.tip);
  const receipt = m['payment-receipt'];
  let parent = pins.chain;
  let matches = 0;
  for (let i = 1; i <= 41; i++) {
    const line = lines[i];
    const {body, certificate} = JSON.parse(line);
    requireMatch(body.height === i && body.parent_hash === parent && body.chain_id === pins.chain
      && Object.keys(certificate).length > 0);
    // Use the original canonical bytes. Large ledger integers may lose precision as JS numbers.
    const end = line.lastIndexOf(',"certificate":');
    requireMatch(line.startsWith('{"body":') && end > 8);
    const digest = await hash('CRYPTOGENESIS/digest/v1\0block\0' + line.slice(8, end), 'SHA-384');
    parent = i === 41 ? pins.tip : JSON.parse(lines[i + 1]).body.parent_hash;
    requireMatch(parent.split(':')[0] === digest);
    for (const checkpoint of [first, last, m.restart['18'], m.restart['24']]) {
      if (i === checkpoint.height) {
        requireMatch(checkpoint.block_id === parent && checkpoint.state_root === body.state_root);
      }
    }
    for (const [offset, tx] of body.transactions.entries()) {
      if (tx.body.kind !== 'transfer') continue;
      const raw = JSON.stringify(tx);
      requireMatch(line.includes(raw));
      if (await hash(raw) !== pins.tx) continue;
      matches++;
      requireMatch(i === 24 && offset === 0 && receipt.height === i && receipt.offset === offset
        && receipt.transaction_id === pins.tx && receipt.block_id === parent
        && tx.body.payload.amount === 7 && tx.body.payload.fee === 9);
    }
    if ([11, 18, 22, 30].includes(i)) {
      const action = body.transactions[0].body.payload;
      requireMatch(action.decision === 'amend_continuity' && action.phase === 'activate'
        && action.revision === [11, 18, 22, 30].indexOf(i) + 1);
    }
  }
  requireMatch(matches === 1);
}

function report(kind, message) {
  state.dataset.state = kind;
  state.textContent = message;
}

async function verify(file) {
  if (button.disabled) return;
  button.disabled = local.disabled = true;
  const controller = new AbortController();
  report('checking', fr ? 'Vérification en cours…' : 'Checking the archive…');
  const slow = setTimeout(() => report('checking', fr ? 'Chargement lent. Vérification en cours…' :
    'Still loading. Verification is in progress…'), 3000);
  const timeout = setTimeout(() => controller.abort(), 90000);
  try {
    let bytes;
    if (file) {
      requireMatch(file.size === pins.size);
      bytes = await file.arrayBuffer();
    } else {
      const response = await fetch('552b04f-h41.bin', {
        signal: controller.signal, cache: 'no-store', credentials: 'omit', redirect: 'error'
      });
      requireMatch(response.ok);
      bytes = await response.arrayBuffer();
    }
    await inspectBundle(bytes);
    requireMatch(!controller.signal.aborted);
    report('verified', fr
      ? 'Vérifié dans les limites indiquées. Archive intacte, 41 blocs reliés, une inclusion au bloc 24. Signatures et soldes non vérifiés.'
      : 'Verified within scope. Archive intact, 41 linked blocks, one inclusion at block 24. Signatures and balances unchecked.');
  } catch {
    report('failed', fr
      ? 'Vérification impossible. Vérifiez le fichier, la version et la connexion. Réessayez ou utilisez la relecture locale.'
      : 'Could not verify. Check the file, version and connection. Retry or use local replay.');
  } finally {
    clearTimeout(slow);
    clearTimeout(timeout);
    local.value = '';
    button.disabled = local.disabled = false;
  }
}

button.addEventListener('click', () => verify());
local.addEventListener('change', () => { if (local.files.length) verify(local.files[0]); });
button.disabled = local.disabled = false;
