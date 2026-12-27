  // A different window may own this nonce. Never queue a secret or reserve
  // a payment after losing the original page or its verified checkpoint.
  let contended=false
  const immediate={
    request:(key,run)=>navigator.locks.request(key,{ifAvailable:true},lock=>{
      requireThat(current())
      checkAge()
      requireThat(history && identity && !uncertain)
      if (!lock) {
        contended=true
        throw Error('Busy')
      }
      requireThat(lock.name===key && lock.mode==='exclusive')
      certifiedState(history,profile.pins,identity.account)
      return run()
    })
  }
  const contentionMessage=()=>t(
    'Another tab is using this wallet. Check certified blocks and receipts before continuing. Do not submit again.',
    'Un autre onglet utilise ce portefeuille. Vérifiez les blocs certifiés et les reçus avant de continuer. Ne renvoyez rien.')
