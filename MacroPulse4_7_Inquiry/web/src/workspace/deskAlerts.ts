import { dailyHref, uniqueRecord, type Issue, type Pin } from '../daily/dailyModel.ts'
import { metricHref, metricWatch, pinTarget, pinWatch, type DeskData, type Reminder } from './deskModel.ts'
import { metrics, type Snapshot } from '../shared/model.ts'

export function repeatedEditions(pins:Pin[]){
  const byRecord=new Map<string,Set<string>>()
  for(const pin of pins){
    const target=pinTarget(pin)
    if(target?.kind!=='entry')continue
    const editions=byRecord.get(target.id)??new Set<string>()
    editions.add(target.edition)
    byRecord.set(target.id,editions)
  }
  return [...new Set([...byRecord.values()].flatMap(ids=>ids.size>1?[...ids]:[]))]
}

// Group only for display. Keep the per-edition identity used by all actions.
export function groupPins(pins:Pin[],archives:Map<string,Issue>){
  const groups:Pin[][]=[]
  const seen=new Map<string,Pin[]>()
  for(const pin of pins){
    const target=pinTarget(pin)
    const issue=archives.get(pin.edition)
    const record=target?.kind==='entry'&&issue?.edition===pin.edition?uniqueRecord(issue,target.id):undefined
    if(!record){groups.push([pin]);continue}
    const key=JSON.stringify([record.id,record.version])
    const group=seen.get(key)
    if(group)group.push(pin)
    else{
      const single=[pin]
      seen.set(key,single)
      groups.push(single)
    }
  }
  return groups
}

export function mergeReminders(before:Reminder[],incoming:Reminder[]) {
  const merged=new Map<string,Reminder>()
  for(const row of [...before,...incoming]){
    // The same correction can be reached from several saved editions. Match
    // on its own source edition and evidence, keeping the existing row ID so
    // that an earlier dismissal or snooze continues to apply.
    const key=row.kind==='entry'?JSON.stringify([row.href,row.when,row.before,row.after,row.evidence]):row.id
    const known=merged.get(key)
    if(!known){merged.set(key,row);continue}
    merged.set(key,{...known,watches:[...new Set([...(known.watches??[known.watch]),...(row.watches??[row.watch])])]})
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

// Publication revisions depend on their full chain of editions. A gap here
// must not block updates to indicator baselines from the current snapshot.
function publicationAlerts(pins:Pin[],enabled:Set<string>,issue:Issue|undefined,archives:Map<string,Issue>){
  const rows:Reminder[]=[]
  const pending:string[]=[]
  for(const pin of pins){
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
    const original=uniqueRecord(archives.get(ref.edition)??(ref.edition===issue.edition?issue:undefined),ref.id)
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
      const current=uniqueRecord(next,ref.id)
      if(!current){
        if(next.entries.some(item=>item.id===ref.id))incomplete=true
        continue
      }
      if(current.version===version)continue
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
    const current=uniqueRecord(issue,ref.id)
    const source=current?.source?issue.sources?.find(s=>s.key===current.source):undefined
    if(incomplete || !current || (current.source&&source?.status!=='正常'))pending.push(watch)
  }
  return {rows,pending}
}

export function collectAlerts(data:DeskData,issue:Issue|undefined,archives:Map<string,Issue>,snapshot:Snapshot|undefined) {
  const baseline={...data.alerts.baseline}
  const observedAt={...data.alerts.observedAt}
  const enabled=new Set(data.alerts.enabled)
  const {rows,pending}=publicationAlerts(data.pins,enabled,issue,archives)
  for(const filter of data.indicators){
    const watch=metricWatch(filter)
    if(!enabled.has(watch))continue
    const card=snapshot?.economies.find(e=>e.iso===filter.country)?.cards.find(c=>c.indicator_id===filter.metric)
    if(!snapshot || snapshot.cached || snapshot.warning || !card?.latest?.vintage || !card.latest.period ||
      !card.latest.source?.system || !card.latest.source.code){pending.push(watch);continue}
    const {source,period,vintage}=card.latest
    const revision=JSON.stringify([source.system,source.code,period,vintage])
    const previous=baseline[watch]
    // Compare observation time inside the storage lock. Batch IDs are opaque.
    // Pre-upgrade baselines have no time, so also check the dated source fields.
    const seen=Date.parse(observedAt[watch])
    const incoming=Date.parse(snapshot.retrieved)
    if(Number.isFinite(seen)&&(!Number.isFinite(incoming)||incoming<seen||(incoming===seen&&revision!==previous))){
      pending.push(watch)
      continue
    }
    if(revision!==previous){
      if(previous){
        const old=JSON.parse(previous) as string[]
        if(old[0]===source.system&&old[1]===source.code&&
          (period<old[2]||(period===old[2]&&Date.parse(vintage)<Date.parse(old[3])))){
          pending.push(watch)
          continue
        }
        rows.push({id:JSON.stringify(['metric',watch,revision]),watch,title:metrics[filter.metric].label,kind:'metric',
          when:snapshot.retrieved,before:old.slice(2).join(' · '),after:[period,vintage].join(' · '),
          evidence:[source.system,source.code],href:metricHref(filter)})
      }
      baseline[watch]=revision
    }
    if(Number.isFinite(incoming))observedAt[watch]=snapshot.retrieved
  }
  return {rows:mergeReminders([],rows),baseline,observedAt,pending:[...new Set(pending)]}
}
