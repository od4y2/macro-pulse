import {WeeklyLink} from './WeeklyReview.tsx'
import {useLayoutEffect, useState} from 'react'
import {ArrowRight, ArrowUpRight, Check, Link2} from 'lucide-react'
import {useLanguage} from './Language.tsx'
import {useQuery} from './api.ts'
import {queryId, type Snapshot} from './model.ts'
import {LaborFigure} from './LaborFigure.tsx'
import type {Labor} from './judgment.ts'
import {markRead,rememberStory,storyHref,verifyHref} from './storyRoute.ts'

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
const points=(v:number)=>v!==0&&Math.abs(v)<0.001?String(Math.abs(v)):Math.abs(v).toFixed(3)
function StoryReading({d,snapshot}:{d:Labor,snapshot:Snapshot}){
  const {zh}=useLanguage()
  const {headline:h,youth:y,gap}=d.changes
  const movement=(v:number)=>v===0?(zh?'持平':'was unchanged'):
    (v>0?(zh?'上升 ':'rose '):(zh?'下降 ':'fell '))+points(v)+(zh?' 个百分点':' pp')
  return <section className="storyReading">
    <div>
      <h2>{zh?'两组数字，两个分母':'Two different denominators'}</h2>
      <p>{zh?'总体失业率'+movement(h)+'，青年失业率'+movement(y)+'。两者的差距从 '+d.gaps[0]+' 变为 '+d.gaps[1]+' 个百分点。':
        'Headline unemployment '+movement(h)+' and youth unemployment '+movement(y)+'. The gap moved from '+d.gaps[0]+' to '+d.gaps[1]+' percentage points.'}</p>
      <p>{zh?'总体以全部劳动力为分母，已包含青年。青年指标只看 15–24 岁劳动力。即使失业率下降，也可能有人暂时退出求职。要知道就业人口是否增加，还需要就业人数和劳动参与率。':
        'The headline rate includes young people. The youth rate covers only the labour force aged 15–24. People leaving the labour force can lower unemployment. Check employment counts and participation before concluding that more people found work.'}</p>
      <h3>{zh?'下一次核对':'What to check next'}</h3>
      <p>{zh?'等两组年值同时更新，再用相同口径比较。若差距反向变化，或修订改变了原来的方向，就需要重看解释。两年数据无法确认长期趋势或政策效果。':
        'Compare again when both annual rates update. Revisit the interpretation if the gap changes direction or a revision reverses either move. Two years cannot establish a trend or policy effect.'}</p>
    </div>
    <div className="storyEvidence" id="story-evidence">
      <h2>{zh?'原值与来源':'Values and sources'}</h2>
      <table><thead><tr><th>{zh?'失业率':'Unemployment'}</th><th>{d.year-1}</th><th>{d.year}</th></tr></thead>
        <tbody>{[0,2].map(i=><tr key={i}><th scope="row">{i?(zh?'青年':'Youth'):(zh?'总体':'Total')}</th>
          {d.inputs.slice(i,i+2).map(r=><td key={r.period}>{rate(r.value)}</td>)}</tr>)}</tbody></table>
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

export function Story({snapshot,onRead}:{snapshot:Snapshot,onRead:(href:string)=>void}){
  const {zh,tr}=useLanguage()
  const params=new URLSearchParams(location.search)
  const country=params.get('country')??'CHN'
  const year=Number(params.get('year')??'2023')
  const [revealed,reveal]=useState(params.get('layout')!=='partial')
  const [share,copy]=useState('')
  const name=snapshot.economies.find(e=>e.iso===country)?.name
  const valid=name && /^\d{4}$/.test(params.get('year')??'2023') && Number.isInteger(year) && year>=2011 && year<=2025 &&
    ['story','country','year'].every(key=>params.getAll(key).length<=1)
  const {data:d,error,loading}=useQuery<Labor>(valid?'/api/labor?'+new URLSearchParams({country,year:String(year)}):null,queryId(snapshot))
  const ready=d&&!d.issues.length&&d.inputs.length===4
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
  const falling=ready&&d.changes.headline<0
  const flat=ready&&d.changes.headline===0
  const sentence=(v:number)=>!v?(zh?'持平':'was unchanged'):(v>0?(zh?'上升了 ':'rose '):(zh?'下降了 ':'fell '))+points(v)+(zh?' 个百分点':' pp')
  const storyURL=location.origin+'/'+storyHref(country,year)
  return <article className="storySheet">
    <div className="storyMeta">
      <span><i/>{zh?'就业专题':'Labour study'}</span>
      <span>{zh?'年度对照':'Annual comparison'}</span>
      <span className="storyRule"/>
      <span>{zh?'历史样例':'Historical example'}</span>
      <button disabled={!valid} onClick={async()=>{try{await navigator.clipboard.writeText(storyURL);copy('ok')}catch{copy(storyURL)}}}>
        {share==='ok'?<Check size={15}/>:<Link2 size={15}/>}{share==='ok'?(zh?'已复制':'Copied'):(zh?'分享专题':'Share study')}
      </button>
    </div>
    {share&&share!=='ok'&&<input aria-label={zh?'专题链接':'Study link'} readOnly value={share} onFocus={e=>e.target.select()}/>}
    {ready&&revision&&revealed&&<p role="status" className="notice">{zh?'上次阅读后，原值或资料版本已更新。请重新核对差距。':'Inputs or vintage changed since your last visit. Recheck the gap.'}</p>}
    <div className="storyHero">
      <div className="storyCopy">
        <div className="storyPlace">
          <select aria-label={zh?'选择经济体':'Economy'} value={name?country:''} onChange={e=>choose(valid?year:2023,e.target.value)}>
            {!name&&<option value="" disabled>—</option>}
            {snapshot.economies.map(e=><option key={e.iso} value={e.iso}>{tr(e.name)}</option>)}
          </select>
          <span>{valid?year-1+' — '+year:'—'}</span>
        </div>
        <h1>{zh?<>{falling?'总体失业率下降，':flat?'总体失业率持平，':'总体失业率变了，'}<br/>青年也一样吗？</>:<>{falling?'Unemployment fell.':flat?'Unemployment held steady.':'Unemployment shifted.'}<br/>What about young people?</>}</h1>
        {ready&&revealed&&<p className="storyAnswer">{zh?
          <>这一年，总体失业率{sentence(d.changes.headline)}。15–24 岁青年的失业率<strong>{sentence(d.changes.youth)}</strong>。</>:
          <>The headline rate {sentence(d.changes.headline)}. For ages 15–24, it <strong>{sentence(d.changes.youth)}</strong>.</>}</p>}
        {ready&&!revealed&&<p className="storyAnswer">{zh?'先看总体，再展开青年数据。':'Start with the headline rate, then reveal the youth figures.'}</p>}
        {valid&&revealed&&<a className="storyAction" href={verifyHref(country,year)}>{zh?'换个年份验证':'Test another year'}<ArrowRight size={19}/></a>}
        {ready&&!revealed&&<button className="storyAction" onClick={()=>reveal(true)}>{zh?'展开青年数据':'Reveal youth data'}<ArrowRight size={19}/></button>}
      </div>
      <div className="storyPlot" aria-busy={loading}>
        {valid&&<LaborFigure data={ready?d:null} year={year} choose={choose} partial={!revealed} loading={loading}/>}
        {!ready&&!loading&&
          <div role="alert"><p>{error?tr(error):zh?'这组年份缺少同来源、同版本的可比数据。没有用其他年份补齐。':'A comparable pair of years from one source and vintage is unavailable.'}</p>
          {d?.issues.map(i=><p key={i.indicator_id+i.period}>{i.indicator_id} · {i.period} · {i.reason}</p>)}
          <a className="secondary" href={storyHref('CHN',2023)}>{zh?'返回中国 2022–2023':'China 2022–2023'}</a></div>}
      </div>
    </div>
    <div className="storyStamp">
      <span>{zh?'世界银行 · ILO 模型估计':'World Bank · ILO model estimates'}{ready?' · '+d.inputs[0].vintage:''}</span>
      <span>{snapshot.cached?(zh?'旧缓存':'Saved snapshot'):zh?'历史资料':'Historical data'} · {snapshot.revision?(zh?'批次已锁定':'Pinned'):(zh?'上游版本未锁定':'Upstream unpinned')}</span>
      <DefaultPage/>
    </div>
    {ready&&revealed&&<StoryReading d={d} snapshot={snapshot}/>}
    <WeeklyLink/>
    <div className="storyEnd"><a href="?page=overview">{zh?'直接查数':'Browse indicators'}<ArrowRight size={15}/></a>
      <a className="classicLink" href="/classic/">{zh?'经典界面':'Classic dashboard'}</a></div>
  </article>
}
