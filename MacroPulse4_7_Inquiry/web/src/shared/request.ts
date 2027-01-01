import { hosted } from './runtime.ts'

const offline=hosted?'Could not reach the website.':'The local workspace service is offline.'
const timedOut=hosted?'The request timed out. Please retry.':'The local request timed out. Retry when the service is ready.'

const requestTimeout=45000
type Prefetch={
  path:string, controller:AbortController, pending:Promise<Response|null>,
  timer:ReturnType<typeof setTimeout>, deadline:number
  early?:Promise<unknown>, body?:Promise<unknown>, ready?:{value:unknown,edition?:string|null}
}

declare global {
  interface Window {
    mpJob?:Prefetch & {batch:string}
    mpOverview?:Prefetch
  }
}

function decode(hint:Prefetch,pending=hint.pending){
  hint.body=pending.then(async response=>{
    if(!response?.ok||hint.controller.signal.aborted||performance.now()>=hint.deadline)return
    const value=await (hint.early??response.json())
    hint.ready={value,edition:response.headers?.get('X-MacroPulse-Batch')}
    return value
  })
  // The request may mount later or be discarded without mounting.
  void hint.body.catch(()=>{})
}

// Start decoding the two outstanding startup reads while React mounts. Only
// the matching request can claim a result, with the original abort/deadline.
export function prepareStartup(path:string){
  const first=window.mpOverview
  if(!first||first.path!==path||first.body)return
  // Queue the selected body first if both responses are already here.
  // The catalogue can mount the page immediately without awaiting the study.
  decode(first,first.pending.then(response=>{
    const job=window.mpJob
    if(job&&!job.body&&response?.ok&&response.headers.get('X-MacroPulse-Batch')===job.batch)decode(job)
    return response
  }))
}

function studyHeaders(path:string,batch:string,jobsWindow:boolean){
  const headers:Record<string,string>={}
  if(batch)headers['X-MacroPulse-Batch']=batch
  if(jobsWindow&&batch&&!batch.startsWith('saved.')&&path.startsWith('/api/labor?')){
    headers['X-MacroPulse-Jobs']=hosted?'history':'adjacent'
  }
  return headers
}

// Start the selected study on navigation, before React lays out the page.
// Hand the response (including 409s) to the existing recovery path exactly once.
export function startStudy(batch:string,path:string){
  const old=window.mpJob
  if(old?.path===path&&old.batch===batch)return
  clearTimeout(old?.timer)
  old?.controller.abort()
  const controller=new AbortController()
  const pending=fetch(path,{headers:studyHeaders(path,batch,true),cache:'no-store',
    referrerPolicy:'no-referrer',signal:controller.signal}).catch(()=>null)
  const deadline=performance.now()+requestTimeout
  const timer=setTimeout(()=>{
    if(window.mpJob?.controller!==controller)return
    delete window.mpJob
    controller.abort()
  },requestTimeout)
  window.mpJob={batch,path,controller,pending,timer,deadline}
  decode(window.mpJob)
}

// Each response body can have only one owner, even if both startup hints
// exist and the study mounts before its overview.
function claimPrefetch(path:string,batch:string){
  if(typeof window==='undefined')return
  const first=window.mpOverview
  if(first){
    delete window.mpOverview
    clearTimeout(first.timer)
    if(first.path===path&&!batch)return first
    first.controller.abort()
  }
  const job=window.mpJob
  if(!job)return
  delete window.mpJob
  clearTimeout(job.timer)
  if(job.batch===batch&&job.path===path)return job
  job.controller.abort()
}

// Key requests by batch as well as URL. A late response must never win.
export function request<T>(path:string, batch_id:string, onDone:(result:T)=>void, onError:(message:string,status?:number)=>void, jobsWindow=false) {
  const reuse=claimPrefetch(path,batch_id)
  const controller=reuse?.controller??new AbortController()
  const briefing = path.split('?')[0]==='/api/briefing'
  const headers=studyHeaders(path,batch_id,jobsWindow)
  if(briefing)headers['X-MacroPulse-Intent']='preview'
  function deliver(value:T,edition?:string|null){
    const actual=value&&typeof value==='object'&&'batch_id' in value?value.batch_id:null
    const same=(id:unknown)=>typeof id==='string'&&id.replace(/^saved[.]/,'')===batch_id.replace(/^saved[.]/,'')
    if(batch_id&&(edition&&!same(edition)||actual!==null&&!same(actual))){
      onError('Request failed. Check your selection.')
      return
    }
    // A navigation can hand a home prefetch to the research lab. Preserve
    // its original single-study wire format for saved and exported records.
    if(reuse&&!jobsWindow&&path.startsWith('/api/labor?')&&value&&typeof value==='object'&&
      ('adjacent' in value||'timeline' in value)){
      const {adjacent,timeline,levels,shareChecks,...study}=value as Record<string,unknown>
      return onDone(study as T)
    }
    onDone(value)
  }
  let active=true
  // Mounting the page transfers ownership, never an extra timeout window.
  const remaining=reuse?Math.max(0,reuse.deadline-performance.now()):requestTimeout
  const timer = setTimeout(()=>{active=false;controller.abort();onError(timedOut)},remaining)
  // A resolved Promise would otherwise beat even a zero-delay timeout after sleep.
  const cancel=()=>{active=false;clearTimeout(timer);controller.abort()}
  if(!remaining)return cancel
  if(reuse?.ready){
    clearTimeout(timer)
    deliver(reuse.ready.value as T,reuse.ready.edition)
    return cancel
  }
  const response=reuse?.pending??fetch(path,{method:briefing?'POST':'GET',headers,signal:controller.signal,cache:'no-store'})
  response
    .then(async response=>{
      if(!active)return
      if(!response){
        onError(controller.signal.aborted?timedOut:offline)
        return
      }
      if(!response.ok){
        // Preserve the status used by batch recovery even for an empty 409.
        const problem=await response.json().catch(()=>null)
        if(active)onError(typeof problem?.error==='string'&&problem.error || 'Request failed. Check your selection.',response.status)
        return
      }
      const result=await (reuse?.body??reuse?.early??response.json())
      if(reuse&&performance.now()>=reuse.deadline){
        if(active){cancel();onError(timedOut)}
        return
      }
      if(active)deliver(result as T,response.headers?.get('X-MacroPulse-Batch'))
    })
    .catch(()=>{if(!controller.signal.aborted)onError(offline)})
    .finally(()=>clearTimeout(timer))
  return cancel
}
