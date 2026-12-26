import { features } from '../shared/features.ts'
import { ExecutiveLabel } from '../shared/Executive.tsx'
import { useState } from 'react'
import { ArrowRight, Link2 } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import { Flag, EconomyOption } from '../shared/Flag.tsx'
import { ReferenceSeries } from '../explore/ReferenceSeries.tsx'
import { changeDirection, queryId, type Economy, type Snapshot } from '../shared/model.ts'
import { originalValue } from '../comparison/profileModel.ts'
import { topicCopy, topicReading, topicValue as value } from './topicReading.ts'
import { comparisonHref } from '../research/studyLinks.ts'
import { topicLink, topicSeries, type Topic, type TopicRow } from './topicModel.ts'
import './topic.css'

function Band({rows,field,index,label,unit,select,base=0}:{
  rows:TopicRow[],field:'a'|'b',index:number,label:string,unit:string,select:(index:number)=>void,base?:number
}){
  const {zh}=useLanguage()
  const tick=(n:number)=>value(n,unit==='%'?'%':'')
  const values=rows.flatMap(r=>r[field]??[])
  const min=Math.min(base,...values),max=Math.max(base,...values)
  const height=(n:number)=>100*(n-min)/(max-min||1)
  const current=rows[index][field]
  return <div className="topicBand" role="group" aria-label={label}>
    <div className="topicValue"><span>{label}</span>
      <strong data-direction={base?undefined:changeDirection(current)}>{current!=null&&current>0&&unit.startsWith(' ')?'+':''}{value(current,unit)}</strong>
    </div>
    <div className="topicBars">
      <div className="topicAxis"><small>{tick(max)}</small><small>{tick(min)}</small></div>
      <div className="topicBaseline" style={{bottom:height(base)+'%'}}/>
      {rows.map((r,i)=>{
        const n=r[field]
        const tip=r.year+' · '+label+' '+(n===null?(zh?'缺测':'Missing'):value(n,unit))
        return <button key={r.year} title={tip} aria-label={tip} aria-pressed={index===i}
          tabIndex={index===i?0:-1} onClick={()=>select(i)}
          onKeyDown={e=>{
            const k=e.key
            if(!['ArrowLeft','ArrowRight','Home','End'].includes(k))return
            e.preventDefault()
            const j=k==='Home'?0:k==='End'?rows.length-1:Math.min(rows.length-1,Math.max(0,i+(k==='ArrowLeft'?-1:1)))
            select(j)
            e.currentTarget.parentElement?.querySelectorAll('button')[j].focus({preventScroll:true})
          }}>
          {n===null?'—':<i data-direction={base?undefined:changeDirection(n)}
            style={{bottom:height(Math.min(base,n))+'%',height:Math.abs(height(n)-height(base))+'%'}}/>}
          <small>{r.year}</small>
        </button>
      })}
    </div>
  </div>
}

export default function TopicStudy({snapshot,economy,topic}:{snapshot:Snapshot,economy:Economy,topic:Topic}){
  const {zh,tr}=useLanguage()
  const [share,copy]=useState('')
  const {iso}=economy
  const rows=topicSeries(economy,topic)
  const params=new URLSearchParams(location.search)
  const index=params.has('year')?rows.findIndex(r=>String(r.year)===params.get('year')):rows.length-1
  const row=rows[index],previous=rows[index-1]
  const valid=row&&['year','story','country'].every(k=>params.getAll(k).length<=1)
  function change(country:string,year?:number){
    history.replaceState(history.state,'',topicLink(topic,country,year))
    copy('')
    window.dispatchEvent(new PopStateEvent('popstate'))
  }
  const select=(i:number)=>{if(i!==index)change(iso,rows[i].year)}
  const choose=<label className="storyCountry"><Flag iso={iso}/>
    <select value={iso} aria-label={zh?'选择经济体':'Economy'} onChange={e=>change(e.target.value)}>
      {snapshot.economies.map(e=><EconomyOption key={e.iso} iso={e.iso} name={tr(e.name)}/>)}
    </select></label>
  if(!valid)return <div className="topicControls">{choose}<p role="alert">{zh?'所选时期不可用。':'Selected period unavailable.'}</p>
    {!!rows.length&&<button onClick={()=>change(iso)}>{zh?'返回最新年份':'Use latest year'}</button>}</div>
  const {year,b}=row
  const link=location.origin+'/'+topicLink(topic,iso,year)
  const base=rows[0].year-1
  const prices=topic==='prices',rates=topic==='rates'
  const pp=zh?' 个百分点':' pp'
  const secondUnit=prices?'':pp
  const {title,labels,insight,calc,action}=topicCopy(topic,base,zh)
  const {text,conclusion}=topicReading(topic,row,previous,zh)
  const summary=features.A&&conclusion
  const example=rows.findIndex((r,i)=>i!==index&&r.a!=null&&(prices?
    i>0&&rows[i-1].a!=null&&r.a>0&&r.a<rows[i-1].a!:
    r.b!=null&&(rates?r.a<0&&r.b<=0:r.a>0&&r.b>=0)))
  const metric=prices?'cpi_inflation':rates?'policy_rate_international':'gdp_real_growth'
  const y=rates?'gdp_real_growth':'unemployment_rate'
  const trend=new URLSearchParams({page:'overview',country:iso,metric,range:'All'})
  const period=(yr:number)=>yr+(rates?'-12-01':'-01-01')
  const card=economy.cards.find(c=>c.indicator_id===metric)
  if([year-1,year].every(yr=>card?.points.some(p=>p.period===period(yr)&&p.value!=null))){
    trend.set('opt_interval',[year-1,year].map(period).join(','))
  }
  return <div className="topicStudy">
    {summary?<p className="topicQuestion">{title}</p>:<h1>{title}</h1>}
    <div className="topicControls">{choose}
      <select value={index} onChange={e=>select(Number(e.target.value))} aria-label={zh?'观测年':'Year'}>
        {rows.map((r,i)=><option key={r.year} value={i}>{r.year}</option>)}
      </select>
      <button onClick={async()=>{try{await navigator.clipboard.writeText(link);copy('ok')}catch{copy(link)}}}>
        <Link2 size={15}/>{share==='ok'?(zh?'已复制':'Copied'):(zh?'复制链接':'Copy link')}</button>
    </div>
    {share===link&&<input readOnly aria-label={zh?'专题链接':'Study link'} value={link} onFocus={e=>e.target.select()}/>}
    {summary&&<div className="topicExecutive"><ExecutiveLabel/><h1>{summary}</h1><p>{insight}</p></div>}
    <p className="topicFinding" aria-live="polite"><b>{year}</b>　{text}</p>
    <Band {...{rows,index,select}} label={labels[0]} field="a" unit={rates?pp:'%'}/>
    <Band {...{rows,index,select}} label={labels[1]} field="b" unit={secondUnit} base={prices?100:0}/>
    <ReferenceSeries batch={queryId(snapshot)} country={iso} metric={metric}/>
    <p>{!summary&&insight}
      {example>=0&&<button className="topicExample" onClick={()=>select(example)}>{zh?'看 '+rows[example].year+' 年的例子':'See '+rows[example].year}</button>}
    </p>
    <a className="topicExplore" href={'?'+trend}>{zh?'查看原始趋势':'Explore source series'}<ArrowRight size={15}/></a>
    <a className="topicExplore" href={comparisonHref(iso,{x:metric,y,start:String(base+1),end:String(rows.at(-1)!.year),annual:rates?'1':''})}>
      {action}<ArrowRight size={15}/>
    </a>
    <details>
      <summary>{zh?'复算、来源和缺测':'Calculation, sources and gaps'}</summary>
      <p>{calc}</p>
      <p>{year} · {labels[1]}　{value(b,secondUnit)}</p>
      {(prices?rows.slice(0,index+1):[row]).map(r=><div key={r.year}>
        {r.inputs.map(p=><p key={p.period+p.code}>{p.period.slice(0,7)} · {tr(economy.cards.find(c=>c.latest?.source.code===p.code)?.title??p.code)} · {p.provider} {p.code} · {originalValue(p.value)}% · {zh?'版本':'Vintage'} {p.vintage??'—'}</p>)}
        {(r.a==null||r.b==null)&&<p>{r.year} · {zh?'原值或连续期缺失':'Missing observation or broken sequence'}</p>}
      </div>)}
      <small>{snapshot.batch_id.slice(0,12)}</small>
    </details>
  </div>
}
