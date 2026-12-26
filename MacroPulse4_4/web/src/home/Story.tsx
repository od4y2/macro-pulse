import { DefaultPage } from './DefaultPage.tsx'
import { localFrozen, snapshotLabel } from '../shared/runtime.ts'
import { Markets, MacroBoard } from './MacroBoard.tsx'
import { Flag, EconomyOption } from '../shared/Flag.tsx'
import { FactorReturn } from '../research/factors/FactorReturn.tsx'
import { WeeklyLink } from '../workspace/WeeklyReview.tsx'
import { lazy, Suspense, useLayoutEffect, useRef, useState } from 'react'
import { ArrowRight, Check, ChartNoAxesCombined, ChevronLeft, ChevronRight, Link2 } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import { useQuery } from '../shared/api.ts'
import { features } from '../shared/features.ts'
import { changeDirection, dateLabel, metrics, queryId, readingDirection, suffix, type Economy, type Snapshot } from '../shared/model.ts'
import { coreCards } from '../explore/metricIndex.ts'
import { Change, SymbolMark } from '../explore/Overview.tsx'
import { LaborFigure } from './LaborFigure.tsx'
import { jobsAnswer, JobsValues, JobsAvailable, JobsFinding, JobsIssues, StoryReading, type JobsData } from './JobsReading.tsx'
import { directionSummary, headlinePrompt } from './jobsSummary.ts'
import { adjacentPair, matchesJobs, type JobsWindow } from './jobsWindow.ts'
import type { Labor } from '../workspace/judgment.ts'
import { homeStory, topics, studyInput, jobTrendHref, laborWindow, markRead, rememberStory, storyHref, verifyHref, pointDelta as points } from './storyRoute.ts'

const TopicStudy=lazy(()=>import('./Topic.tsx'))

function SameScale({d}:{d:Labor}){
  const {zh}=useLanguage()
  const rows=[{label:zh?'总体':'Total',v:d.changes.headline},{label:zh?'青年':'Youth',v:d.changes.youth}]
  const limit=Math.max(...rows.map(r=>Math.abs(r.v)))||1
  return <details><summary>{zh?'用相同刻度比较两组变化':'Compare changes on one scale'} · {d.year-1}–{d.year}</summary>
    <p>{zh?'中线为零，左侧下降，右侧上升。':'Zero is in the centre. Decreases extend left, increases right.'}</p>
    {rows.map(({label,v})=><div className="deltaPair" key={label} data-direction={changeDirection(v)}>{label}
      <span aria-hidden="true"><i style={{left:(50+Math.min(v,0)*50/limit)+'%',width:(Math.abs(v)*50/limit)+'%'}}/></span>
      <b>{v>0?'+':v<0?'−':''}{points(v)} {zh?'个百分点':'pp'}</b>
    </div>)}
  </details>
}

function KeyReadings({economy,cached}:{economy:Economy,cached:boolean}){
  const {tr,zh}=useLanguage()
  const href='?page=overview&country='+economy.iso
  const cards=coreCards(economy.cards)
  if(!cards.length)return null
  return <section className="keyReadings" aria-labelledby="key-readings">
    <div className="between">
      <h2 id="key-readings">{tr(economy.name)} · {cached?(zh?'缓存读数':'Saved readings'):zh?'最新指标':'Latest indicators'}</h2>
      <a href={href+'&catalog=1'}>{zh?'查看全部指标':'All indicators'}<ArrowRight size={15}/></a>
    </div>
    <div className="keyReadingGrid">
      {cards.map(c=>{
        const l=c.latest!
        return <a key={c.indicator_id} href={href+'&metric='+c.indicator_id} className="readingLink">
          <span className="keyLabel"><SymbolMark metric={c.indicator_id}/>{tr(metrics[c.indicator_id].label)}<ChevronRight size={15}/></span>
          <span className="keyValue"><b data-direction={readingDirection(c.indicator_id,l.value)}>{l.value_display}{suffix(l.unit)}</b><time dateTime={l.period}>{tr(dateLabel(l.period,l.frequency))}</time></span>
          <span className="keyChange">{zh?'较上期':'Change'} <Change card={c}/></span>
        </a>
      })}
    </div>
  </section>
}

export function Story({snapshot,onRead,loading:fetching}:{snapshot:Snapshot,loading?:boolean,onRead:(href:string)=>void}){
  const {zh,tr}=useLanguage()
  const params=new URLSearchParams(location.search)
  const {country,year,path}=studyInput(params,snapshot.economies)
  const topic=homeStory(params)??'jobs'
  const jobs=topic==='jobs'
  const findings=jobs&&features.A
  const [revealed,reveal]=useState(params.get('layout')!=='partial')
  const [share,copy]=useState('')
  const economy=snapshot.economies.find(e=>e.iso===country)
  const name=economy?.name
  const headline=economy?.cards.find(c=>c.indicator_id==='unemployment_rate')?.latest
  const latest=headline?.period.slice(0,4)
  const valid=!!path
  const topicYears={...history.state?.topicYears}
  if(valid)topicYears[topic+'-'+country]=jobs||params.has('year')?year:undefined
  function tabHref(key:typeof topics[number]){
    const iso=economy?.iso??'CHN'
    const selected=topicYears[key+'-'+iso]
    return '?story='+key+'&country='+iso+(Number.isInteger(selected)?'&year='+selected:'')
  }
  const windowed=!!(jobs&&path&&localFrozen(snapshot))
  const query=useQuery<JobsWindow>(jobs?path:null,queryId(snapshot),0,windowed)
  const prior=useRef<JobsWindow|null>(null)
  const mismatch=query.data&&!matchesJobs(query.data,snapshot,country,year)
  const error=mismatch?'Request failed. Check your selection.':query.error
  useLayoutEffect(()=>{
    if(!windowed||error||fetching)prior.current=null
    else if(query.data)prior.current=query.data
  },[windowed,error,fetching,query.data])
  const d=error?null:query.loading&&!fetching&&windowed?adjacentPair(prior.current,snapshot,country,year):query.data
  const loading=query.loading&&!d
  // Partial layout can show the headline, but only a revealed pair counts as read.
  const complete=d&&!d.issues.length&&d.inputs.length===4?d:null
  const reading=revealed?complete:null
  const confirmed=query.loading?null:reading
  // A failed read must not relabel or export a previous year as the new one.
  const lastReading=useRef<JobsData|null>(null)
  const previous=error&&valid&&revealed?lastReading.current:null
  const trend=jobs&&valid&&revealed?jobTrendHref(country,year,Number(latest??year)):''
  const latestPair=d?.latest_year
  const lastYear=Math.max(laborWindow.last,latestPair??0)
  const [revision,setRevision]=useState(false)
  // Seeing a frozen answer counts even if the user leaves before confirmation.
  useLayoutEffect(()=>{
    if(reading)markRead(reading.country,reading.year)
  },[reading?.country,reading?.year])
  useLayoutEffect(()=>{
    if(!confirmed||confirmed===lastReading.current)return
    lastReading.current=confirmed
    onRead(rememberStory(confirmed.country,confirmed.year))
    try{
      const key='macropulse.reading.jobs.'+country+'.'+year
      const id=JSON.stringify(confirmed.inputs.map(r=>[r.value,r.vintage]))
      const prev=localStorage.getItem(key)
      setRevision(!!prev&&prev!==id)
      localStorage.setItem(key,id)
    }catch{setRevision(false)}
  },[confirmed,onRead])
  function choose(y:number,iso=country){
    const url=storyHref(iso,y)+(params.get('layout')==='partial'?'&layout=partial':'')
    history.replaceState(history.state,'',url)
    copy('')
    window.dispatchEvent(new PopStateEvent('popstate'))
  }
  const storyURL=location.origin+'/'+storyHref(country,year)
  const local=['localhost','127.0.0.1','[::1]'].includes(location.hostname)
  const linkHint=local?(zh?'复制本机链接，仅在这台设备运行服务时可用':'Copy link for this device while the service is running'):(zh?'复制专题链接':'Copy study link')
  return <article className="storySheet" data-jobs-findings={findings||undefined}>
    {!location.search&&<FactorReturn snapshot={snapshot} home/>}
    {economy&&revealed&&<Markets snapshot={snapshot} country={economy}/>}
    <div className="marketFloor">
    <div className="feature">
    {revealed&&<div className="topicTabs" role="navigation" aria-label={zh?'首页专题':'Home studies'}>
      {topics.map((key,i)=><a key={key} aria-current={topic===key?'page':undefined} href={tabHref(key)}
        onClick={e=>{
          if(e.button||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return
          e.preventDefault()
          if(key===topic)return
          history.pushState({board:history.state?.board,topicYears},'',e.currentTarget.search)
          window.dispatchEvent(new PopStateEvent('popstate'))
        }}>{(zh?['就业','通胀','增长','利率']:['Jobs','Prices','Growth','Rates'])[i]}</a>)}
    </div>}
    {!jobs&&!economy?<p role="alert">{zh?'经济体无效，请返回首页重选。':'Unknown economy. Return home to choose another.'} <a href="?story=jobs">{zh?'首页':'Home'}</a></p>:!jobs&&economy?<Suspense fallback={<p role="status">{zh?'载入专题…':'Loading study…'}</p>}>
      {fetching&&topic==='rates'?<p role="status">{zh?'读取利率…':'Loading rates…'}</p>:<TopicStudy key={topic} snapshot={snapshot} economy={economy} topic={topic}/>}
      <div className="storyStamp"><DefaultPage/></div>
    </Suspense>:<>
    <div className="storyMeta">
      <span>{zh?'历史案例':'Past study'}{valid&&<span className="storyDate">· {!findings&&tr(name!)+' '}{year-1}–{year}</span>}</span>
      <span className="storyRule"/>
      <a className="storyCatalog" href={'?page=overview&country='+(economy?.iso??'CHN')+'&metric=gdp_real_growth&catalog=1'}>
        {zh?'查 GDP、物价等指标':'Explore GDP, prices'}<ArrowRight size={15} aria-hidden="true"/>
      </a>
      <button disabled={!valid} title={linkHint} aria-label={share==='ok'?(zh?'已复制':'Copied'):linkHint}
        onClick={async()=>{try{await navigator.clipboard.writeText(storyURL);copy('ok')}catch{copy(storyURL)}}}>
        {share==='ok'?<Check size={15}/>:<Link2 size={15}/>}{share==='ok'?(zh?'已复制':'Copied'):local?(zh?'本机链接':'Local link'):(zh?'复制链接':'Copy link')}
      </button>
    </div>
    {share&&share!=='ok'&&<input aria-label={zh?'专题链接':'Study link'} readOnly value={share} onFocus={e=>e.target.select()}/>}
    {confirmed&&revision&&<p role="status" className="notice">{zh?'上次阅读后，原值或资料版本已更新。请重新核对差距。':'Inputs or vintage changed since your last visit. Recheck the gap.'}</p>}
    <div className="storyHero" data-partial={!revealed}>
      <div className="storyCopy">
        <div className="storyPlace">
          <label className="storyCountry">
          {name&&<Flag iso={country}/>}
          <select aria-label={zh?'选择经济体':'Economy'} value={name?country:''} onChange={e=>choose(valid?year:2023,e.target.value)}>
            {!name&&<option value="" disabled>—</option>}
            {snapshot.economies.map(e=><EconomyOption key={e.iso} iso={e.iso} name={tr(e.name)}/>)}
          </select></label>
          {valid?<div className="yearButtons" role="group" aria-label={zh?'选择结束年份':'Choose end year'}>
            <button type="button" aria-label={zh?'上一年':'Previous year'} disabled={year<=laborWindow.first} onClick={()=>choose(year-1)}><ChevronLeft size={18}/></button>
            <span><span className="yearStart">{year-1} – </span>{year}</span>
            <button type="button" aria-label={zh?'下一年':'Next year'} disabled={year>=lastYear} onClick={()=>choose(year+1)}><ChevronRight size={18}/></button>
          </div>:<span>—</span>}
        </div>
        {findings?<JobsFinding data={reading}/>:<h1>{headlinePrompt(complete?.changes.headline,zh)}<br/>{zh?'青年也一样吗？':'What about young people?'}</h1>}
        {valid&&revealed&&<div className="storyWindow">
          {!findings&&reading&&<span>{directionSummary(reading.direction,zh)}</span>}
          {latestPair===year?<strong>{zh?'已是最新同期':'Latest shared years'}</strong>:
            latestPair?<a href={storyHref(country,latestPair)}>{zh?'看最新同期 ':findings?'Latest shared years ':'Latest '}{latestPair-1}–{latestPair}</a>:
              latestPair===null&&<span>{zh?'没有两组数据都可比的相邻年份。':'No consecutive years are comparable for both rates.'}</span>}
        </div>}
        <div className="storySummary" aria-live="polite">
        {!findings&&reading&&jobsAnswer(reading.changes,zh,false)}
        {complete&&!revealed&&<p className="storyAnswer">{zh?'先看总体，再展开青年数据。':'Start with the headline rate, then reveal the youth figures.'}</p>}
        {reading&&<div className="storyActions">
          <a className="storyAction" href={verifyHref(country,year)}>{zh?'去研究室核对差距':'Check the gap'}<ArrowRight size={18}/></a>
          <a className="storyTrend" href={trend}><ChartNoAxesCombined size={17}/>{zh?'看失业率趋势':'View trend'}</a>
        </div>}
        {(complete||findings&&!!d?.available_inputs?.length)&&!revealed&&<button className="storyAction" onClick={()=>reveal(true)}>{zh?'展开青年数据':'Reveal youth data'}<ArrowRight size={19}/></button>}
        </div>
      </div>
      <div className="storyPlot" aria-busy={loading}>
        {valid&&<LaborFigure data={findings?d:complete} year={year} choose={choose} partial={!revealed} loading={loading} alignedByDefault={findings}/>}
        {!complete&&!loading&&
          <div role="alert"><p>{!valid?(zh?'链接的国家或年份无效，请重新选择。':'Invalid or repeated economy or year. Choose again.'):error?tr(error):zh?'这组年份缺少同来源、同版本的可比数据。没有用其他年份补齐。':'A comparable pair of years from one source and vintage is unavailable.'}</p>
          {previous&&<div className="storyEvidence">
            <p>{zh?'上次成功读取的失业率':'Last available unemployment rates'} · {previous.country} · {previous.year-1}–{previous.year}</p>
            <JobsValues year={previous.year} inputs={previous.inputs} gaps={previous.gaps}/>
            <small>{zh?'资料读取时间':'Data retrieved'} · {previous.retrieved} · {previous.batch_id.slice(0,12)}</small>
          </div>}
          {!findings&&d?.issues.some(i=>i.reason==='vintage'||i.reason==='conflict')&&<p>{zh?'原始版本不明或存在冲突，未推算。':'Unverified or conflicting versions. No estimate produced.'}</p>}
          {findings&&d?<JobsIssues issues={d.issues}/>:d?.issues.map(i=><p key={i.indicator_id+i.period}>{i.indicator_id} · {i.period} · {i.reason}</p>)}
          <a className="secondary" href={storyHref('CHN',2023)}>{zh?'返回中国 2022–2023':'China 2022–2023'}</a></div>}
        {findings&&revealed&&d&&d.issues.length>0&&<JobsAvailable data={d}/>}
      </div>
    </div>
    <div className="storyStamp">
      {(!findings||complete)&&<span>{zh?'世界银行 · ILO 模型估计':'World Bank · ILO model estimates'}{complete?' · '+complete.inputs[0].vintage:''}</span>}
      {findings?(complete&&<span>{zh?'上游版本未锁定':'Upstream vintage unpinned'}</span>):
        <span>{!localFrozen(snapshot)&&(snapshot.frozen||snapshot.cached?tr(snapshotLabel(snapshot)):zh?'历史资料':'Historical data')+' · '}{snapshot.revision?(zh?'批次已锁定':'Pinned'):(zh?'上游版本未锁定':'Upstream unpinned')}</span>}
      <DefaultPage/>
    </div>
    {economy&&valid&&revealed&&<div className="storyTypes">
      {findings?headline&&<span className="storyHeadlineReading">
        {snapshot.cached||snapshot.frozen?(zh?'总体失业率 · 存档最新读数':'Overall unemployment · latest in archive'):
          (zh?'总体失业率 · 最新指标':'Overall unemployment · latest reading')} <time dateTime={headline.period}>{tr(dateLabel(headline.period,headline.frequency))}</time> <b>{headline.value_display}{suffix(headline.unit)}</b>
      </span>:<span>{zh?'专题 ':'Study '}{year-1}–{year}{latest&&(' · '+(zh?'总体最新 ':'Latest headline ')+latest)}</span>}
      {year!==2023&&<button onClick={()=>choose(2023)}>{zh?'回到 2023 年':'Return to 2023'}</button>}
      <a href={trend}>{zh?'查失业率':'Explore unemployment'}</a>
      <a href={'?page=comparison&country='+country+'&metric=unemployment_rate'}>{zh?'跨国比较':'Compare economies'}</a>
      {reading&&<SameScale d={reading}/>}
    </div>}
    </>}
    </div>
    {economy&&valid&&revealed&&<MacroBoard key={country} snapshot={snapshot} country={country}/>}
    </div>
    {economy&&valid&&revealed&&<KeyReadings economy={economy} cached={snapshot.cached}/>}
    {jobs&&reading&&<StoryReading d={reading} snapshot={snapshot} findings={findings}/>}

    <WeeklyLink/>
    <div className="storyEnd"><a href={'?page=overview&metric='+({jobs:'unemployment_rate',prices:'cpi_inflation',rates:'policy_rate_international',growth:'gdp_real_growth'}[topic])+'&country='+encodeURIComponent(economy?.iso??'CHN')}>{zh?'直接查数':'Browse indicators'}<ArrowRight size={15}/></a>
      <small>{zh?'经典界面独立选数，返回时恢复专题。':'Classic has its own filters. Return to resume this study.'}</small>
      <a className="classicLink" href={jobs&&location.search&&valid?'/classic/?'+new URLSearchParams({origin:'story',country,year:String(year)}):'/classic/'}>{zh?'经典界面':'Classic dashboard'}</a></div>
    {localFrozen(snapshot)&&<small>{tr(snapshotLabel(snapshot))} · {snapshot.retrieved.slice(0,10)}
      {query.loading&&d&&<span role="status">{zh?' · 正在核对批次…':' · Checking the batch…'}</span>}
    </small>}
  </article>
}
