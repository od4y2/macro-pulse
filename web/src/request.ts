declare global {
  interface Window {
    mpOverview?:{path:string,controller:AbortController,pending:Promise<Response|null>}
  }
}

// Key requests by batch as well as URL. A late response must never win.
export function request<T>(path:string, batch_id:string, onDone:(result:T)=>void, onError:(message:string,status?:number)=>void) {
  const first=typeof window==='undefined'?undefined:window.mpOverview
  if(first)delete window.mpOverview
  const reuse=first&&first.path===path&&!batch_id?first:null
  if(first&&!reuse)first.controller.abort()
  const controller=reuse?.controller??new AbortController()
  const briefing = path.split('?')[0]==='/api/briefing'
  const headers:Record<string,string> = {}
  if(batch_id)headers['X-MacroPulse-Batch']=batch_id
  if(briefing)headers['X-MacroPulse-Intent']='preview'
  let active=true
  const timer = setTimeout(()=>{active=false;controller.abort();onError('The local request timed out. Retry when the service is ready.')},45000)
  const response=reuse?.pending??fetch(path,{method:briefing?'POST':'GET',headers,signal:controller.signal,cache:'no-store'})
  response
    .then(async response=>{
      if(!active)return
      if(!response){
        onError(controller.signal.aborted?'The local request timed out. Retry when the service is ready.':'The local workspace service is offline.')
        return
      }
      const result=await response.json()
      if (controller.signal.aborted) return
      if(!response.ok)onError(result.error || 'Request failed. Check your selection.',response.status)
      else onDone(result)
    })
    .catch(()=>{if(!controller.signal.aborted)onError('The local workspace service is offline.')})
    .finally(()=>clearTimeout(timer))
  return ()=>{active=false;clearTimeout(timer);controller.abort()}
}
