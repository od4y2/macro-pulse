// Key requests by batch as well as URL. A late response must never win.
export function request<T>(path:string, batch_id:string, onDone:(result:T)=>void, onError:(message:string)=>void) {
  const controller=new AbortController()
  const briefing = path.split('?')[0]==='/api/briefing'
  const headers:Record<string,string> = {}
  if(batch_id)headers['X-MacroPulse-Batch']=batch_id
  if(briefing)headers['X-MacroPulse-Intent']='preview'
  const timer = setTimeout(()=>{controller.abort();onError('The local request timed out. Retry when the service is ready.')},45000)
  fetch(path,{method:briefing?'POST':'GET',headers,signal:controller.signal,cache:'no-store'})
    .then(async response=>{
      const result=await response.json()
      if (controller.signal.aborted) return
      if(!response.ok)onError(result.error || 'Request failed. Check your selection.')
      else onDone(result)
    })
    .catch(()=>{if(!controller.signal.aborted)onError('The local workspace service is offline.')})
    .finally(()=>clearTimeout(timer))
  return ()=>{clearTimeout(timer);controller.abort()}
}
