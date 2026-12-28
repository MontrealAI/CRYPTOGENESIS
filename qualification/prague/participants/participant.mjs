// Standard ESM. A transport can relay only requests to a separately configured signer.
export const schema = "sovereign.test.participant.v1"
function units(n) {
  if (typeof n !== 'bigint' || n < 0n || n >= 2n ** 64n) throw RangeError("BAD_INTEGER")
  return n.toString()
}

export function request(revision, ticket, amount, data = '0x') {
  if (typeof data !== 'string' || data.length > 97978 || !/^0x(?:[0-9a-fA-F]{2})*$/.test(data))
    throw TypeError('BAD_REQUEST')
  return Object.freeze({schema, revision: units(revision), ticket: units(ticket),
    amount: units(amount), data: data.slice(2).toLowerCase()})
}
