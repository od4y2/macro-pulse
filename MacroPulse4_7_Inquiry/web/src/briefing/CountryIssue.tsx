import { useEffect, useRef } from 'react'
import { contributionSection } from './tradeContext.ts'
import { features } from '../shared/features.ts'
import { ExecutiveLabel } from '../shared/Executive.tsx'
import { ArrowUpRight, ScanSearch } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import type { Issue } from './countryIssues.ts'

function Sources({issue,refs}:{issue:Issue,refs:number[]}){
  const {zh}=useLanguage()
  return <div className="brCitations">
    {refs.map(ref=>{
      const [label,url]=issue.sources[ref-1]
      return <a key={ref} href={url} target="_blank" rel="noreferrer">
        {label[zh?0:1]}<ArrowUpRight size={13}/>
      </a>
    })}
  </div>
}

// All bars use the same zero point and units within one dated exhibit.
export function IssueLead({issue,country}:{issue:Issue,country:string}){
  const {zh}=useLanguage()
  const i=zh?0:1
  const {chart}=issue
  const values=chart.rows.map(([,value])=>value)
  const lo=Math.min(0,...values),hi=Math.max(0,...values)
  const scale=(v:number)=>(v-lo)*100/(hi-lo||1)
  const unit={pp:zh?' 个百分点':' pp',k:zh?' 千人':'k',m:zh?' 百万次':'m','%':'%'}[chart.unit]
  const format=(v:number)=>v<0?'−'+Math.abs(v)+unit:(lo<0?'+':'')+v+unit
  return <div className="brLead brIssue" data-graph="true">
    <div className="briefReading">
      <b>{features.A&&<><ExecutiveLabel/>　</>}{country}　/　{issue.period[i]}</b>
      <h2>{zh?issue.title[i].split(/(?<=，)/).map(part=><span key={part}>{part}</span>):issue.title[i]}</h2>
      <p>{issue.thesis[i]}</p>
      <span>{zh?'国别专题 · 外部统计资料，来源见各段下方':'Country feature · Based on dated releases cited below'}</span>
    </div>
    <figure className="brExhibit">
      <figcaption>{chart.caption[i]}</figcaption>
      {chart.rows.map(([label,v])=><div className="brExhibitRow" key={label[1]}>
        <span>{label[i]}</span><strong>{format(v)}</strong>
        <div aria-hidden="true">
          <i style={{left:scale(0)+'%'}}/>
          <div className={v<0?'brNegative':''} style={{left:Math.min(scale(v),scale(0))+'%',width:Math.abs(scale(v)-scale(0))+'%'}}/>
        </div>
      </div>)}
      <small>{chart.note[i]}</small>
      <Sources issue={issue} refs={[chart.source]}/>
    </figure>
  </div>
}

export function IssueSections({issue}:{issue:Issue}){
  const {zh}=useLanguage()
  const i=zh?0:1
  const year=/^#brief-net-exports-([0-9]{4})$/.exec(location.hash)?.[1]
  const target=year?contributionSection(issue,year):undefined
  const sectionRef=useRef<HTMLElement>(null)
  useEffect(()=>{
    if(!target)return
    const frame=requestAnimationFrame(()=>{
      const el=sectionRef.current
      if(!el||document.activeElement!==document.body)return
      el.focus({preventScroll:true})
      el.scrollIntoView({block:'center'})
    })
    return ()=>cancelAnimationFrame(frame)
  },[target])
  return <div className="brAngles brChapters">
    {issue.sections.map((section,index)=><section key={section.title[1]}
      {...target===section?{id:'brief-net-exports-'+year,tabIndex:-1,ref:sectionRef}:{}}>
      <h3><span>0{index+1}</span>{section.title[i]}</h3>
      <p>{section.body[i]}</p>
      <p>{section.reasoning[i]}</p>
      <Sources issue={issue} refs={section.refs}/>
    </section>)}
  </div>
}

export function IssueTest({issue}:{issue:Issue}){
  const {zh}=useLanguage()
  return <div className="brWatch brIssueTest">
    <h3><ScanSearch size={18}/>{zh?'什么会改变判断？':'What would change this view?'}</h3>
    <p>{issue.test[zh?0:1]}</p>
  </div>
}
