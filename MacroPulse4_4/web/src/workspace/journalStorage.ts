// The two journals share write rules but have independent formats and storage keys.
export const maxJournalBytes=16*1024*1024

export async function journalLock(key:string,apply:(canPersist:boolean)=>boolean):Promise<boolean>{
  if(typeof window==='undefined')return apply(true)
  let entered=false
  try{
    if(navigator.locks)return await navigator.locks.request(key,()=>{
      entered=true
      return apply(true)
    })
  }catch(error){if(entered)throw error}
  return apply(false)
}

export function newId() {
  // Non-secure local origins may support getRandomValues but not randomUUID.
  return crypto.randomUUID?.()??Array.from(crypto.getRandomValues(new Uint8Array(16)),
    value=>value.toString(16).padStart(2,'0')).join('')
}
