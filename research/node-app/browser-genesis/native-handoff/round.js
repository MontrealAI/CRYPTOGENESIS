async endpoint => {
  const probe = window.probe
  const ws = new WebSocket(endpoint)
  // Native PROGRESS is a snapshot. Keep the latest pending snapshot per relay slot.
  const queue = new Map()
  let previous, replaced = 0, peak = 0
  let error, stopped = false, running, received = 0, bytes = 0
  ws.onmessage = ({data}) => {
    if (typeof data !== 'string' || !/^[0-3]/.test(data)) {
      error = Error('Invalid or over-budget TEST traffic')
      ws.close()
      return
    }
    const slot = data[0]
    const prior = queue.get(slot)
    bytes += data.length - (prior?.length ?? 0)
    if (bytes > 8 * 1024 * 1024) {
      error = Error('TEST queue over budget')
      ws.close()
      return
    }
    if (prior) replaced++
    queue.set(slot, data)
    peak = Math.max(peak, bytes)
  }
  window.stopRound = async () => {
    stopped = true
    ws.close()
    // Drain any in-flight native step before the driver applies a certificate.
    await running?.catch(() => {})
  }
  async function pump() {
    for (let i = 0; i < 160; i++) {
      if (stopped) return
      if (error || ws.readyState !== 1) throw error || Error('TEST link lost')
      const batch = Array.from(queue.values())
      queue.clear()
      bytes = 0
      received += batch.length
      const result = await probe('step', batch.map(x => JSON.parse(x.slice(1))))
      if (stopped) return
      if (result.seal) {
        if (!received) throw Error('No peer traffic')
        return {seal: result.seal, received, replaced, peak}
      }
      if (result.frame && result.frame !== previous) {
        previous = result.frame
        if (ws.bufferedAmount > 4194304) throw Error('TEST link congested')
        ws.send(JSON.stringify(result.frame))
      }
      await new Promise(resolve => setTimeout(resolve, result.own ? 120 : 600))
    }
    throw Error('No native decision')
  }
  window.runRound = () => (running ??= pump())
  await new Promise((resolve, reject) => {
    ws.onopen = () => resolve()
    ws.onerror = () => reject(Error('TEST connection failed'))
  })
}
