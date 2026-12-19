// Private TEST listener lifecycle. External route withdrawal is still required.
export async function closeGateway (server, sockets) {
  if (!server) return
  return new Promise((resolve, reject) => {
    // Close unconditionally: listening is false while Node has a pending bind.
    // close() cancels that bind even when its callback reports no active server.
    server.close(error => {
      if (error && error.code !== 'ERR_SERVER_NOT_RUNNING') reject(error)
      else resolve()
    })
    for (const socket of sockets) socket.destroy()
    server.closeAllConnections()
  })
}
