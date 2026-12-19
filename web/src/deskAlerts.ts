import type { Issue } from './dailyModel.ts'
import { dailyHref } from './dailyModel.ts'
import { metricHref, metricWatch, pinTarget, pinWatch, type DeskData, type Reminder } from './deskModel.ts'
import { metrics, type Snapshot } from './model.ts'

export function mergeReminders(before:Reminder[],incoming:Reminder[]) {
  const merged=new Map<string,Reminder>()
  for(const row of [...before,...incoming]){
    const known=merged.get(row.id)
    if(!known){merged.set(row.id,row);continue}
    merged.set(row.id,{...known,watches:[...new Set([...(known.watches??[known.watch]),...(row.watches??[row.watch])])]})
  }
  return [...merged.values()].sort((a,b)=>b.when.localeCompare(a.when))
}

export function archiveOrder(issue:Issue,earliestEditions:string[]) {
  const history=[issue.edition,...(issue.history??[]).flatMap(item=>
    /^[\w.-]+\.html$/.test(item.file)?[item.file.slice(0,-5)]:[])]
  const ordered=[...new Set(history)]
  const found=earliestEditions.map(edition=>ordered.indexOf(edition)).filter(index=>index>=0)
  return [...new Set([...ordered.slice(0,Math.max(-1,...found)+1).reverse(),...earliestEditions])]
}

export function collectAlerts(data:DeskData,issue:Issue|undefined,archives:Map<string,Issue>,snapshot:Snapshot|undefined) {
  const rows:Reminder[]=[]
  const pending:string[]=[]
  const baseline={...data.alerts.baseline}
  const enabled=new Set(data.alerts.enabled)
  for(const pin of data.pins){
    const watch=pinWatch(pin)
    if(!enabled.has(watch))continue
    const ref=pinTarget(pin)
    if(!ref || !issue || issue.failed){pending.push(watch);continue}
    if(ref.kind==='idea'){
      const timeline=issue.timelines?.find(t=>t.id===ref.id && t.editions.includes(ref.edition))
      if(!timeline || !timeline.reviews.length){pending.push(watch);continue}
      const original=timeline.reviews[0]
      for(const review of timeline.reviews.slice(1)){
        if((review.gap && review.gap!=='revision') || !review.fingerprint || !review.through || !review.evidence?.length || !review.update){
          if(review===timeline.reviews.at(-1))pending.push(watch)
          continue
        }
        rows.push({id:JSON.stringify(['idea',timeline.edition,timeline.id,review.fingerprint]),watch,title:timeline.title,
          kind:'idea',when:review.through,before:original.state,after:review.update,evidence:review.evidence,
          test:{support:timeline.support,weaken:timeline.weaken},href:dailyHref(review.edition,'idea',timeline.id)})
      }
      continue
    }
    const original=(archives.get(ref.edition)??(ref.edition===issue.edition?issue:undefined))?.entries.find(item=>item.id===ref.id)
    if(!original?.version){pending.push(watch);continue}
    let version=original.version
    let previous=original
    const chronology=archiveOrder(issue,[ref.edition])
    const start=chronology.indexOf(ref.edition)
    if(start<0 || (start===chronology.length-1 && issue.edition!==ref.edition)){pending.push(watch);continue}
    let incomplete=false
    for(const edition of chronology.slice(start+1)){
      const next=edition===issue.edition?issue:archives.get(edition)
      if(!next || next.failed){incomplete=true;continue}
      const current=next.entries.find(item=>item.id===ref.id)
      if(!current || current.version===version)continue
      if(!current.version || current.prior_version!==version || !next.cutoff){
        incomplete=true
        continue
      }
      rows.push({id:JSON.stringify(['entry',ref.edition,ref.id,current.version]),watch,title:pin.title,kind:'entry',when:next.cutoff,
        before:previous.fact,after:current.fact,evidence:current.urls,href:dailyHref(edition,'entry',ref.id)})
      version=current.version
      previous=current
      incomplete=false
    }
    if(incomplete || !issue.entries.some(item=>item.id===ref.id))pending.push(watch)

  }
  for(const filter of data.indicators){
    const watch=metricWatch(filter)
    if(!enabled.has(watch))continue
    const card=snapshot?.economies.find(e=>e.iso===filter.country)?.cards.find(c=>c.indicator_id===filter.metric)
    if(!snapshot || snapshot.cached || !card?.latest?.vintage){pending.push(watch);continue}
    const {source,period,vintage}=card.latest
    const revision=JSON.stringify([source.system,source.code,period,vintage])
    const previous=baseline[watch]
    if(revision!==previous){
      if(previous){
        const old=JSON.parse(previous) as string[]
        rows.push({id:JSON.stringify(['metric',watch,revision]),watch,title:metrics[filter.metric].label,kind:'metric',
          when:snapshot.retrieved,before:old.slice(2).join(' · '),after:[period,vintage].join(' · '),
          evidence:[source.system,source.code],href:metricHref(filter)})
      }
      baseline[watch]=revision
    }
  }
  return {rows:mergeReminders([],rows),baseline,pending:[...new Set(pending)]}
}
