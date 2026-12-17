 current=route(location.hash)
 if(!current.room){
  status(paused)
  text('latest',t('Waiting for validators','En attente des validateurs'))
  text('info',t('This room is for a separate TEST session. The original archive is always separate.','Cette salle est réservée à une séance TEST distincte des archives originales.'))
  while(!current.room){
   try{
    const candidate=(await jsonRead('/current')).room
    if(hashID(candidate)){current={room:candidate};break}
   }catch{}
   await delay(8000)
  }
  history.replaceState(null,'','#room/'+current.room)
 }
 STANDING=current.room
 el('watch').href=el('brand').href=base+'#room/'+STANDING
