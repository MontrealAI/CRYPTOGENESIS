onmessage = async ({data}) => {
  try {
    const result = await inspect(new Uint8Array(data), count => postMessage({count}))
    postMessage({result})
  } catch { postMessage({error:true}) }
}
