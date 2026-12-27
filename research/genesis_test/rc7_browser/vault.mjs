// LIGHT 00001 · encrypted TEST recovery code only. No balances, proof or signing state.
const vaultMagic = new TextEncoder().encode('LIGHT001')
export const vaultBytes = 8 + 16 + 12 + 32 + 16

function vaultCheck(ok) {
  if (!ok) throw Error('LIGHT backup unavailable')
}

async function vaultCipher(header, passphrase, chain, purpose) {
  vaultCheck(typeof chain === 'string' && /^[0-9a-f]{96}:[0-9a-f]{96}$/.test(chain))
  vaultCheck(typeof passphrase === 'string' && passphrase.trim().length >= 16 &&
    passphrase.length <= 256 && !/[\r\n\u0000]/u.test(passphrase) && !/[\uD800-\uDFFF]/u.test(passphrase))
  const utf8 = new TextEncoder()
  const password = utf8.encode(passphrase)
  try {
    const base = await crypto.subtle.importKey('raw', password, 'PBKDF2', false, ['deriveKey'])
    const key = await crypto.subtle.deriveKey({
      name: 'PBKDF2', hash: 'SHA-256', iterations: 600000, salt: header.slice(8, 24)
    }, base, {name: 'AES-GCM', length: 256}, false, [purpose])
    const additionalData = utf8.encode('SOVEREIGN/LIGHT/00001/TEST/recovery/v1/' + chain)
    return {key, mode: {name: 'AES-GCM', iv: header.slice(24, 36), additionalData, tagLength: 128}}
  } finally {
    password.fill(0)
  }
}

export async function sealRecovery(codeBytes, passphrase, chain) {
  vaultCheck(codeBytes instanceof Uint8Array && codeBytes.length === 32)
  const sealed = crypto.getRandomValues(new Uint8Array(vaultBytes))
  sealed.set(vaultMagic)
  const {key, mode} = await vaultCipher(sealed, passphrase, chain, 'encrypt')
  sealed.set(new Uint8Array(await crypto.subtle.encrypt(mode, key, codeBytes)), 36)
  return sealed
}

export async function openRecovery(sealed, passphrase, chain) {
  vaultCheck(sealed instanceof Uint8Array && sealed.length === vaultBytes)
  const packet = sealed.slice()
  vaultCheck(vaultMagic.every((v, i) => packet[i] === v))
  const {key, mode} = await vaultCipher(packet, passphrase, chain, 'decrypt')
  return new Uint8Array(await crypto.subtle.decrypt(mode, key, packet.subarray(36)))
}
