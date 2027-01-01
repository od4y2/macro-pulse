import { useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import { changeDirection, type Snapshot } from '../shared/model.ts'
import { cross, crossHref, nearestCross } from '../home/cross.ts'
import { storyHref, lensQuery, topics } from '../home/storyRoute.ts'
import { jobsTitle } from '../home/jobsTitle.ts'
import { rateChange } from '../home/jobsSummary.ts'
import { deltaValue } from '../comparison/comparisonModel.ts'
import { inquiry, type Focus, type Request } from './inquiry.ts'
import { growthBasis } from './inquiryGrowth.ts'
import { exceptions, growthPlan, topicLink, topicSeries } from '../home/topicModel.ts'
import { topicCopy, topicReading, topicValue } from '../home/topicReading.ts'
import { TopicTable } from '../home/TopicTable.tsx'
import { comparisonHref } from './studyLinks.ts'
import './inquiry.css'


// Only in-memory return pointers. No text in history, storage or URLs.
type Return={text?:string,context?:Focus,edits?:Request,batch:string}
const recent=new Map<string,Return>()
function key(global:boolean){
  const id=global?history.state?.askSeq:history.state?.labInquiry
  return id==null?'':(global?'search':'lab')+id
}
function resume(global:boolean,batch:string){
  const item=recent.get(key(global))
  return item?.batch===batch?item:undefined
}
export function labDraft(snapshot:Snapshot){return resume(false,snapshot.batch_id)?.text??''}
function save(global:boolean,item:Return){
  if(!global&&!key(false))history.replaceState({...history.state,labInquiry:performance.now()},'')
  const k=key(global)
  if(k){
    recent.delete(k)
    recent.set(k,item)
    if(recent.size>10)recent.delete(recent.keys().next().value!)
  }
}

function chart(){
  const params=new URLSearchParams(location.search)
  if((!params.size||params.get('story')==='home')&&!['quick','ask'].includes(history.state?.askExample))return
  const verified=document.getElementById('study-ask')?.dataset.ask
  return verified?JSON.parse(verified) as Focus:undefined
}

function answerField(){
  const input=document.querySelector<HTMLInputElement>('dialog.search .picker .input input')??
    document.querySelector<HTMLInputElement>('.guideAsk input')
  input?.focus()
  input?.select()
}

export function useInquiry(snapshot:Snapshot,text:string,global=false){
  const saved=resume(global,snapshot.batch_id)
  const from=saved?.context??(global?chart():undefined)
  const context=from?.batch===snapshot.batch_id?from:undefined
  const request=inquiry(text,Number(snapshot.retrieved.slice(0,4)),context)
  function keep(context?:Focus,edits?:Request){
    save(global,{context,text,edits,batch:snapshot.batch_id})
  }
  const restore=saved?.text===text?saved.edits:undefined
  const result=request?<Answer key={text+snapshot.batch_id} {...{snapshot,request,context,keep,restore}} onEdit={global?undefined:edits=>keep(context,edits)}/>:null
  function submit(){
    if(!request)return false
    const el=document.querySelector<HTMLElement>('.guideAsk+.inquiry')
    if(el){
      el.querySelector<HTMLButtonElement>('.askNext')?.click()
      el.focus()
      el.scrollIntoView({block:'nearest'})
    }
    return true
  }
  // Going to a chart from the index must leave the draft in this tab only.
  function remember(){
    const item=resume(global,snapshot.batch_id)
    keep(context,item?.text===text?item.edits:undefined)
  }
  return {result,submit,remember}
}

function Answer({snapshot,request,context,keep,restore,onEdit}:{
  onEdit?:(edits:Request)=>void
  snapshot:Snapshot,request:Request,context?:Focus,keep:(c?:Focus,edits?:Request)=>void,restore?:Request
}){
  const {zh,tr}=useLanguage()
  const [edits,change]=useState<Request>(restore??{})
  const ask={...request,...edits}
  const {country,topic,issue,gap}=ask
  const economy=snapshot.economies.find(e=>e.iso===country)
  // An unqualified relation uses the study’s own latest observation window.
  // Never infer missing dates for an explicit single-year claim.
  const year=ask.year??(!issue&&economy&&(topic==='growth'||topic==='rates')?topicSeries(economy,topic).at(-1)?.year:undefined)
  const list=snapshot.economies
  const name=(iso:string)=>tr(list.find(e=>e.iso===iso)?.name??iso)
  const update=(value:Request)=>{
    const next={...edits,...value}
    change(next)
    onEdit?.(next)
  }
  const labels=zh?['总体与青年失业率','通胀与物价','增长与失业','年末利率与增长']:
    ['Total & youth unemployment','Inflation & prices','Growth & unemployment','December rates & growth']
  const choose=(edit:boolean)=><div className="inquiryChoices">
    {(edit||!topic)&&<label>{zh?'核对哪两项？':'Which two measures?'}
      <select value={topic??''} onChange={e=>update({topic:e.target.value as Focus['topic'],mode:false,end:undefined})}>
        <option disabled value="">—</option>
        {topics.map((t,i)=><option key={t} value={t}>{labels[i]}</option>)}
      </select></label>}
    {(edit||!country)&&<label>{zh?'经济体':'Economy'}
      <select value={country??''} onChange={e=>update({country:e.target.value})}>
        <option disabled value="">—</option>
        {list.map(e=><option key={e.iso} value={e.iso}>{tr(e.name)}</option>)}
      </select></label>}
    {(edit||!year||year<1801)&&<label>{zh?'年份':'Year'}
      <input type="number" inputMode="numeric" min="1801" max={snapshot.retrieved.slice(0,4)} value={year??''}
        onChange={e=>update({year:+e.target.value||undefined,end:undefined,follow:false,issue:undefined})}/></label>}
  </div>
  const focus=year&&country&&topic&&year>=1801&&year<=Number(snapshot.retrieved.slice(0,4))?{country,year,topic,end:ask.end??year,mode:ask.mode,follow:ask.follow,batch:snapshot.batch_id}:null
  const follow=(verified:Focus)=><button type="button" className="secondary askNext" onClick={()=>{
    keep(verified,edits);answerField()
  }}>{zh?'沿用条件追问':'Follow up'}</button>
  const inherited=focus&&ask.inherited?.map(k=>k==='country'?name(focus.country):k==='year'?focus.year:
    k==='topic'?labels[topics.indexOf(focus.topic)]:(focus.end-9)+'–'+focus.end).join(' · ')
  return <section className="cmdPlan inquiry" tabIndex={-1} aria-label={zh?'核对回答':'Check answer'}
    onClick={ev=>{if((ev.target as Element).closest('a[data-inquiry]'))keep(context,edits)}}>
    {issue==='frequency'?<strong role="status">{zh?'暂不能核对这个频率或滞后。可查年度变化，或用 12 月利率净变动对照一两年后的增速变化。':'This frequency or lag is unavailable. Check annual changes, or compare net December rate moves with growth changes one or two years later.'}</strong>:
      issue==='unsupported'?<strong role="status">{zh?'未覆盖这个对象或口径，请核对国家、频率和指标。':'This scope is unavailable. Check economy, frequency and definition.'}</strong>:
      issue==='future'||year&&year>Number(snapshot.retrieved.slice(0,4))?<><strong role="status">{zh?'这批观测不能预测未来。':'These observations cannot predict the future.'}</strong>
        {country&&topic&&<div><a data-inquiry href={'?story='+topic+'&country='+country}>{zh?'查看已有年份':'See observed years'} →</a></div>}</>:
      !focus?<><strong role="status">{issue==='time'?(zh?'请只选一个观测年。':'Choose one observation year.'):
        zh?'请补全核对条件':'What should we check?'}</strong>{choose(false)}</>:
      gap==='which'?<><strong role="status">{name(focus.country)} · {focus.year} · {zh?'青年减总体，想查哪一个？':'Youth minus total. Which gap?'}</strong>
        <div><button type="button" onClick={()=>update({gap:'level'})}>{zh?'当年差值（百分点）':'Level (pp)'}</button>
          <button type="button" onClick={()=>update({gap:'change'})}>{zh?'差值较上年变化（百分点）':'Annual change (pp)'}</button></div></>:
      <>
        {focus.topic==='jobs'?<Employment {...{snapshot,focus,ask,name,context,follow}}/>:
          <Study {...{snapshot,focus,name,follow}} change={mode=>update({mode})}/>}
        {inherited&&<details className="inquiryCarry"><summary>{zh?'沿用':'Using'} · {inherited}　{zh?'修改':'Edit'}</summary>{choose(true)}</details>}
      </>}
  </section>
}

function Employment({snapshot,focus,ask,name,context,follow}:{
  snapshot:Snapshot,focus:Focus,ask:Request,name:(iso:string)=>string,context?:Focus,follow:(f:Focus)=>React.ReactNode
}){
  const {zh}=useLanguage()
  const {country,year,end}=focus
  const mode=ask.compare??'pair'
  const m=cross(snapshot,country,year,mode)
  const row=m?.rows.find(r=>r.iso===(ask.target??country))
  if(!m||!row)return <strong role="status">{zh?'这批数据暂不能核对。':'This batch cannot be verified.'}</strong>
  const {du,dy,dg,cells,iso}=row
  const label=name(iso)+' · '+(year-1)+' → '+year
  const lens=lensQuery(year<end?end:0,!!focus.follow)
  const open=<a data-inquiry href={storyHref(iso,year)+lens}>{zh?'就业图与反例':'Chart & exceptions'} →</a>
  const value=(v:number)=>+v.toFixed(3)===v?v.toFixed(3):v
  const levels=(i:number)=>cells.slice(i,i+2).map(c=>c.value==null?'—':value(c.value)+'%').join(' → ')
  const total=zh?'总体':'Total',youth=zh?'青年':'Youth'
  const table=<details className="inquiryProof"><summary>{zh?'核对四格、来源与算法':'Check four values, source & calculation'}</summary>
    {cells.map((c,i)=><p key={i}>{i<2?total:youth} · {c.year} · {c.value==null?'—':c.value+'%'} · {c.code} · {c.vintage??'—'} {c.issue}</p>)}
    <p>{zh?'世界银行 · ILO 估计。年差 = 本年减上年。差值变化 = 青年年差减总体年差。读取于 ':
      'World Bank · ILO estimates. Annual change = this year minus last year. Gap change = youth change minus total change. Read '}
      {snapshot.retrieved.slice(0,10)} · {snapshot.batch_id.slice(0,12)}</p>
  </details>
  if(du==null||dy==null||dg==null){
    const next=nearestCross(snapshot,iso,year)
    return <><strong role="status">{label} · {zh?'四格不全或不可比，不能判断变化。':'Missing or incompatible inputs. No change inferred.'}</strong>
      <span>{total} {levels(0)} · {youth} {levels(2)}</span>{table}
      <div>{next&&<a data-inquiry href={storyHref(iso,next)}>{zh?'核对可比年 ':'Check comparable year '}{next}</a>}{open}</div></>
  }
  const step=(n:number)=>rateChange(n,zh,true).text
  const ref=context?.topic==='jobs'&&context.year!==year&&context.country===iso&&ask.inherited
    ?cross(snapshot,iso,context.year,mode)?.rows.find(r=>r.iso===iso):null
  const changed=ref&&ref.du!=null&&ref.dy!=null&&(Math.sign(ref.du)!==Math.sign(du)||Math.sign(ref.dy)!==Math.sign(dy))
  const difference=deltaValue(cells[3].value!,cells[1].value!)
  const detail=zh?'青年减总体':'Youth − total'
  const gap=<span>{detail} · {ask.gap!=='change'&&<>{value(difference)} {zh?'个百分点':'pp'}　</>}
    {ask.gap!=='level'&&<b>{step(dg)}</b>}</span>
  return <>
    <strong role="status"><span>{label}</span>{changed?(zh?'与 '+context!.year+' 年不同。':'Unlike '+context!.year+'. '):''}
      {jobsTitle({headline:du,youth:dy,gap:dg},zh)}</strong>
    {ask.counts&&<b>{zh?'比例推不出人数，还缺这两年对应年龄组的劳动力人数。':'Rates cannot give counts. We need the size of each age group’s labour force in both years.'}</b>}
    {ask.gap&&<b>{gap}</b>}
    <table className="inquiryNumbers"><thead><tr>
      <th>{zh?'失业率':'Rate'}</th><th>{year-1}</th><th>{year}</th><th>{zh?'变化 (百分点)':'Change (pp)'}</th>
    </tr></thead><tbody>{[du,dy].map((v,j)=><tr key={j}>
      <th scope="row">{j?youth:total}</th>
      {cells.slice(2*j,2*j+2).map(c=><td key={c.year}>{value(c.value!)}%</td>)}
      <td aria-label={step(v)} data-direction={changeDirection(v)}>{v===0?(zh?'持平':'Flat'):(v>0?'↑ ':'↓ ')+value(Math.abs(v))}</td>
    </tr>)}</tbody></table>
    {!ask.gap&&gap}
    {ask.compare&&<b>{m.hits?
      (mode==='pair'?(zh?'两组方向':'Both directions'):(zh?'差值变化方向':'Gap direction'))+' · '+m.hits.length+'/'+m.n+
        (zh?' 可比经济体符合，含':' comparable economies match incl. ')+name(country)+' · '+
        (m.hits.filter(i=>i!==country).map(name).join(', ')||(zh?'没有其他符合者':'No other matches')):
      zh?'参照不可比':'Reference unavailable'}</b>}
    {table}
    <div className="inquiryLinks"><a data-inquiry href={crossHref(country,year,mode,ask.target,lens,snapshot.batch_id)}>{zh?'看其他经济体':'Compare economies'} →</a>
      {open}{follow({...focus,country:iso})}</div>
    <p><b>{zh?'分母不同　':'Different bases · '}</b>{zh?'总体含青年，分母是全部劳动力。青年只看 15–24 岁劳动力。各年龄组权重不同，变化可以相互抵消。':
      'Total covers the full labour force, including youth. Youth covers only those aged 15–24 in the labour force. Changes can offset one another.'}</p>
    <p><b>{zh?'可能原因　':'Possibilities · '}</b>{zh?'入门岗位需求变化或毕业生集中求职，都可能影响青年失业率。':'Entry-level hiring and graduate job searches can both affect youth unemployment.'}</p>
    <p><b>{zh?'还缺证据　':'Missing evidence · '}</b>{zh?'仅凭两组比例不能确定原因，还缺岗位、新增求职者和分年龄参与率。':'Rates cannot prove causality. Check vacancies, new job seekers and participation by age.'}</p>

  </>
}

function Study({snapshot,focus,name,follow,change}:{
  snapshot:Snapshot,focus:Focus,name:(iso:string)=>string,follow:(f:Focus)=>React.ReactNode,change:(m:boolean)=>void
}){
  const {zh}=useLanguage()
  const {topic,country:iso,year,end,mode=false}=focus
  const e=snapshot.economies.find(e=>e.iso===iso)
  if(!e||topic==='jobs')return null
  const groups=[false,true].map(m=>topicSeries(e,topic,end,undefined,m))
  const rows=groups[+mode],i=rows.findIndex(r=>r.year===year)
  const row=rows[i]
  if(!row)return <strong role="status">{zh?'该年不在可核对的窗口内。':'This year lies outside the study window.'}</strong>
  const first=rows[0].year
  const {labels,insight,calc,test,check}=topicCopy(topic,first-1,zh,mode)
  const {text}=topicReading(topic,row,row.conflict?undefined:rows[i-1],zh,mode)
  const prices=topic==='prices',growth=topic==='growth'
  const options=prices?labels:growth?(zh?['失业率年差','失业率水平']:['Annual change','Unemployment level']):
    (zh?['滞后 1 年','滞后 2 年']:['Lag 1 year','Lag 2 years'])
  const {n,hits,count}=exceptions(topic,rows,growth&&mode)
  const hikes=topic==='rates'&&exceptions(topic,rows,false,true)
  const missing=rows.filter(r=>r.a==null||r.b==null).map(r=>r.year)
  const {common,excluded,only}=growth?growthBasis(groups,iso):{common:[],excluded:[],only:[]}
  const index=prices&&<>{labels[1]} · {row.b==null?(zh?'断链':'Broken chain'):topicValue(row.b,'')}</>
  const correlation=(v?:number)=>v==null?'—':Math.abs(v)>0&&Math.abs(v)<1e-6?v.toPrecision(3):v.toFixed(6)
  const r=common[+mode]?.r
  const partner=growth&&comparisonHref(iso,growthPlan(first,end,mode))+'&pairRef='+snapshot.batch_id+'&topicEnd='+end+(mode?'&topicMode=1':'')
  const cases=(zh?'政策年':'Policy years')+' · '+first+'–'+end
  return <>
    <strong role="status">{name(iso)} · {prices?year:growth?first+'–'+end:cases} · {growth?
      <>{zh?'实际 GDP 增速与失业率':'Real GDP growth & unemployment'} · {zh?'共同样本':'Common sample'} n = {common[0].points.length}
        <br/>{options[0]} r = {correlation(common[0].r)} → {options[1]} r = {correlation(common[1].r)}
        <br/>{options[+mode]} · {r==null?(zh?'配对不足或无变异':'Too few pairs or no variation'):
          (r>0?(zh?'正相关':'Positive'):r<0?(zh?'负相关':'Negative'):(zh?'零相关':'Zero'))+
          (Math.abs(r)<.1?(zh?'，接近零':' · near zero'):'')}</>:prices?
      <>{mode?index:text}<span>{mode?text:index}</span></>:
      <>{options[+mode]} · n = {n}<br/>{test} · {count?hits.length+'/'+count:(zh?'无配对降息':'No paired cuts')}
        <br/>{zh?'年末净变化无法代表年内每次操作。':'A net December change cannot identify individual policy moves.'}</>}</strong>
    <div className="inquiryModes">{options.map((o,j)=><button type="button" key={j} aria-pressed={+mode===j} onClick={()=>change(!!j)}>{o}</button>)}</div>
    {!!excluded.length&&<span>
      {zh?'共同样本排除':'Excluded from both correlations'} · {excluded.join(', ')}
      {!!only.length&&<><br/>{zh?'仅能配对水平':'Levels only'} · {only.join(', ')}</>}
      <br/>{zh?'下方反例、专题和配对分析均使用当前口径的全部配对':'Exceptions, the topic page and pair analysis use all pairs for the selected definition'} · n = {n}
    </span>}
    {!prices&&<span>{year} · {text}</span>}
    <span>{topic==='rates'?(zh?'放缓对应政策年':'Policy years followed by slower growth'):
      test+' · '+(count?hits.length+'/'+count:'—')}　{hits.map(h=>h.year).join(', ')||'—'}</span>
    {hikes&&<span>{zh?'净加息后增速未放缓':'Growth did not slow after a hike'} · {hikes.count?hikes.hits.length+'/'+hikes.count:(zh?'无配对加息':'No paired hikes')}</span>}
    {!!missing.length&&<span>{zh?'缺测、未配对或断链':'Missing, unpaired or unlinked'} · {missing.join(', ')}</span>}
    <details className="inquiryProof" onToggle={event=>{
      if(!event.currentTarget.open)return
      const panel=event.currentTarget.querySelector<HTMLElement>('.topicAudit')
      const tr=panel?.querySelector('tr[aria-current]')
      if(panel&&tr)panel.scrollTop+=tr.getBoundingClientRect().top-panel.getBoundingClientRect().top-panel.clientHeight/2
    }}>
      <summary>{zh?'核对逐年原值、来源与算法':'Check annual inputs, sources & calculation'}</summary>
      <p>{calc}</p>
      {growth&&<p>Pearson r = Σ(x−x̄)(y−ȳ) / √(Σ(x−x̄)² × Σ(y−ȳ)²) · {zh?'共同年份':'Shared years'} {common[0].points.map(p=>p.x_period).join(', ')}</p>}
      <TopicTable {...{snapshot,rows,topic,iso,selected:year,alternate:mode}}/>
    </details>
    <div className="inquiryLinks"><a data-inquiry href={topicLink(topic,iso,year,end,mode)}>{zh?'专题与反例':'Study & exceptions'} →</a>
      {partner&&<a data-inquiry href={partner}>{zh?'分析这两项指标':'Analyze this pair'} →</a>}
      {n>0&&follow(focus)}</div>
    <p>{insight} {check}</p>
  </>
}
