from client import browser
with browser() as (page,version):
    result=page.evaluate("""async()=>{
      const a=role(),b=role()
      await a('seat','seat-a')
      let duplicate=false,loss=false,stopped=false
      try{await b('seat','seat-a')}catch(e){duplicate=String(e).includes('Seat busy')}
      const db=await new Promise(ok=>{
        const r=indexedDB.open('join-native-test-v1')
        r.onsuccess=()=>ok(r.result)
      })
      await new Promise(ok=>{
        const tx=db.transaction('journals','readwrite')
        tx.objectStore('journals').clear()
        tx.oncomplete=ok
      })
      try{await a('retry',{})}catch(e){loss=String(e).includes('journal lost')}
      try{await a('retry',{})}catch(e){stopped=String(e).includes('Worker stopped')}
      a.close();b.close()
      return {duplicate,loss,stopped}
    }""")
    print(version,result)
    if not all(result.values()):
        raise ValueError('Signing safety')
