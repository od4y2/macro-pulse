import { useLanguage } from '../shared/Language.tsx'
import { useEffect, useRef } from 'react'
import { ArrowLeft, ArrowRight } from 'lucide-react'
import { useQuery } from '../shared/api.ts'
import { queryId, type Snapshot } from '../shared/model.ts'
import { useFields } from '../shared/route.ts'
import { SaveStudy } from './Review.tsx'
import { type Case, type Report } from './researchTypes.ts'
import { Files, Status, SourceAudit, collect } from './StudyDisplay.tsx'

import { caseCatalogs } from './caseCatalogs.ts'

type LibraryProps={
  country:string,snapshot:Snapshot,openCase:(id?:string)=>void,leave:()=>void,backLabel:string
}

export function CaseLibrary(props:LibraryProps){
  const {country,snapshot}=props
  const {zh}=useLanguage()
  const link=new URLSearchParams(location.search)
  const report=link.get('opt_report')
  const valid=link.getAll('country').length<=1&&(!link.has('country')||link.get('country')?.toUpperCase()===country)
  const cached=caseCatalogs.get(snapshot)
  const {data,error,loading}=useQuery<{cases:Case[]}>(valid&&!cached?'/api/research?country='+country+'&catalog=cases':null,queryId(snapshot))
  const cases=cached??data?.cases
  useEffect(()=>{if(data?.cases)caseCatalogs.set(snapshot,data.cases)},[data,snapshot])
  const last=useRef('')
  return <section className="mpLab caseLibrary" aria-label={zh?'案例库':'Cases'}>
    {!valid?<p role="alert">{zh?'请重新选择研究经济体。':'Choose a study economy.'}</p>:
      error||loading?<Status loading={loading} error={error}/>:
      cases&&<CasePage key={report===null?'index':'report'} {...props} cases={cases}
        detail={report!==null} last={last}/>}
  </section>
}

function CasePage({cases,detail,last,country,snapshot,backLabel,leave,openCase}:LibraryProps&{
  cases:Case[],detail:boolean,last:{current:string}
}){
  const {tr,zh}=useLanguage()
  const [selection,set]=useFields('report',['case','period','cutoff','base','lag'])
  const c=cases.find(r=>r.id===selection.case)
  const {data:d,error,loading}=useQuery<Report>(c?'/api/research?'+new URLSearchParams({...selection,country}):null,queryId(snapshot))
  const heading=useRef<HTMLHeadingElement>(null)
  useEffect(()=>{
    const card=!detail&&last.current?document.getElementById('case-'+last.current):null
    if(card){
      card.focus({preventScroll:true})
      card.scrollIntoView({block:'nearest'})
    }else{
      heading.current?.focus({preventScroll:true})
      window.scrollTo(0,0)
    }
  },[])
  if(!detail)return <>
    <button className="labReturn" onClick={leave}><ArrowLeft size={16}/>{backLabel}</button>
    <h2 ref={heading} tabIndex={-1}>{zh?'案例库':'Cases'}</h2>
    <p>{zh?'选择一个问题，查看数据来源、调整参数或下载报告。每个案例使用题目中的经济体。':
      'Choose a question to review sources, adjust settings or download the report. Each case uses the economies in its question.'}</p>
    <div className="caseGrid">{cases.map((r,i)=><button key={r.id} type="button" className="caseCard"
      id={'case-'+r.id} onClick={()=>{last.current=r.id;openCase(r.id)}}>
      <span><small>{String(i+1).padStart(2,'0')}</small>{tr(r.title)}<ArrowRight size={18}/></span>
      <span>{tr(r.question)}</span>
    </button>)}</div>
  </>
  return <>
    <button type="button" className="labReturn caseBack" onClick={()=>openCase()}>
      <ArrowLeft size={16}/>{zh?'返回案例库':'Back to cases'}</button>
    <h2 ref={heading} tabIndex={-1}>{c?tr(c.title):zh?'未找到这个案例':'Case unavailable'}</h2>
    {c&&<div className="labBox caseReports">
      <h3>{tr(c.question)}</h3>
      <form className="labInputs" key={c.id} onSubmit={event=>set({...collect(event),case:c.id})}>
        {c.id==='policymakers_knew' ? <>
          <label>{tr("Quarter start")}<input type="date" name="period" defaultValue={selection.period}/></label>
          <label>{tr("Public cutoff (UTC)")}<input type="date" name="cutoff" defaultValue={selection.cutoff}/></label>
        </> : c.id==='us_china_gdp' ?
          <label>{tr("Base year start")}<input type="date" name="base" defaultValue={selection.base}/></label> :
          <label>{tr("Calendar lag")}<input type="number" name="lag" min={0} max={120} defaultValue={selection.lag??(c.id==='rates_inflation'?1:0)}/></label>}
        <button className="secondary">{tr("Update report")}</button>
      </form>
      <Status loading={loading} error={error}/>
      {d && <SourceAudit data={d}/>}
      {d?.notice && <p role="status">{tr(d.notice)}</p>}
      {d && !d.notice && !loading && !error && <>
        <p>{tr("Report ·")} {tr("· Uses the economies named in the case")}</p>
        <code>report_id · {d.id}</code>
        <div className="labActions">
          <SaveStudy key={d.id} draft={{kind:'regression',question:tr(c.question),options:{country,...selection},
            route:'?'+new URLSearchParams({page:'research',country,opt_report:JSON.stringify(selection)}),
            version:{configuration:'case-1',report_id:d.id,report_type:'case',retrieved:snapshot.retrieved,
              batch_id:snapshot.batch_id,upstream:snapshot.revision??'unknown'}}}/>
        </div>
        <Files items={{[c.id+'.html']:d.html,[c.id+'.json']:d.json}}/>
        <iframe sandbox="" srcDoc={d.html} title={tr(c.title+' report')}/>
      </>}
    </div>}
  </>
}
