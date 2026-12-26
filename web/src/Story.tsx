import { Flag, EconomyOption } from './Flag.tsx'
import {validYear} from './studyPlan.ts'
import {FactorReturn} from './FactorReturn.tsx'
import {WeeklyLink} from './WeeklyReview.tsx'
import {useLayoutEffect, useState} from 'react'
import {ArrowRight, ArrowUpRight, Check, ChartNoAxesCombined, ChevronLeft, ChevronRight, Link2} from 'lucide-react'
import {useLanguage} from './Language.tsx'
import {useQuery} from './api.ts'
import {dateLabel, metrics, queryId, suffix, type Economy, type Snapshot} from './model.ts'
import {coreCards} from './metricIndex.ts'
import {Change, SymbolMark} from './Overview.tsx'
import {LaborFigure} from './LaborFigure.tsx'
import type {Labor} from './judgment.ts'
import {jobTrendHref,laborWindow,markRead,rememberStory,storyHref,verifyHref,pointDelta as points} from './storyRoute.ts'

const preference='macropulse.start.v3'
export function preferredLab(){
  try{return localStorage.getItem(preference)==='research'}catch{return false}
}

export function DefaultPage(){
  const {zh}=useLanguage()
  const [on,set]=useState(preferredLab)
  const [failed,fail]=useState(false)
  return <label className="startPref">
    <input type="checkbox" checked={on} onChange={()=>{
      try{localStorage.setItem(preference,on?'story':'research');set(!on)}
      catch{fail(true)}
    }}/>
    {zh?'下次默认打开研究室':'Start in the lab'}
    {failed && (zh?' · 浏览器未允许保存':' · Preferences unavailable')}
  </label>
}

const rate=(v:number)=>String(v)+'%'
function StoryReading({d,snapshot}:{d:Labor,snapshot:Snapshot}){
  const {zh}=useLanguage()
  const {gap}=d.changes
  return <section className="storyReading">
    <div>
      <small className="folioLabel">{zh?'02　理解差距':'02　INTERPRETATION'}</small>
      <h2>{zh?'两组数字，两个分母':'Two different denominators'}</h2>
      <p>{zh?'青年失业率与总体失业率的差值（青年减总体）从 '+(d.year-1)+' 年的 '+d.gaps[0]+' 个百分点变为 '+d.year+' 年的 '+d.gaps[1]+' 个百分点。':
        'The youth rate minus the headline rate was '+d.gaps[0]+' percentage points in '+(d.year-1)+' and '+d.gaps[1]+' in '+d.year+'.'}</p>
      <p>{zh?'总体以全部劳动力为分母，已包含青年。青年指标只看 15–24 岁劳动力。即使失业率下降，也可能有人暂时退出求职。要知道就业人口是否增加，还需要就业人数和劳动参与率。':
        'The headline rate includes young people. The youth rate covers only the labour force aged 15–24. People leaving the labour force can lower unemployment. Check employment counts and participation before concluding that more people found work.'}</p>
      <h3>{zh?'什么会改变这个判断？':'What could change this reading?'}</h3>
      <p>{zh?'等两组年值同时更新，再用相同口径比较。若差距反向变化，或修订改变了原来的方向，就需要重看解释。两年数据无法确认长期趋势或政策效果。':
        'Compare again when both annual rates update. Revisit the interpretation if the gap changes direction or a revision reverses either move. Two years cannot establish a trend or policy effect.'}</p>
    </div>
    <div className="storyEvidence" id="story-evidence">
      <small className="folioLabel">{zh?'03　核对依据':'03　EVIDENCE'}</small>
      <h2>{zh?'原值与来源':'Values and sources'}</h2>
      <table><thead><tr><th>{zh?'失业率':'Unemployment'}</th><th>{d.year-1}</th><th>{d.year}</th></tr></thead>
        <tbody>{[0,2].map(i=><tr key={i}><th scope="row">{i?(zh?'青年':'Youth'):(zh?'总体':'Total')}</th>
          {d.inputs.slice(i,i+2).map(r=><td key={r.period}>{rate(r.value)}</td>)}</tr>)}</tbody></table>
      <p>{zh?'图上读数通常保留至多三位小数，变化量和差距都用原值计算。':
        'Chart labels usually show up to three decimals. Changes and gaps use the original values.'}</p>
      <p>{zh?'世界银行 · ILO 年度模型估计':'World Bank · Annual ILO model estimates'}</p>
      {[d.inputs[0],d.inputs[2]].map(r=><a href={'https://data.worldbank.org/indicator/'+r.source.code} target="_blank" rel="noreferrer" key={r.source.code}>
        {r.source.code} <ArrowUpRight size={14}/></a>)}
      <details>
        <summary>{zh?'核对计算与时间':'Check calculations and timing'}</summary>
        <p>{zh?'年变化为本年减上年，差距为青年减总体。差距变动为 ':'Changes are current minus prior. The gap is youth minus headline. Change in gap '} {gap>0?'+':''}{gap} {zh?'个百分点。':'pp.'}</p>
        <p>{zh?'资料版本':'Vintage'} {d.inputs[0].vintage} · {zh?'本机读取':'Local read'} {snapshot.retrieved}</p>
        {d.inputs.map(r=><p key={r.period+r.indicator_id}>{r.source.code} · {r.period.slice(0,4)} · {zh?'发布':'Release'} {r.publication??(zh?'无法核实':'Unverified')} · {zh?'收录':'Collected'} {r.retrieval_time??'—'}</p>)}
      </details>
    </div>
  </section>
}

function SameScale({d}:{d:Labor}){
  const {zh}=useLanguage()
  const rows=[{label:zh?'总体':'Total',v:d.changes.headline},{label:zh?'青年':'Youth',v:d.changes.youth}]
  const limit=Math.max(...rows.map(r=>Math.abs(r.v)))||1
  return <details><summary>{zh?'用相同刻度比较两组变化':'Compare changes on one scale'} · {d.year-1}–{d.year}</summary>
    <p>{zh?'中线为零，左侧下降，右侧上升。':'Zero is in the centre. Decreases extend left, increases right.'}</p>
    {rows.map(({label,v})=><div className="deltaPair" key={label}>{label}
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
          <span className="keyValue"><b>{l.value_display}{suffix(l.unit)}</b><time dateTime={l.period}>{tr(dateLabel(l.period,l.frequency))}</time></span>
          <span className="keyChange">{zh?'较上期':'Change'} <Change card={c}/></span>
        </a>
      })}
    </div>
  </section>
}

export function Story({snapshot,onRead}:{snapshot:Snapshot,onRead:(href:string)=>void}){
  const {zh,tr}=useLanguage()
  const params=new URLSearchParams(location.search)
  const country=params.get('country')??'CHN'
  const year=Number(params.get('year')??'2023')
  const [revealed,reveal]=useState(params.get('layout')!=='partial')
  const [share,copy]=useState('')
  const economy=snapshot.economies.find(e=>e.iso===country)
  const name=economy?.name
  const latest=economy?.cards.find(c=>c.indicator_id==='unemployment_rate')?.latest?.period.slice(0,4)
  const valid=name && validYear(params.get('year')??'2023') &&
    ['story','country','year'].every(key=>params.getAll(key).length<=1)
  const {data:d,error,loading}=useQuery<Labor>(valid?'/api/labor?'+new URLSearchParams({country,year:String(year)}):null,queryId(snapshot))
  const ready=d&&!d.issues.length&&d.inputs.length===4
  const latestPair=d?.latest_year
  const lastYear=Math.max(laborWindow.last,latestPair??0)
  const [revision,setRevision]=useState(false)
  useLayoutEffect(()=>{
    if(!d||!ready||!revealed)return
    onRead(rememberStory(d.country,d.year))
    markRead(d.country,d.year)
    try{
      const key='macropulse.reading.jobs.'+country+'.'+year
      const id=JSON.stringify(d.inputs.map(r=>[r.value,r.vintage]))
      const prev=localStorage.getItem(key)
      setRevision(!!prev&&prev!==id)
      localStorage.setItem(key,id)
    }catch{/* Reading remains available without persistence. */}
  },[d,ready,revealed,onRead])
  function choose(y:number,iso=country){
    const url=storyHref(iso,y)+(params.get('layout')==='partial'?'&layout=partial':'')
    history.replaceState(null,'',url)
    copy('')
    window.dispatchEvent(new PopStateEvent('popstate'))
  }
  const rising=ready&&d.changes.headline>0
  const falling=ready&&d.changes.headline<0
  const flat=ready&&d.changes.headline===0
  const sentence=(v:number)=>!v?(zh?'持平':'was unchanged'):(v>0?(zh?'上升 ':'rose '):(zh?'下降 ':'fell '))+points(v)+(zh?' 个百分点':' pp')
  const storyURL=location.origin+'/'+storyHref(country,year)
  const local=['localhost','127.0.0.1','[::1]'].includes(location.hostname)
  const linkHint=local?(zh?'复制本机链接，仅在这台设备运行服务时可用':'Copy link for this device while the service is running'):(zh?'复制专题链接':'Copy study link')
  return <article className="storySheet">
    {!location.search&&<FactorReturn snapshot={snapshot} home/>}
    <div className="storyMeta">
      <span>{zh?'历史案例':'Past study'}{valid&&<span className="storyDate">· {tr(name)} {year-1}–{year}</span>}</span>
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
    {ready&&revision&&revealed&&<p role="status" className="notice">{zh?'上次阅读后，原值或资料版本已更新。请重新核对差距。':'Inputs or vintage changed since your last visit. Recheck the gap.'}</p>}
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
        <h1>{zh?<>{falling?'总体失业率下降，':flat?'总体失业率持平，':rising?'总体失业率上升，':'总体失业率如何变化，'}<br/>青年也一样吗？</>:<>{falling?'Unemployment fell.':flat?'Unemployment held steady.':rising?'Unemployment rose.':'How did unemployment change?'}<br/>What about young people?</>}</h1>
        {valid&&revealed&&<div className="storyWindow">
          {ready&&<span>{d.direction==='opposite'?(zh?'这两年，两组走势相反。':'These years show opposite moves.'):
            d.direction==='flat'?(zh?'看这两年，至少一组保持不变。':'At least one rate held steady.'):
              (zh?'看这两年，两组同向变化。':'Both rates moved in the same direction.')}</span>}
          {latestPair===year?<strong>{zh?'已是最新同期':'Latest shared years'}</strong>:
            latestPair?<a href={storyHref(country,latestPair)}>{zh?'看最新同期 ':'Latest '}{latestPair-1}–{latestPair}</a>:
              latestPair===null&&<span>{zh?'没有两组数据都可比的相邻年份。':'No consecutive years are comparable for both rates.'}</span>}
        </div>}
        <div className="storySummary" aria-live="polite">
        {ready&&revealed&&<p className="storyAnswer">{zh?
          <>总体失业率{sentence(d.changes.headline)}。<br/>15–24 岁青年失业率<strong>{sentence(d.changes.youth)}</strong>。</>:
          <>The headline rate {sentence(d.changes.headline)}. For ages 15–24, it <strong>{sentence(d.changes.youth)}</strong>.</>}</p>}
        {ready&&!revealed&&<p className="storyAnswer">{zh?'先看总体，再展开青年数据。':'Start with the headline rate, then reveal the youth figures.'}</p>}
        {ready&&revealed&&<div className="storyActions">
          <a className="storyAction" href={verifyHref(country,year)}>{zh?'去研究室核对差距':'Check the gap'}<ArrowRight size={18}/></a>
          <a className="storyTrend" href={jobTrendHref(country,year,Number(latest??year))}><ChartNoAxesCombined size={17}/>{zh?'看失业率趋势':'View trend'}</a>
        </div>}
        {ready&&!revealed&&<button className="storyAction" onClick={()=>reveal(true)}>{zh?'展开青年数据':'Reveal youth data'}<ArrowRight size={19}/></button>}
        </div>
      </div>
      <div className="storyPlot" aria-busy={loading}>
        {valid&&<LaborFigure data={ready?d:null} year={year} choose={choose} partial={!revealed} loading={loading}/>}
        {!ready&&!loading&&
          <div role="alert"><p>{!valid?(zh?'链接的国家或年份无效，请重新选择。':'Invalid or repeated economy or year. Choose again.'):error?tr(error):zh?'这组年份缺少同来源、同版本的可比数据。没有用其他年份补齐。':'A comparable pair of years from one source and vintage is unavailable.'}</p>
          {d?.issues.some(i=>i.reason==='vintage'||i.reason==='conflict')&&<p>{zh?'原始版本不明或存在冲突，未推算。':'Unverified or conflicting versions. No estimate produced.'}</p>}
          {d?.issues.map(i=><p key={i.indicator_id+i.period}>{i.indicator_id} · {i.period} · {i.reason}</p>)}
          <a className="secondary" href={storyHref('CHN',2023)}>{zh?'返回中国 2022–2023':'China 2022–2023'}</a></div>}
      </div>
    </div>
    <div className="storyStamp">
      <span>{zh?'世界银行 · ILO 模型估计':'World Bank · ILO model estimates'}{ready?' · '+d.inputs[0].vintage:''}</span>
      <span>{snapshot.cached?(zh?'旧缓存':'Saved snapshot'):zh?'历史资料':'Historical data'} · {snapshot.revision?(zh?'批次已锁定':'Pinned'):(zh?'上游版本未锁定':'Upstream unpinned')}</span>
      <DefaultPage/>
    </div>
    {economy&&valid&&revealed&&<div className="storyTypes">
      <span>{zh?'专题 ':'Study '}{year-1}–{year}{latest&&(' · '+(zh?'总体最新 ':'Latest headline ')+latest)}</span>
      {year!==2023&&<button onClick={()=>choose(2023)}>{zh?'回到 2023 年':'Return to 2023'}</button>}
      <a href={jobTrendHref(country,year,Number(latest??year))}>{zh?'查失业率':'Explore unemployment'}</a>
      <a href={'?page=comparison&country='+country+'&metric=unemployment_rate'}>{zh?'跨国比较':'Compare economies'}</a>
      {ready&&<SameScale d={d}/>}
    </div>}
    {economy&&valid&&revealed&&<KeyReadings economy={economy} cached={snapshot.cached}/>}
    {ready&&revealed&&<StoryReading d={d} snapshot={snapshot}/>}
    <WeeklyLink/>
    <div className="storyEnd"><a href={'?page=overview&metric=unemployment_rate&country='+encodeURIComponent(country)}>{zh?'直接查数':'Browse indicators'}<ArrowRight size={15}/></a>
      <small>{zh?'经典界面独立选数，返回时恢复专题。':'Classic has its own filters. Return to resume this study.'}</small>
      <a className="classicLink" href={location.search&&valid?'/classic/?'+new URLSearchParams({origin:'story',country,year:String(year)}):'/classic/'}>{zh?'经典界面':'Classic dashboard'}</a></div>
  </article>
}
