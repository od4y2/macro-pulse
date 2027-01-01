import { useLayoutEffect, useState } from 'react'
import { ArrowRight, Link2 } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import { Flag, EconomyOption } from '../shared/Flag.tsx'
import { ReferenceSeries } from '../explore/ReferenceSeries.tsx'
import { changeDirection, queryId, type Economy, type Snapshot } from '../shared/model.ts'
import { originalValue } from '../comparison/profileModel.ts'
import { deltaValue } from '../comparison/comparisonModel.ts'
import { topicCopy, topicReading, topicValue as value } from './topicReading.ts'
import { comparisonHref } from '../research/studyLinks.ts'
import { exceptions, growthPlan, growthPlot, topicLink, topicSeries, type Topic, type TopicRow } from './topicModel.ts'
import { TopicTable } from './TopicTable.tsx'
import { BackToChart } from './BackToChart.tsx'
import { SaveStudy } from '../workspace/SaveStudy.tsx'
import './topic.css'

type Chart={rows:TopicRow[],index:number,select:(index:number)=>void}
function move(e:React.KeyboardEvent<HTMLButtonElement>){
  const k=e.key
  if(!['ArrowLeft','ArrowRight','ArrowDown','ArrowUp','Home','End'].includes(k))return
  e.preventDefault()
  const el=e.currentTarget
  const buttons=Array.from(el.parentElement!.querySelectorAll('button'))
  const i=k==='Home'?0:k==='End'?buttons.length-1:buttons.indexOf(el)+(k==='ArrowLeft'||k==='ArrowUp'?-1:1)
  buttons[i]?.focus({preventScroll:true})
  buttons[i]?.click()
}
function Scatter({rows,index,select,points,fit,r,labels,unit}:Chart & ReturnType<typeof growthPlot> & {labels:string[],unit:string}){
  const {zh}=useLanguage()
  function axis(key:'x_value'|'y_value'){
    const list=points.map(p=>p[key])
    const lo=Math.min(...list),hi=Math.max(...list)
    return {lo,hi,at:(v:number)=>hi===lo?50:100*(v-lo)/(hi-lo)}
  }
  const x=axis('x_value'),y=axis('y_value')
  return <>
    <div className="topicFit" aria-live="polite">{rows[0].year}–{rows.at(-1)!.year} · n = {points.length}
      <small>{fit?(zh?'每点一年 · 虚线为线性拟合':'One dot per year · dashed linear fit'):
        (zh?'不足五对或无变异，不拟合':'No fit · fewer than five pairs or no variation')}</small>
      <b>r = {r?.toFixed(3)??'—'}</b></div>
    {!!points.length&&<div className="topicScatter" role="group" aria-label={labels.join(' × ')}>
      <span>Y · {labels[1]} ({unit.trim()})</span>
      <div>
        <span>{value(y.hi,'')}</span><span>{value(y.lo,'')}</span>
        {fit&&<svg aria-hidden="true" viewBox="0 0 100 100" preserveAspectRatio="none">
          <polyline points={fit.line.map(([a,b])=>x.at(a)+','+(100-y.at(b))).join(' ')}
            fill="none" stroke="currentColor" strokeWidth="1.6" strokeDasharray="6 4" vectorEffect="non-scaling-stroke"/>
        </svg>}
        {points.map(({i,x_value:a,y_value:b,x_period:t},j)=>{
          const tip=t+' · X '+labels[0]+' '+value(a,'%')+' · Y '+labels[1]+' '+value(b,unit)
          return <button key={t} onClick={()=>select(i)} aria-label={tip} title={tip} aria-pressed={index===i}
            tabIndex={index===i||!j&&(rows[index].a==null||rows[index].b==null)?0:-1} onKeyDown={move} style={{left:x.at(a)+'%',bottom:y.at(b)+'%'}}>
            {index===i&&<em style={{[x.at(a)>60?'right':'left']:'100%'}}>{t}</em>}
          </button>
        })}
      </div>
      <span className="topicFit">{value(x.lo,'%')}<span>X · {labels[0]} (%)</span>{value(x.hi,'%')}</span>
    </div>}
  </>
}

function Band({rows,field,index,label,unit,select,base=0,lag=0,active}:Chart & {
  field:'a'|'b',label:string,unit:string,base?:number,lag?:number,active?:boolean
}){
  const {zh}=useLanguage()
  const tick=(n:number)=>value(n,unit==='%'?'%':'')
  const values=rows.flatMap(r=>r[field]??[])
  const min=Math.min(base,...values),max=Math.max(base,...values)
  const height=(n:number)=>100*(n-min)/(max-min||1)
  const current=rows[index][field]
  return <div className="topicBand" role="group" aria-label={label} data-active={active}>
    <div className="topicValue"><span>{label}</span>
      <strong data-direction={base?undefined:changeDirection(current)}>{current!=null&&current>0&&unit.startsWith(' ')?'+':''}{value(current,unit)}</strong>
    </div>
    <div className="topicBars">
      <div className="topicAxis"><small>{values.length?tick(max):'—'}</small><small>{values.length?tick(min):'—'}</small></div>
      <div className="topicBaseline" style={{bottom:height(base)+'%'}}>
        {height(base)>18&&height(base)<82&&<small>{base}</small>}
      </div>
      {rows.map((r,i)=>{
        const n=r[field]
        const tip=r.year+(lag?' → '+(r.year+lag):'')+' · '+label+' '+(n===null?(zh?'缺测':'Missing'):value(n,unit))
        return <button key={r.year} title={tip} aria-label={tip} aria-pressed={index===i}
          tabIndex={index===i?0:-1} onClick={()=>select(i)} onKeyDown={move}>
          {n===null?'—':<i data-direction={base?undefined:changeDirection(n)} data-zero={n===base}
            style={{bottom:height(Math.min(base,n))+'%',height:Math.abs(height(n)-height(base))+'%'}}/>}
          <small>{r.year+lag}</small>
        </button>
      })}
    </div>
  </div>
}

export default function TopicStudy({snapshot,economy,topic,home,ask}:{ask:(q:string,example:string)=>void,snapshot:Snapshot,economy:Economy,topic:Topic,home?:boolean}){
  const {zh,tr}=useLanguage()
  const [share,copy]=useState('')
  const [origin,returnTo]=useState<{country:string,year:number,mode:boolean}>()
  const {iso}=economy
  const suffix=home?'&home=1':''
  const params=new URLSearchParams(location.search)
  const pinned=params.get('topicEnd')
  const alternate=params.get('topicMode')==='1'
  const rows=topicSeries(economy,topic,pinned==null?undefined:Number(pinned),undefined,alternate)
  const end=rows.at(-1)?.year
  const index=params.has('year')?rows.findIndex(r=>String(r.year)===params.get('year')):rows.length-1
  const row=rows[index],previous=rows[index-1]
  const details=()=>document.querySelector<HTMLDetailsElement>('.topicStudy>details')!
  function showSelected(){
    const panel=details().querySelector<HTMLElement>('.topicAudit')
    const selected=panel?.querySelector('tr[aria-current]')
    if(panel&&selected){
      panel.scrollTop+=selected.getBoundingClientRect().top-panel.getBoundingClientRect().top-panel.clientHeight/2
    }
  }
  const valid=row&&(!params.has('topicEnd')||pinned===String(end)&&pinned<=snapshot.retrieved.slice(0,4))&&
    (!params.has('topicMode')||alternate)&&['year','story','country','topicEnd','topicMode'].every(k=>params.getAll(k).length<=1)
  useLayoutEffect(()=>{
    const {topicBack,...rest}=history.state??{}
    if(!topicBack||!valid)return
    history.replaceState(rest,'')
    const link=document.getElementById(topicBack.id)
    if(topicBack.open)details().open=true
    if(link){link.focus({preventScroll:true});window.scrollTo(0,topicBack.top)}
  },[valid])
  function change(country:string,year?:number,mode=alternate){
    history.replaceState({...history.state,restoreCompare:undefined},'',topicLink(topic,country,year,year?end:undefined,mode)+suffix)
    copy('')
    window.dispatchEvent(new PopStateEvent('popstate'))
  }
  const select=(i:number)=>{if(i!==index)change(iso,rows[i].year)}
  const choose=<label className="storyCountry"><Flag iso={iso}/>
    <select value={iso} aria-label={zh?'选择经济体':'Economy'} onChange={e=>{
      returnTo(undefined)
      if(home&&(!params.size||params.get('story')==='home')){
        history.pushState({},'','?story=home&country='+e.target.value+(pinned?'&topicEnd='+pinned:''))
        copy('')
        window.dispatchEvent(new PopStateEvent('popstate'))
        return
      }
      change(e.target.value,valid?row.year:undefined)
    }}>
      {snapshot.economies.map(e=><EconomyOption key={e.iso} iso={e.iso} name={tr(e.name)}/>)}
    </select></label>
  if(!valid)return <div className="topicControls">{choose}<p role="alert">{zh?'所选时期不可用。':'Selected period unavailable.'}</p>
    <button onClick={()=>change(iso)}>{zh?'返回最新年份':'Use latest year'}</button></div>
  const {year,b}=row
  const link=location.origin+'/'+topicLink(topic,iso,year,end,alternate)+suffix
  const base=rows[0].year-1
  const prices=topic==='prices',rates=topic==='rates',growth=topic==='growth'
  const lag=alternate?2:1
  const pp=zh?' 个百分点':' pp'
  const secondUnit=prices?'':growth&&alternate?'%':pp
  const {title,labels,insight,calc,action,test,check}=topicCopy(topic,base,zh,alternate)
  const {text,conclusion}=topicReading(topic,row,row.conflict?undefined:previous,zh,alternate)
  const other=prices?rows:topicSeries(economy,topic,end,undefined,!alternate)
  const plot=growth?growthPlot(rows,iso):null
  const otherPlot=growth?growthPlot(other,iso):null
  const {n,count,hits,limit}=exceptions(topic,rows,growth&&alternate)
  const hikes=rates&&exceptions(topic,rows,false,true)
  // Same policy window and lag, preferring the current year. Keep every tie.
  const examples=hikes&&!origin&&!hikes.count?snapshot.economies.flatMap(e=>{
    const cases=exceptions('rates',topicSeries(e,topic,end,undefined,alternate),false,true).hits
    const target=cases.find(r=>r.year===year)??cases.at(-1)
    return target?[{e,t:target.year}]:[]
  }).sort((a,b)=>Number(b.t===year)-Number(a.t===year)||b.t-a.t||a.e.iso.localeCompare(b.e.iso)):[]
  const influence=plot?.fit?.rows
  const most=influence?.filter(p=>Math.abs(p.value)===Math.max(...influence.map(x=>Math.abs(x.value)))&&p.value)
  const targets=growth?[plot?.fit?.r,otherPlot?.fit?.r]:[b,other[index].b]
  if(alternate)targets.reverse()
  const [first,last]=targets
  const direction=(v:number)=>growth&&Math.abs(v)<.1?0:Math.sign(v)
  const audit={topic,rows,snapshot,iso,alternate,selected:year}
  const pending=rows.filter(r=>r.a==null||r.b==null)
  const future=pending.filter(r=>rates&&r.b==null&&!r.inputs[3]&&r.year+lag>=Number(snapshot.retrieved.slice(0,4)))
  const flat=rows.filter(r=>r.a!=null&&r.b!=null&&(rates?r.a===0:r.a>0&&r.b===0))
  const modes=prices?labels:growth?(zh?['失业率年差','失业率水平']:['Annual change','Unemployment level']):
    (zh?['滞后 1 年','滞后 2 年']:['Lag 1 year','Lag 2 years'])
  const comparisons=[false,true].map(mode=>{
    const current=mode===alternate,group=current?rows:other
    if(prices)return mode?value(b,''):value(row.a,'%')
    if(rates)return value(group[index].b,pp)+' · n = '+(current?n:exceptions(topic,group).n)
    const stats=current?plot:otherPlot
    return 'r = '+(stats?.r?.toFixed(3)??'—')+' · n = '+stats?.points.length
  })
  const metric=prices?'cpi_inflation':rates?'policy_rate_international':'gdp_real_growth'
  const y=rates?'gdp_real_growth':'unemployment_rate'
  const pair=comparisonHref(iso,growth?growthPlan(base+1,end!,alternate):{x:metric,y,start:String(base+1),end:String(end),annual:rates?'1':''})
  function remember(id:string){
    history.replaceState({...history.state,restoreCompare:undefined,topicBack:{id,top:window.scrollY,open:details().open}},'',link)
  }
  const trend=new URLSearchParams({page:'overview',country:iso,metric,range:'All'})
  const period=(yr:number)=>yr+(rates?'-12-01':'-01-01')
  const card=economy.cards.find(c=>c.indicator_id===metric)
  if([year-1,year].every(yr=>card?.points.some(p=>p.period===period(yr)&&p.value!=null))){
    trend.set('opt_interval',[year-1,year].map(period).join(','))
  }
  const jump=(r:TopicRow)=><button key={r.year} className="topicExample" aria-pressed={r===row}
    onClick={()=>select(rows.indexOf(r))}>{r.year}</button>
  const raw=(i:number)=>{
    const n=row.inputs[i]?.value
    return n==null?'—':Number(n.toFixed(5))+'%'
  }
  return <div className="topicStudy" data-home={home}>
    <div className="topicControls">{choose}
      <select value={index} onChange={e=>select(Number(e.target.value))} aria-label={zh?'观测年':'Year'}>
        {rows.map((r,i)=><option key={r.year} value={i}>{r.year}</option>)}
      </select>
      <button onClick={()=>{
        const table=details()
        table.open=true
        const method=table.querySelector('summary')!
        method.focus({preventScroll:true})
        method.scrollIntoView({block:'start'})
        showSelected()
      }}>{zh?'核对':'Verify'}</button>
      <button onClick={async()=>{try{await navigator.clipboard.writeText(link);copy('ok')}catch{copy(link)}}}>
        <Link2 size={15}/>{share==='ok'?(zh?'已复制':'Copied'):(zh?'复制链接':'Copy link')}</button>
    </div>
    {share===link&&<input readOnly aria-label={zh?'专题链接':'Study link'} value={link} onFocus={e=>e.target.select()}/>}
    <p className="topicQuestion"><button id="study-ask" data-ask={!row.conflict?JSON.stringify({country:iso,year,end,topic,mode:alternate,batch:snapshot.batch_id}):undefined} onClick={()=>ask('','quick')}>{zh?'提问':'Ask'} ↗</button>{title} · <span>{rows[0].year}–{end}</span>
      {home&&<span>　{zh?'本批读取 ':'Batch read '}{snapshot.retrieved.slice(0,10)}</span>}</p>
    <h1 tabIndex={-1}>{year}{zh&&rates&&conclusion?'':' · '}{zh&&conclusion?.includes('，')?conclusion.split('，').map((part,i)=><span key={i}>{part}{i===0?'，':''}</span>):conclusion??(zh?'当年资料不足':'Not enough data for this year')}</h1>
    <div className="topicMode" role="group" aria-label={title}>
      {modes.map((m,i)=><button key={i} aria-pressed={alternate===!!i}
        onClick={()=>change(iso,year,!!i)}>{m}<small>{comparisons[i]}</small></button>)}
    </div>
    <p className="topicFinding" aria-live="polite"><b>{year}</b>
      {rates&&' → GDP '+(year+lag-1)+'–'+(year+lag)}　{text}
      {prices&&(b==null?(zh?' 指数已断链。':' The index chain is broken.'):
        (zh?' 较 '+base+' 年累计变化 ':' Cumulative change since '+base+' · ')+value(b-100,'%'))}
      {rates&&<span>{year-1}-12 {raw(0)} → {year}-12 {raw(1)}<br/>GDP {year+lag-1} {raw(2)} → {year+lag} {raw(3)}</span>}
      {row.conflict&&(zh?' 来源、版本或口径冲突。':' Inconsistent source, vintage or definition.')}
    </p>
    {plot?<Scatter {...{rows,index,select,labels}} {...plot} unit={secondUnit}/>:<>
      <Band {...{rows,index,select}} label={labels[0]} field="a" unit={rates?pp:'%'} active={prices&&!alternate}/>
      <Band {...{rows,index,select}} label={labels[1]} field="b" unit={secondUnit} base={prices?100:0} lag={rates?lag:0} active={prices&&alternate}/>
    </>}
    <div className="topicDates" role="group" aria-label={zh?'按年份查看':'Inspect by year'}>
      {rows.map((r,i)=><button key={r.year} aria-pressed={i===index} tabIndex={i===index?0:-1}
        onClick={()=>select(i)} onKeyDown={move} aria-label={r.year+(rates?' → '+(r.year+lag):'')+' · '+labels[0]+' '+value(r.a,rates?pp:'%')+' · '+labels[1]+' '+value(r.b,secondUnit)}>
        {r.year}{rates&&<small>↓ {r.year+lag}</small>}
      </button>)}
    </div>
    <ReferenceSeries batch={queryId(snapshot)} country={iso} metric={metric}/>
    <div className="topicCases">{rows[0].year}–{end} · {prices?(zh?'相邻可比':'Adjacent comparisons'):(zh?'可比':'Comparable')} {n}
      {plot?.fit&&<b>{Math.abs(plot.r!)<.1?(zh?' · 线性相关接近零':' · Near-zero correlation'):
        plot.r!>0?(zh?' · 正相关':' · Positive correlation'):(zh?' · 负相关':' · Negative correlation')}</b>}
      {!prices&&first!=null&&last!=null&&<div className="topicSensitivity">
        {growth?(zh?'年差 → 水平（|r| < 0.1 视作近零）':'Change → level (|r| < 0.1 near zero)'):
          (zh?'后续增长变化 · 滞后 1 → 2 年':'Subsequent growth change · lag 1 → 2')}
        {' · '}{direction(first)===direction(last)?(zh?'方向不变':'Same direction'):(zh?'方向改变':'Direction changed')}
        {' · Δ'}{growth?'r ':''}{value(deltaValue(last,first),growth?'':pp)}
      </div>}
      {!!most?.length&&<div>{zh?'离均差乘积绝对值最大':'Largest absolute centred product'} {most.map(p=>jump(rows[p.row.i]))}</div>}
      {hikes&&<div>{zh?'净加息后增速未放缓':'Growth did not slow after a hike'} · <b>{hikes.count?hikes.hits.length+' / '+hikes.count:
        (zh?'没有可判断的加息样本':'No paired hikes to assess')}</b> {hikes.hits.map(jump)}
        {origin?<button className="topicExample returnExample" onClick={()=>{
          change(origin.country,origin.year,origin.mode);returnTo(undefined)
        }}>{(zh?'回到 ':'Return to ')+origin.country+' '+origin.year}</button>:
          examples.filter(c=>c.t===examples[0].t).map(({e,t})=><button key={e.iso} className="topicExample crossExample" onClick={()=>{
            returnTo({country:iso,year,mode:alternate});change(e.iso,t)
          }}>{(zh?'核对':'Check ')+tr(e.name)+' '+t}</button>)}
      </div>}
      <div>{test}{limit!=null&&' '+value(limit,'%')} · <b>
      {!n?(zh?'资料不足':'Insufficient data'):!count?(zh?'未发生前项':'No qualifying event'):
        hits.length+' / '+count+(!hits.length&&prices?(zh?' · 未找到':' · None found'):'')}</b>{' '}
      {hits.map(jump)}</div>
      {(rates||growth&&!alternate)&&<div>{rates?(zh?'政策利率不变':'Unchanged policy rate'):(zh?'增长且失业率不变':'Growth with flat unemployment')} · {flat.length} {flat.map(jump)}
        {rates&&<> · {zh?'后续增速持平':'Unchanged subsequent growth'} {rows.filter(r=>r.a!=null&&r.b===0).length}</>}</div>}
      {rates&&<small>{zh?'两种滞后可能覆盖不同政策年。':'The lags may cover different policy years.'}</small>}
      {!!future.length&&<div>{zh?'增长全年值未到期':'Annual growth not yet due'} · {future.map(r=>r.year+lag).join(', ')}</div>}
      {!!pending.length&&<div>{zh?'缺值、口径冲突或断链':'Missing, inconsistent or unlinked'} · {pending.map(jump)}</div>}
      <button className="topicExample topicLatest" onClick={()=>{returnTo(undefined);change(iso)}}>{zh?'最新十年':'Latest decade'}</button>
    </div>
    <p>{insight} {check}</p>
    <SaveStudy {...audit}/>
    <a className="topicExplore" id="topic-source" onClick={()=>remember('topic-source')} href={'?'+trend}>{zh?'查看原始趋势':'Explore source series'}<ArrowRight size={15}/></a>
    <a className="topicExplore" id="topic-pair" onClick={()=>remember('topic-pair')} href={pair+'&pairRef='+snapshot.batch_id+(growth?'&topicEnd='+end+(alternate?'&topicMode=1':''):'')}>
      {action}{growth&&' · '+modes[Number(alternate)]}<ArrowRight size={15}/>
    </a>
    <details onToggle={e=>{if(e.currentTarget.open)showSelected()}}>
      <summary>{zh?'核对本题 · 逐年原表、来源与缺测':'Verify this question · annual inputs, sources and gaps'}</summary>
      <BackToChart/>
      <p>{calc}</p>
      <TopicTable {...audit}/>
      <p>{year} · {labels[1]}　{value(b,secondUnit)}</p>
      {(prices?rows.slice(0,index+1):[row]).map(r=><div key={r.year}>
        {r.inputs.map(p=>p&&<p key={p.period+p.code}>{p.period.slice(0,7)} · {tr(economy.cards.find(c=>c.latest?.source.code===p.code)?.title??p.code)} · {p.provider} {p.code} · {originalValue(p.value)}% · {zh?'版本':'Vintage'} {p.vintage??'—'}</p>)}
        {(r.a==null||r.b==null)&&<p>{r.year} · {zh?'原值或连续期缺失':'Missing observation or broken sequence'}</p>}
      </div>)}
    </details>
  </div>
}
