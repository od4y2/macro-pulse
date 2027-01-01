import { reference } from '../charts/chartLink.ts'
import { readSavedFilter } from '../workspace/deskModel.ts'
import { comparisonLink, counterpart } from '../explore/exploration.ts'
import { metrics, readFilter, windows, type Snapshot, type Metric } from '../shared/model.ts'
import { validYear } from '../research/guideRoute.ts'

export type SavedView={href:string,batch:string,auto:boolean}
export const resumeKey='mp4.continue'
export const startKey='macropulse.start.v3'

// Storage can be stale, truncated or manually edited. Only canonical public
// conditions may be restored. Never restore a raw URL, drawer, query or note.
export function resumeTarget(record:unknown,snapshot:Snapshot){
  if(!record||typeof record!=='object')return null
  const {href,batch,auto}=record as Partial<SavedView>
  if(typeof href!=='string'||href.length>2048||typeof batch!=='string'||!batch||typeof auto!=='boolean')return null
  const p=new URLSearchParams(href)
  if(href!=='?'+p||new Set(p.keys()).size!==p.size)return null
  const {economies}=snapshot
  const economy=economies.find(e=>e.iso===p.get('country'))
  if(!economy)return null
  const known=(id:string):id is Metric=>Object.hasOwn(metrics,id)&&!!economy.cards.find(c=>c.indicator_id===id)?.latest
  const only=(keys:string[])=>[...p.keys()].every(k=>['page','country',...keys].includes(k))
  const page=p.get('page')
  if(p.has('mp_ref')){
    if(!reference(p)||page==='research')return null
    p.delete('mp_ref')
  }
  if(page==='overview'){
    const filter=readSavedFilter(Object.fromEntries(p))
    if(!only(['metric','range','opt_interval','opt_calendar'])||!filter||!known(filter.metric))return null
  }else if(page==='comparison'){
    const filter=readFilter(href,economies)
    if(!p.has('peer')&&!p.has('opt_group'))return null
    const group=counterpart(p,economy.iso,economies).group
    if(!group||group.length<2||comparisonLink(p,filter,economies)!=='?'+p||
      (p.has('range')&&!windows.some(w=>p.get('range')===w)))return null
    if(group.some(iso=>!economies.find(e=>e.iso===iso)?.cards.find(c=>c.indicator_id===filter.metric)?.latest))return null
  }else if(page==='research'){
    const ids=p.get('pair')?.split(',')??[]
    const from=p.get('pairFrom'),to=p.get('pairTo')
    const second=p.has('yCountry')?economies.find(e=>e.iso===p.get('yCountry')&&e!==economy):economy
    if(!only(['guide','pair','yCountry','pairFrom','pairTo','pairChanges','pairMean'])||
       p.get('guide')!=='1'||ids.length!==2||ids[0]===ids[1]||!known(ids[0])||
       !Object.hasOwn(metrics,ids[1])||!second?.cards.find(c=>c.indicator_id===ids[1])?.latest||
       (from!==null&&!validYear(from))||(to!==null&&!validYear(to))||(from&&to&&from>to)||
       (p.has('pairMean')&&p.get('pairMean')!=='1')||
       (p.has('pairChanges')&&!['1','x','y'].includes(p.get('pairChanges')!)))return null
  }else return null
  return {href,batch,auto}
}
