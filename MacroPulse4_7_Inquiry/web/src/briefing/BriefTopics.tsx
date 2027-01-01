import { ExecutiveLabel } from '../shared/Executive.tsx'
import { features as preview } from '../shared/features.ts'
import { hosted } from '../shared/runtime.ts'
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import { Loading } from '../shared/Loading.tsx'
import { useQuery } from '../shared/api.ts'
import { queryId, type Filter, type Snapshot, type Metric } from '../shared/model.ts'
import { Crosshair, usePlotWindow } from '../charts/PlotWindow.tsx'
import { tradeContext } from './tradeContext.ts'
import { useBriefReturn } from './useBriefReturn.ts'
import { IssueSections, IssueTest } from './CountryIssue.tsx'
import type { Issue } from './countryIssues.ts'
import { guideHref } from '../research/guideRoute.ts'
import type { Subject } from '../research/researchSubjects.ts'
import { Flag } from '../shared/Flag.tsx'

const subjects={
  growth:['经济增长','Growth'],prices:['通胀','Prices'],rates:['政策利率','Rates'],
  fiscal:['财政','Fiscal policy'],trade:['进出口','Trade'],population:['人口','Population'],
  structure:['数字金融','Digital finance'],jobs:['就业','Jobs']
}
// Follow-up questions link to the analysis without repeating the findings.
const leads:Record<string,(keyof typeof subjects)[]>={
  CHN:['growth','prices','population'], USA:['growth','prices','rates'],
  JPN:['prices','fiscal','population'], DEU:['growth','trade','prices'],
  GBR:['population','prices','rates'], BRA:['trade','growth','rates'],
  KOR:['trade','population','structure'], IND:['growth','structure','prices'],
  MEX:['trade','structure','population'], ZAF:['growth','rates','fiscal']
}
const features={feature:['国别专题','Country feature'],consumption:['家庭消费','Consumption'],industry:['产业观察','Industry']}
type Series={label:string,unit:string,source:string,version:string,points:[string,number][]}
  & ({metric:Metric,subject?:never}|{metric?:never,subject:Subject})
const seriesId=(s:Series)=>s.metric??s.subject!
type Reading={title:string,finding:string,limit:string,watch:string}
type Note=Reading&{context:string,method:string,series:Series[],input_id:string,reading?:Reading,
  comparison?:{years:string[],rows:number[][],difference:string,method:string}}
type Report={can_interpret?:boolean,country:string,batch:string,feature?:Issue,topics:Record<string,Note>[],
  collections:Record<string,Record<string,number[]>>}
const StoryContext=createContext<{issue?:Issue,topic:string}>({topic:'feature'})
export const useBrief=()=>useContext(StoryContext)

function number(value:number){
  return value.toLocaleString('en-US',{maximumSignificantDigits:5})
}

function SeriesPlot({series}:{series:Series}){
  const {points,unit,label}=series
  const zoom=usePlotWindow(points.length)
  const {lo,hi,cursor}=zoom
  const values=points.map(p=>p[1])
  const high=Math.max(...values),low=Math.min(...values)
  const time=points.map(([period])=>Date.parse(period+'-01'+(period.length===4?'-01':'')))
  const labelWidth=Math.max(number(high).length,number(low).length)*6.5+8
  const x=(i:number)=>lo===hi?160:labelWidth+(time[i]-time[lo])*(307-labelWidth)/(time[hi]-time[lo])
  const y=(i:number)=>high===low?60:14+(high-values[i])*91/(high-low)
  const visible=points.slice(lo,hi+1)
  const survey=series.metric==='digital_payments_made_pct'||series.metric==='account_ownership_pct'
  const read=(i:number)=>points[i][0]+' · '+number(values[i])+' '+unit
  return <figure className="brSeries">
    <figcaption>{label}<strong>{read(cursor)}</strong></figcaption>
    {hi>lo&&<>
      <svg viewBox="0 0 320 132" {...zoom.slider(label,read(cursor),x)}>
        {(high===low?[60]:[14,105]).map(v=><g key={v}>
          <path d={'M'+labelWidth+' '+v+'H307'} stroke="currentColor" opacity=".2"/>
          <text x="0" y={v+4}>{number(v===14?high:low)}</text>
        </g>)}
        {!survey&&<polyline points={visible.map((_,i)=>x(i+lo)+','+y(i+lo)).join(' ')}
          stroke="currentColor" strokeWidth="2" strokeLinejoin="round" fill="none"/>}
        <Crosshair x={x(cursor)} y={null} top={8} bottom={110} left={13} right={307}/>
        {visible.map(([p],i)=><circle key={p} cx={x(i+lo)} cy={y(i+lo)} r={i+lo===cursor?5:3} fill="currentColor"/>)}
        <text x={labelWidth-6} y="128">{points[lo][0]}</text>
        <text x="312" y="128" textAnchor="end">{points[hi][0]}</text>
      </svg>
      {zoom.controls(i=>points[i][0])}
    </>}
    <small>{series.source} · {series.version}</small>
  </figure>
}

function Analysis({note,filter,batch,topic,canAsk}:{note:Note,filter:Filter,batch:string,topic:string,canAsk:boolean}){
  const {zh}=useLanguage()
  const {country}=filter
  const scope=JSON.stringify([location.search,batch,country,topic,note.input_id])
  const {index,select:pick,details,article,leave}=useBriefReturn(scope,note.series.map(seriesId))
  const {issue}=useBrief()
  const trade=topic==='trade'?tradeContext(country,note.series,issue,zh):undefined
  const chosen=note.series[index]
  const [online,setOnline]=useState<{reading:Reading,refs:number[]}>()
  const [pending,wait]=useState('')
  const view=online?.reading??note.reading
  const table=note.comparison
  async function ask(){
    if(pending)return
    const lang=zh?'zh':'en'
    wait(zh?'正在分析…':'Analysing…')
    try{
      const r=await fetch('/api/brief-topics/analysis?'+new URLSearchParams({country,topic,lang}),{
        method:'POST',redirect:'error',cache:'no-store',signal:AbortSignal.timeout(45000),
        headers:{'X-MacroPulse-Intent':'interpret-once','X-MacroPulse-Batch':batch,'X-MacroPulse-Report':note.input_id}
      })
      const d=await r.json(),a=d.ai
      if(!r.ok||d.batch!==batch||d.country!==country||d.topic!==topic||d.lang!==lang||d.input_id!==note.input_id)throw Error()
      if(a?.state==='limit'){
        wait(zh?'本经济体今日的新生成额度已用完，明天北京时间零点恢复。原文仍可查看。':'New requests for this economy resume at midnight Beijing time. The report is still available.')
        return
      }
      if(a?.state==='busy'){
        wait(zh?'这一版正在生成，请稍后重开专题查看。':'In progress. Reopen the topic shortly to see the result.')
        return
      }
      if(a?.state!=='completed'||!['title','finding','limit','watch'].every(k=>typeof a.reading[k]==='string'&&a.reading[k].trim())||
        !Array.isArray(a.refs)||a.refs[0]!==0||a.refs.some((i:number)=>!Number.isInteger(i)||!note.series[i]))throw Error()
      setOnline(a)
    }catch{
      wait(zh?'未取得可核对的分析。已保留原文，未重试。':'No verifiable analysis. Kept the original without retrying.')
    }
  }
  function download(){
    const url=URL.createObjectURL(new Blob([JSON.stringify({country,batch,topic,...note,online},null,2)],{type:'application/json'}))
    const a=document.createElement('a')
    a.href=url
    a.download=['MacroPulse',country,topic,batch.slice(0,12)].join('-')+'.json'
    a.click()
    setTimeout(()=>URL.revokeObjectURL(url),1000)
  }
  return <article className="brPanel brTopic" ref={article} onClickCapture={leave}>
    <div className="brAnalysis">
      <div className="brAngles">
        <div>
          {preview.A&&<ExecutiveLabel/>}
          {view&&<small className="brTag">{online?'Qwen · '+(zh?'待核对':'Unreviewed'):zh?'AI 解读 · 按本批数据预先撰写':'AI analysis · Prepared for this snapshot'}</small>}
          <h2 tabIndex={-1}>{view?.title??note.title}</h2>
        </div>
        <p>{view?.finding??note.finding}</p>
        {trade?.pace&&<p className="brPace"><strong>{zh?'按原值复算':'From the underlying series'} · </strong>{trade.pace}</p>}
        {!view&&<p>{note.context}</p>}
        <h3>{zh?'还要考虑什么？':'What complicates this?'}</h3>
        <p>{view?.limit??note.limit}</p>
        {trade?.cited&&<div className="brCitations">
          <a data-br-link="contribution" href={'?'+new URLSearchParams({...filter,page:'briefing',opt_brief:'feature'})+'#brief-net-exports-'+trade.year}>
            {zh?trade.year+' 年净出口对经济增长的贡献 · 国别专题所引国家统计局公报':
              'Net exports’ contribution to GDP growth in '+trade.year+' · NBS communiqué in the country feature'} ↗
          </a>
        </div>}
        <h3>{zh?'什么会改变判断？':'What would change this view?'}</h3>
        <p>{view?.watch??note.watch}</p>
        {online&&<small>{online.refs.map(i=>note.series[i].label).join(' · ')}</small>}
      </div>
      {chosen&&<div className="brChart">
        {note.series.length>1&&<div className="brMeasures">{note.series.map((s,i)=>
          <button key={s.label} onClick={()=>pick(i)} aria-pressed={i===index}>{s.label}</button>)}</div>}
        <SeriesPlot key={index} series={chosen}/>
        {table&&<div className="brDetails">
          <table className="brGrowth"><thead><tr><th>{zh?'年增速':'Growth'}</th>{table.years.map(y=><th key={y}>{y}</th>)}<th>{zh?'变化':'Change'}</th></tr></thead>
            <tbody>{table.rows.map((row,i)=><tr key={i}>
              <th scope="row">{(zh?['实际 GDP','人口','人均产出']:['Real GDP','Population','Per capita'])[i]}</th>
              {row.map((v,j)=><td key={j}>{v>0&&j===2?'+':''}{v.toFixed(2)}{j!==2?'%':''}</td>)}
            </tr>)}</tbody></table>
          <small>{zh?'变化单位为百分点，按原值计算。':'Changes in percentage points, before rounding.'} {table.difference}</small>
        </div>}
      </div>}
    </div>
    {canAsk&&chosen&&!online&&<div className="brAiHeading" role="status">
      {pending||(hosted?<><p>{zh?'免费，无需注册。每个经济体每天可新生成一次要点或解读。点击仅将本专题公开序列发给阿里云百炼，费用由本站承担。同一专题、版本和语言共享结果。':'Free, no account needed. One new selection or analysis per economy per day. Only public series go to Alibaba Cloud Model Studio. MacroPulse pays. Results are shared by topic, edition and language.'}</p>
      <button className="brAiGenerate" onClick={ask}>{zh?'免费获取 AI 解读':'Get free AI analysis'}</button></>:<>
        <p>{zh?'仅向百炼发送本专题公开序列，可能计费。':'Send public series to Bailian. Charges may apply.'}</p>
        <button className="brAiGenerate" onClick={ask}>{zh?'确认让千问分析一次':'Confirm one Qwen analysis'}</button>
      </>)}
    </div>}
    {view&&<details className="brDetails brMath" {...details('math')}>
      <summary>{zh?'核对计算与口径':'Check the calculation'} <span aria-hidden="true">⌄</span></summary>
      <p>{note.finding}</p><p>{note.context}</p><p>{note.limit}</p>
    </details>}
    <div className="brMethod"><h3>{zh?'计算方法':'Calculation'}</h3><p>{table?.method} {note.method}</p></div>
    {chosen&&<>
      <div className="brLinks">
        <button onClick={download}>{zh?'下载本专题与原值':'Download topic and inputs'} ↓</button>
        {topic==='fiscal'&&!['IND','KOR'].includes(country)&&<a data-br-link="debt" href={guideHref({topic:'reference',subject:'debt',country,window:'latest'})}>
          {zh?'查看季度债券和贷款占比':'Quarterly debt securities and loans'} ↗</a>}
        <small>{zh?'快照批次':'Snapshot'} {batch.slice(0,12)} · {zh?'各表版本单列，不能据此回推历史可见时间。':'Series versions do not establish historical availability.'}</small>
      </div>
      {note.series.map(s=>{
        const href=s.metric?'?'+new URLSearchParams({...filter,metric:s.metric,page:'provenance'}):
          guideHref({topic:'reference',subject:s.subject,window:'annual',country})
        const id=seriesId(s)
        return <details className="brDetails" key={id} {...details(id)}>
          <summary>{zh?'核对原值':'Check values'} · {s.label} · {s.unit} <span aria-hidden="true">⌄</span></summary>
          <small>{s.source} · {s.version}</small>
          <table><tbody>{s.points.map(([time,value])=><tr key={time}>
            <th scope="row">{s.source==='MOF'?'FY ':''}{time}</th><td>{value} {s.unit}</td>
          </tr>)}</tbody></table>
          <div className="brLinks"><a data-br-link={'source-'+id} href={href}>{s.metric?(zh?'数据溯源':'Provenance'):(zh?'查看原表':'Open source table')} ↗</a>
            {s.metric&&<a data-br-link={'trend-'+id} href={'?'+new URLSearchParams({...filter,metric:s.metric})}>{zh?'查看完整趋势':'Full trend'} ↗</a>}
          </div>
        </details>
      })}
    </>}
  </article>
}

// Only reuse a successful local read for this exact snapshot and country.
// Switching topics and languages must not repeat the preview POST.
const reports=new Map<string,Report>()
export function BriefTopics({snapshot,filter,children}:{snapshot:Snapshot,filter:Filter,children:ReactNode}){
  const {zh,tr}=useLanguage()
  const lang=zh?0:1
  const {country}=filter
  const batch=queryId(snapshot)
  const key=batch+'/'+country
  const [saved]=useState(()=>reports.get(key))
  const [retry,setRetry]=useState(false)
  const {data,error,loading}=useQuery<Report>(saved?null:'/api/brief-topics?country='+country,batch,Number(retry))
  const result=saved??data
  const report=result?.country===country&&result.batch===snapshot.batch_id&&
    result.collections&&result.topics?.length===2&&result.topics.every(set=>
      Object.keys(subjects).every(id=>Array.isArray(set[id]?.series)))?result:null
  useEffect(()=>{
    if(report){
      if(reports.size>=10)reports.delete(reports.keys().next().value!)
      reports.set(key,report)
    }
  },[key,report])
  // Older bookmarks and Back entries retain their original filters.
  const requested=new URLSearchParams(location.search).get('opt_brief')
  const param=!requested||requested==='summary'?'feature':requested
  const valid=Object.hasOwn(subjects,param)||Object.hasOwn(features,param)
  const topic=loading?'loading':valid&&report?param:'feature'
  const active=report?.topics[lang][topic]
  const collection=report?.collections[topic]
  const issue=report?.feature
  const chapters=collection?.[country]
  const name=(iso:string)=>tr(snapshot.economies.find(e=>e.iso===iso)?.name??iso)
  const href=(opt_brief:string,iso=country)=>'?'+new URLSearchParams({...filter,country:iso,page:'briefing',opt_brief})
  return <StoryContext.Provider value={{issue,topic}}>
    {loading?<Loading kind="article" label={zh?'正在整理本国数据与专题…':'Preparing country evidence…'}/>:!report?
      <p className="notice" role="alert">{error?tr(error):(zh?'专题批次无法核对。':'Unverified topic batch.')} {zh?'下方保留快照分析。':'Snapshot analysis remains below.'} <button className="secondary" onClick={()=>setRetry(r=>!r)}>{zh?'重试':'Retry'}</button></p>:
      <>
        <div className="brMenu" role="group" aria-label={zh?'简报主题':'Briefing topics'}>
          <div className="brSubjects">
            {Object.entries(subjects).map(([id,labels])=>{
              const series=report.topics[lang][id].series[0]
              const point=series?.points.at(-1)
              return <a key={id} href={href(id)} aria-current={id===topic?'page':undefined}>
                <b>{labels[lang]}</b><small>{point?(series.source==='MOF'?'FY ':'')+point[0]:(zh?'暂无数据':'No data')}</small>
              </a>
            })}
          </div>
          <div className="brFeatures">
            {Object.entries(features).map(([id,labels])=>{
              const unavailable=id!=='feature'&&!report.collections[id]?.[country]?.length
              return <a key={id} href={href(id)} aria-current={id===topic?'page':undefined}
                onClick={e=>{if(id===topic&&!e.metaKey&&!e.ctrlKey&&!e.shiftKey&&!e.altKey)e.preventDefault()}}>
                {labels[lang]}
                {unavailable&&<small>{zh?name(country)+'暂无':'No '+country+' coverage'}</small>}
              </a>
            })}
          </div>
        </div>
        {!valid&&<p role="alert">{zh?'没有这个主题，已显示国别专题。':'Unknown topic. Showing the country feature.'}</p>}
        {active&&<Analysis key={key+topic+lang+active.input_id} canAsk={!!report.can_interpret&&!snapshot.cached&&(hosted||!snapshot.frozen)} note={active} topic={topic} filter={filter} batch={batch}/>}
        {collection&&<article className="brPanel brCollection">
          <div className="brTag">{zh?'有原刊依据的经济体':'Economies with cited coverage'}</div>
          <div className="brFeatures">{Object.keys(collection).map(iso=>
            <a href={href(topic,iso)} key={iso} aria-current={iso===country?'page':undefined}><Flag iso={iso}/>{name(iso)}</a>)}</div>
          {chapters&&issue?<><small>{name(country)} · {issue.period[lang]} · {zh?'独立原刊资料，不计入指标核对':'Dated releases outside the indicator audit'}</small>
            <IssueSections issue={{...issue,sections:chapters.map(i=>issue.sections[i])}}/>
            <IssueTest issue={issue}/>
            <a className="secondary" href={href('feature')}>{zh?'阅读完整专题':'Full feature'} ↗</a></>:
            <p>{name(country)} · {zh?'尚无这一主题的独立原刊证据。可选择上方已覆盖的经济体。':'No cited feature on this topic. Select a covered economy above.'}</p>}
        </article>}
      </>}
    {children}
    {topic==='feature'&&report&&leads[country]&&<section className="brRelated">
      <h3>{zh?'延伸阅读':'Further reading'}</h3>
      {leads[country].map(id=>{
        const note=report.topics[lang][id]
        const series=note.series[0]
        const period=series?.points.at(-1)?.[0]
        return period&&<a key={id} href={href(id)}>
          <small>{subjects[id][lang]} · {series.source==='MOF'?'FY ':''}{period}</small>
          <strong>{note.reading?.title??note.title}</strong><span aria-hidden="true">↗</span>
        </a>
      })}
    </section>}
  </StoryContext.Provider>
}
