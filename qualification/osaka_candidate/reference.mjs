import { readFileSync } from 'node:fs'
import { Common, Hardfork, Mainnet } from '@ethereumjs/common'
import { bytesToHex, createAccount, createAddressFromString, hexToBytes } from '@ethereumjs/util'
import { createVM } from '@ethereumjs/vm'

const inputs = JSON.parse(readFileSync(0, 'utf8'))
const raw = (value) => bytesToHex(value).slice(2)
const binary = (value) => hexToBytes('0x' + value)
const address = (value) => createAddressFromString('0x' + value)
const word = (value) => raw(value).padStart(64, '0')
const outcomes = {}

for (const { name, request, addresses, slots } of inputs) {
  const common = new Common({ chain: Mainnet, hardfork: Hardfork.Osaka })
  const vm = await createVM({ common })
  const origin = address('ffffffffffffffffffffff010000000000000001')
  const {sender, accounts, message} = request
  await vm.stateManager.putAccount(origin, createAccount({ nonce: BigInt(sender.nonce), balance: BigInt(sender.balance) }))
  for (const [alias, row] of Object.entries(accounts)) {
    const target = address(alias)
    await vm.stateManager.putAccount(target, createAccount({ nonce: BigInt(row.nonce), balance: BigInt(row.balance) }))
    if (row.code) await vm.stateManager.putCode(target, binary(row.code))
    for (const [key, value] of Object.entries(row.storage)) {
      await vm.stateManager.putStorage(target, binary(key), binary(value))
    }
  }
  const result = await vm.evm.runCall({ caller: origin, origin, to: message.to ? address(message.to) : undefined,
    gasLimit: BigInt(message.gas), value: BigInt(message.value), data: binary(message.data), isStatic: request.static })
  const exec = result.execResult
  const created = result.createdAddress ? raw(result.createdAddress.bytes) : null
  const rows = {}
  for (const alias of new Set([...addresses, ...(created ? [created] : [])])) {
    const target = address(alias)
    const account = await vm.stateManager.getAccount(target)
    const storage = {}
    for (const key of slots) storage[key] = word(await vm.stateManager.getStorage(target, binary(key)))
    rows[alias] = { balance: Number(account?.balance ?? 0n), nonce: Number(account?.nonce ?? 0n),
      code: raw(await vm.stateManager.getCode(target)), storage }
  }
  outcomes[name] = {
    receipt: { address: message.to ?? created, outcome: exec.exceptionError ? 'reverted' : 'success',
      output: raw(exec.returnValue), gas_used: Number(exec.executionGasUsed),
      logs: (exec.logs ?? []).map(([emitter, topics, data]) => ({ address: raw(emitter), topics: topics.map(raw), data: raw(data) })) },
    accounts: rows,
  }
}
console.log(JSON.stringify(outcomes))
