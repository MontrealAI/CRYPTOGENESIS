// Place runtime/pq.js from the pinned Community package alongside this worker.
import {operate} from './wallet.mjs'
self.onmessage = async ({data}) => {
  self.onmessage = null
  try {
    const response = await fetch(new URL('runtime/pq.js', import.meta.url), {
      cache: 'no-store', credentials: 'omit', redirect: 'error', referrerPolicy: 'no-referrer',
      integrity: 'sha256-vkNGU4MlQuFbSIw3MRLC0m18SCCkdBJO93Hp6Hkuc48='
    })
    if (!response.ok) throw Error()
    const object = URL.createObjectURL(new Blob([await response.arrayBuffer()], {type:'text/javascript'}))
    try { await import(object) } finally { URL.revokeObjectURL(object) }
    const result = await operate(data.secret, data.chain, data.request)
    self.postMessage({ok: true, result})
  } catch { self.postMessage({ok: false}) }
  finally { self.close() }
}
