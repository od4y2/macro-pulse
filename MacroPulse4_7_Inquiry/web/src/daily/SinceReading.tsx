import {useEffect} from 'react'
import {useLanguage} from '../shared/Language.tsx'
import {dailyHref,sinceEvents,type Issue} from './dailyModel.ts'

const key='macropulse.daily.read.v1'
export function readingAnchor(){
  try{
    const id=localStorage.getItem(key)
    return id===null?null:/^\d{4}-\d\d-\d\d-\d{6}-[a-f0-9]{6}$/.test(id)&&Number.isFinite(Date.parse(id.slice(0,10)))?id:''
  }catch{return undefined}
}
export function SinceReading({issue,invalid,last}:{issue:Issue,invalid:boolean,last:string|null|undefined}){
  const {zh,tr}=useLanguage()
  const {edition,failed,readings}=issue
  // A successful HTTP response can contain only retained records after an outage.
  const readable=readings?.[0]?.edition===edition&&issue.entries.some(r=>!r.stale&&!r.warning&&
    issue.sources.some(s=>s.key===r.source&&s.status==='正常'&&s.count>0))
  useEffect(()=>{
    if(failed||invalid||!readable||edition!==issue.latest)return
    let id=0
    const mark=()=>{
      cancelAnimationFrame(id)
      if(document.visibilityState==='visible')id=requestAnimationFrame(()=>{id=requestAnimationFrame(()=>{
        if(document.visibilityState!=='visible'||!document.querySelector('.daily .editionOutcomes'))return
        const previous=readingAnchor()
        if(previous&&previous.slice(0,17)>=edition.slice(0,17))return
        try{localStorage.setItem(key,edition)}catch{/* Reading still works without persistence. */}
      })})
    }
    mark()
    document.addEventListener('visibilitychange',mark)
    return ()=>{cancelAnimationFrame(id);document.removeEventListener('visibilitychange',mark)}
  },[edition,failed,invalid,issue.latest,readable])
  if(invalid)return null
  const why=failed||!readings||!readable?(zh?'本期资料无法核实。':'Current edition unverified.'):
    last===undefined?(zh?'无法读取本机阅读记录。':'Local reading history unavailable.'):
    last===null?(zh?'尚无已读基线。':'No previous read on this device.'):
    !last?(zh?'上次阅读记录损坏。':'Invalid read marker.'):
    last===edition?(zh?'已读本期。':'Already read this issue.'):
    last.slice(0,17)>=edition.slice(0,17)?(zh?'缺少可比的早期阅读记录。':'No comparable earlier read.'):''
  if(why||!last||!readings)return <p className="notice" data-baseline="unknown">
    {zh?'本机上次阅读以来':'Since your last read here'} · {why}</p>
  const {partial,rows,revised}=sinceEvents(readings,last)
  const added=zh?'新增':'New',changed=zh?'修订':'Revised'
  return <div className="notice" data-since={rows.length}>
    <b>{zh?'本机上次阅读以来':'Since your last read here'} · {last.slice(0,10)}</b>{' '}
    {last.slice(0,10)===edition.slice(0,10)&&(zh?'同日不同刊次。':'Different editions on the same day. ')}
    {!readings.some(r=>r.edition===last)&&(zh?'上次已读超出可核范围，最多保留 31 刊。':'Last read outside the available archive of up to 31 editions. ')}
    {partial&&(zh?'资料有缺口，仅统计可核实版本。':'Partial archive. Verified versions only. ')}
    {partial&&!readings.some(r=>r.edition===last&&!r.incomplete)?
      (zh?'上次原刊不完整，无法确认变化。后续刊载可能包含已读版本。':'The earlier issue is incomplete. Changes unknown. Later reports may repeat previously read versions.'):
      partial&&!rows.length?(zh?'无法确认变化。':'Changes unknown.'):
      added+' '+(rows.length-revised)+' · '+changed+' '+revised}
    {rows.length>0&&<details>
      <summary>{zh?'逐条核对 · 新标签页打开原刊资料':'Review changes · original records open in a new tab'}</summary>
      {rows.map(({edition,entry:[source,id,,revision,fact]})=>
        <a key={edition+id} href={dailyHref(edition,'entry',id)} target="_blank" rel="noopener noreferrer">
          {edition.slice(0,10)} · {revision?changed:added} · {source} · {fact?tr(fact):id} ↗
        </a>)}
    </details>}
  </div>
}
