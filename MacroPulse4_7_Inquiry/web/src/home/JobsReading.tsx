import { download } from '../comparison/comparisonFormat.ts'
import { deltaValue } from '../comparison/comparisonModel.ts'
import { jobLevels } from './jobsWindow.ts'
import { jobsTitle } from './jobsTitle.ts'
import { Fragment, useRef, useLayoutEffect, useState } from 'react'
import { BackToChart } from './BackToChart.tsx'
import { ArrowUpRight } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import { changeDirection, metrics, type Snapshot } from '../shared/model.ts'
import { evidenceStamp } from '../shared/evidence.ts'
import type { Labor, LaborInput } from '../workspace/judgment.ts'
import { gapParts, rateChange } from './jobsSummary.ts'
import { laborWindow, pointDelta } from './storyRoute.ts'
import { matchesJobs, currentShares, decade, shareExceptions, type JobsWindow } from './jobsWindow.ts'
import { shareLabels, shareLink } from '../explore/laborShares.ts'


import './jobsReading.css'

type AvailableInput = LaborInput & {version?:string}
export type JobsData = Labor & {available_inputs?: AvailableInput[]}

const rate=(v:number)=>String(v)+'%'

function movement(value:number,zh:boolean,findings:boolean){
  const {direction,text}=rateChange(value,zh,findings)
  return <strong data-direction={direction}>{text}</strong>
}

export function jobsAnswer(changes:Labor['changes'],zh:boolean,findings:boolean){
  const headline=movement(changes.headline,zh,findings)
  const youth=movement(changes.youth,zh,findings)
  return <p className="storyAnswer">{zh?
    <>总体失业率{headline}。<br/>15–24 岁青年失业率{youth}。</>:
    <>The headline rate {headline}. For ages 15–24, it {youth}.</>}</p>
}

export function JobsFinding({data,name,loading,children}:{data:Labor|null,name:string,loading:boolean,children?:React.ReactNode}){
  const {zh}=useLanguage()
  const box=useRef<HTMLDivElement>(null)
  const height=useRef(0)
  useLayoutEffect(()=>{
    if(!data||!box.current)return
    const node=box.current
    const watch=new ResizeObserver(()=>height.current=node.offsetHeight)
    watch.observe(node)
    return ()=>watch.disconnect()
  },[data])
  if(!data)return <div className="storyFinding" style={{minHeight:loading?height.current:0}} role="status"><h1 tabIndex={-1}>{loading?(zh?'正在核对两组失业率…':'Checking both rates…'):
    (zh?'这两年无法比较两组失业率':'These rates cannot be compared for this pair')}</h1></div>
  const {move,amount,unit}=gapParts(data,zh)
  const year=data.year
  return <div className="storyFinding" ref={box}>
    <h1 tabIndex={-1}>{zh?year+' 年'+name:name+' · '+year+' — '}{jobsTitle(data.changes,zh)}</h1>
    <div className="storyAnswer" role="status" aria-atomic="true">
      <div className="jobRow"><span>{zh?'失业率':'Rate'}</span><span>{year-1}</span><span>{year}</span><span>{zh?'变化 · 百分点':'Change (pp)'}</span></div>
      {[data.changes.headline,data.changes.youth].map((v,i)=><div key={i} className="jobRow" data-fine={!!v&&Math.abs(v)<.001||undefined}>
        <b>{i?<>{zh?'青年':'Youth'} <small>15–24</small></>:zh?'总体':'Total'}</b>
        {data.inputs.slice(i*2,i*2+2).map(r=><span key={r.period}>{Number(r.value.toFixed(3))===r.value?r.value.toFixed(3):r.value}%</span>)}
        <strong aria-label={rateChange(v,zh,true).text}>{v===0?(zh?'持平':'Flat'):(v>0?'↑ ':'↓ ')+pointDelta(v)}</strong>
      </div>)}
    </div>
    <div className="gapNote">{zh?'青年减总体':'Youth − total'}　{data.gaps.map(v=>Number(v.toFixed(3))===v?v.toFixed(3):v).join(' → ')} {zh?'个百分点，':'pp · '}<b>{move}{amount}{unit}</b></div>
    <div className="jobTools">
      <a className="storyProof" href="#story-evidence">{zh?'核对原值和算法':'Check inputs'}</a>
      <a href="#jobs-why">{zh?'看解释':'Why?'}</a>
      {children}
    </div>
  </div>
}

export function JobsValues({year,inputs,gaps}:{year:number,inputs:LaborInput[],gaps?:number[]}){
  const {zh}=useLanguage()
  const periods=[year-1,year]
  return <table><thead><tr><th scope="col">{zh?'失业率':'Unemployment'}</th>
    {periods.map(y=><th scope="col" key={y}>{y}</th>)}</tr></thead>
    <tbody>{['unemployment_rate','youth_unemployment_rate'].map((indicator,index)=><tr key={indicator}>
      <th scope="row">{index?(zh?'青年':'Youth'):(zh?'总体':'Total')}</th>
      {periods.map(y=>{
        const row=inputs.find(r=>r.indicator_id===indicator&&r.period===y+'-01-01')
        return <td key={y}>{row?rate(row.value):(zh?'缺少':'Unavailable')}</td>
      })}
    </tr>)}</tbody>
    {gaps&&<tfoot><tr><th scope="row">{zh?'青年减总体':'Youth minus overall'}</th>
      {gaps.map((v,i)=><td key={periods[i]}>{v} {zh?'百分点':'pp'}</td>)}</tr></tfoot>}
  </table>
}

export function JobsAvailable({data}:{data:JobsData}){
  const {zh,tr}=useLanguage()
  const inputs=data.available_inputs??[]
  if(!inputs.length)return <p>{zh?'这两年没有可单独核对的原值。':'No individual readings can be verified for these years.'}</p>
  const stamp=evidenceStamp(data)
  return <div className="storyEvidence storyAvailable">
    <h2>{zh?'可核对的原值':'Available original readings'}</h2>
    <JobsValues year={data.year} inputs={inputs}/>
    <p>{zh?'归档版本一致且四个年值齐全时，才计算差值和变化。':
      'A common vintage and four annual values are required to calculate the gap and changes.'}</p>
    <details><summary>{zh?'核对每格来源和版本':'Sources and vintages by cell'}</summary>
      <p>{zh?'数据批次':'Data batch'} {stamp.batch} · {zh?'本机读取':'Local read'} {stamp.retrieved}</p>
      {inputs.map(r=><p key={r.period+r.indicator_id}>{tr(metrics[r.indicator_id].label)} · {r.period.slice(0,4)} · {r.source.code} · {r.vintage}{r.version&&r.version!==r.vintage?' · '+r.version:''}</p>)}
    </details>
  </div>
}

export function JobsIssues({issues}:{issues:Labor['issues']}){
  const {zh,tr}=useLanguage()
  return <>{issues.map(i=>{
    const reason=i.reason==='missing'?(zh?'缺少年度观测':'Annual observation missing'):
      i.reason==='vintage'?(zh?'归档版本不一致':'Vintages differ'):
      i.reason==='conflict'?(zh?'记录冲突':'Conflicting records'):
      (zh?'观测未通过口径核对':'Observation failed validation')+' ('+i.reason+')'
    return <p key={i.indicator_id+i.period}>{tr(metrics[i.indicator_id].label)} · {i.period.slice(0,4)} · {reason}</p>
  })}</>
}

export function StoryReading({d,snapshot,findings}:{d:Labor,snapshot:Snapshot,findings:boolean}){
  const {zh}=useLanguage()
  const {gap}=d.changes
  const stamp=findings?evidenceStamp(d):null
  const info=currentShares(d)
  const y=d.year
  return <section className="storyReading">
    <div id="jobs-why" tabIndex={-1}>
      <BackToChart/>
      <h2>{zh?'两组数字，两个分母':'Two different denominators'}</h2>
      {!findings&&<p>{zh?'青年失业率与总体失业率的差值（青年减总体）从 '+(d.year-1)+' 年的 '+d.gaps[0]+' 个百分点变为 '+d.year+' 年的 '+d.gaps[1]+' 个百分点。':
        'The youth rate minus the headline rate was '+d.gaps[0]+' percentage points in '+(d.year-1)+' and '+d.gaps[1]+' in '+d.year+'.'}</p>}
      <p>{zh?'总体失业率以全部劳动力为分母，已包含青年。青年失业率只看 15–24 岁劳动力。若有人退出求职，失业率下降时就业人口占比也可能下降。判断就业人数变化，还需核对同口径人数或结合 15 岁及以上人口总数计算。':
        'The overall rate uses the entire labour force, including youth. The youth rate covers ages 15–24. If people stop looking for work, both unemployment and the employment share can fall. Check employment counts or combine the share with the population aged 15+ to assess headcount.'}</p>
      <p>{zh?'青年更依赖入门岗位，招聘变化可能先影响他们。另一种解释是毕业生集中开始求职。要区分两者，还缺入门岗位数和分年龄参与率。':
        'Hiring for entry-level jobs may affect young people first. Graduates entering the labour force could also shift the rate. We lack entry-level openings and participation by age.'}</p>
      {info&&!info.issue&&info.exceptions.includes(y)&&<p>{zh?'这两年总体失业率下降，就业人口占比却没有上升。':'Unemployment fell here without a rise in the employment share.'}</p>}
      <a id="why-pair" href={shareLink('check',d.country,{from:String(y-1),through:String(y)})}>
        {zh?'核对劳动参与率和就业人口占比':'Check participation and employment shares'} · {y-1}–{y}</a>
      <a id="why-history" href={shareLink('check',d.country,{from:String(Math.max(1801,y-9)),through:String(y)})}>
        {zh?'失业率下降时，就业人口占比一定会上升吗？查反例':'Does a lower unemployment rate imply a higher employment share? Find exceptions'} →</a>
      <h3>{zh?'什么会改变这个判断？':'What could change this reading?'}</h3>
      <p>{zh?'等两组年值同时更新，再用相同口径比较。若差距反向变化，或修订改变了原来的方向，就需要重看解释。两年数据无法确认长期趋势或政策效果。':
        'Compare again when both annual rates update. Revisit the interpretation if the gap changes direction or a revision reverses either move. Two years cannot establish a trend or policy effect.'}</p>
    </div>
    <div className="storyEvidence" id="story-evidence" tabIndex={-1}>
      <BackToChart/>
      <h2>{zh?'原值与来源':'Values and sources'}</h2>
      <JobsValues year={d.year} inputs={d.inputs} gaps={findings?d.gaps:undefined}/>
      <div className="gapCalc">
        {zh?'差距变化 = 青年年变化 − 总体年变化':'Gap change = youth change − overall change'}
        <b>{signed(d.changes.youth)} − ({signed(d.changes.headline)}) = <span data-direction={changeDirection(gap)}>{signed(gap)} {zh?'个百分点':'pp'}</span></b>
      </div>
      <p>{zh?'图上读数通常保留至多三位小数，变化量和差距都用原值计算。':
        'Chart labels usually show up to three decimals. Changes and gaps use the original values.'}</p>
      <p>{zh?'世界银行 · ILO 年度模型估计':'World Bank · Annual ILO model estimates'}</p>
      {[d.inputs[0],d.inputs[2]].map(r=><a href={'https://data.worldbank.org/indicator/'+r.source.code} target="_blank" rel="noreferrer" key={r.source.code}>
        {r.source.code} <ArrowUpRight size={14}/></a>)}
      <details>
        <summary>{zh?'核对计算与时间':'Check calculations and timing'}</summary>
        <p>{zh?'年变化为本年减上年，差距为青年减总体。':'Changes are current minus prior. The gap is youth minus overall.'}</p>
        <p>{zh?'资料版本':'Vintage'} {d.inputs[0].vintage} · {zh?'本机读取':'Local read'} {stamp?.retrieved??snapshot.retrieved}</p>
        {stamp&&<p>{zh?'数据批次':'Data batch'} {stamp.batch} · {zh?'方法':'Method'} {d.method}
          {stamp.revision&&' · '+(zh?'批次修订 ':'Batch revision ')+stamp.revision}</p>}
        {d.inputs.map(r=><p key={r.period+r.indicator_id}>{r.source.code} · {r.period.slice(0,4)} · {zh?'发布':'Release'} {r.publication??(zh?'无法核实':'Unverified')} · {zh?'收录':'Collected'} {r.retrieval_time??'—'}</p>)}
      </details>
    </div>
  </section>
}

function signed(n:number){return (n>0?'+':n<0?'−':'')+pointDelta(n)}

export function JobsHistory({data,end,selected,select,setEnd,loading,origin,follow,snapshot,confirmed,children}:{
  data:JobsWindow|null,end:number,selected:number,select:(year:number,restore?:boolean)=>void,setEnd:(year:number|null)=>void,
  loading:boolean,origin?:number,follow:boolean,snapshot:Snapshot,confirmed:boolean,children:React.ReactNode
}){
  const {zh}=useLanguage()
  const scope=data?.country+'-'+end
  const [,refresh]=useState(0)
  const rows=data?decade(data,end):[]
  const valid=rows.filter(row=>row.length===3)
  const reverse=valid.filter(([,a,b])=>a*b<0)
  const flat=valid.filter(([,a,b])=>!a||!b).length
  const gaps=rows.length-valid.length
  const peak=Math.max(0,...valid.flatMap(([,a,b])=>[Math.abs(a),Math.abs(b)]))
  const step=10**(Math.floor(Math.log10(peak))-1)
  const limit=peak>0&&Number.isFinite(peak)?step?Number((Math.ceil(peak/step)*step).toPrecision(3)):peak:0
  const current=valid.find(([y])=>y===selected)
  const base=origin&&origin!==selected&&valid.some(([y])=>y===origin)?origin:end
  const original=valid.find(([y])=>y===base)
  const same=valid.filter(([,a,b])=>a*b>0)
  const bigger=valid.filter(([,a,b])=>Math.abs(a)>Math.abs(b))
  const high=Math.max(0,...valid.map(r=>r[2]))
  const beats=([,a,b]:number[])=>Math.abs(a)<Math.abs(b)
  const rises=same.filter(r=>r[1]>0),falls=same.filter(r=>r[1]<0)
  const sets=[valid,same,rises,falls]
  const names=zh?['全部','同向','同升','同降']:['All','Same way','Both up','Both down']
  // This is a visual highlight, never a filter on the data or the CSV.
  // Keep it with the history entry so a return from the lab is reversible.
  const choice=history.state?.jobGroup
  const group:number=choice?.scope===scope&&sets[choice.index]?.length?choice.index:0
  useLayoutEffect(()=>{
    // A longer heading or multiple exceptions can displace the focused year.
    const el=document.activeElement
    if(!el?.matches('.yearsPanel button:focus'))return
    const box=el.getBoundingClientRect()
    const safe=document.querySelector('.phoneBar')?.getBoundingClientRect().top||innerHeight
    if(box.top<0||box.bottom>safe)el.scrollIntoView({block:'center'})
  },[selected,loading,zh])
  function mark(index:number){
    history.replaceState({...history.state,jobGroup:{scope,index:index===group?0:index}},'')
    refresh(n=>n+1)
  }
  const marked=sets[group]
  const newest=Math.max(end,data?.latest_year??0)
  function save(){
    if(!data||!confirmed)return
    const levels=jobLevels(data,end)
    download(data.country+'-jobs-'+end,snapshot,[
      ['country','year','U0_pct','U1_pct','Y0_pct','Y1_pct','dU_pp','dY_pp','gap_change_pp','distance_change_pp','status','vintage','selected','method','source'],
      ...rows.map(([y,a,b],k)=>{
        const cells=[levels[k][1],levels[k+1][1],levels[k][2],levels[k+1][2]]
        const [u,U,v,V]=cells.map(c=>typeof c==='string'?null:c[0])
        const ok=typeof a==='number'&&b!=null
        return [data.country,y,u,U,v,V,ok?a:null,b??null,ok?deltaValue(b,a):null,
          ok?deltaValue(Math.abs(deltaValue(V!,U!)),Math.abs(deltaValue(v!,u!))):null,
          ok?(!a||!b?'flat':a*b<0?'opposite':'same'):String(a),
          cells.map(c=>typeof c==='string'?c:c[1]).join('/'),selected,data.method,'World Bank SL.UEM.TOTL.ZS / SL.UEM.1524.ZS']
      })
    ])
  }
  const changed=end!==selected
  const labels=zh?['总体','青年']:['Total','Youth']
  const unit=zh?'百分点':'pp'
  const why=(code:string)=>code==='missing'?(zh?'缺值':'N/A'):code==='vintage'?(zh?'异版':'Edition'):
    code==='conflict'?(zh?'冲突':'Conflict'):code==='source'?(zh?'异源':'Source'):(zh?'不可比':'Invalid')
  const missing=zh?'不可比':'Unavailable'
  const next=data?.adjacent?.find(r=>!r.issues.length&&matchesJobs(r,snapshot,data.country,r.year))?.year??data?.latest_year
  const size=(a:number,b:number)=>a<0&&b<0?(zh?'总体降幅更大':'Larger overall fall'):a>0&&b>0?(zh?'总体升幅更大':'Larger overall rise'):(zh?'总体变化更大':'Larger total move')
  const restore=(changed||base!==end)&&<button key="primary" className="yearsAction" onClick={()=>select(base,true)}
    aria-label={zh?undefined:(base!==end?'Restore ':follow?'Follow latest ':'Window end ')+base}>
    ↶ {base!==end?(zh?'恢复原选':'Restore'):follow?(zh?'回到最新':'Latest'):(zh?'回到窗末':'End')} {base}</button>
  if(!rows.length)return <><div role="status" className="yearsPanel">{loading?(zh?'核对历史…':'Checking history…'):(zh?'缺少可核实的历史序列。':'History cannot be verified.')} {restore}</div>{children}</>
  const compare=zh?'反向':'opposite'
  const others=reverse.filter(([y])=>y!==selected)
  function exception(y:number,primary=false){
    return <button key={primary?'primary':y} className="yearsAction" onClick={()=>select(y)}
      aria-label={zh?'看 '+y+' 年反向变化':'See opposite moves in '+y}>
      {changed?(zh?'看 ':'See ')+y+' ↕':zh?'看 '+y+' 年反向变化':'See '+y+' ↕'} →</button>
  }
  function keys(event:React.KeyboardEvent<HTMLDivElement>){
    if(!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return
    event.preventDefault()
    const nodes=Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>('button'))
    const index=nodes.indexOf(event.target as HTMLButtonElement)
    const target=event.key==='Home'?0:event.key==='End'?nodes.length-1:index+(event.key==='ArrowLeft'?-1:1)
    nodes[target]?.focus()
    nodes[target]?.click()
  }
  function plot(bars:boolean){
    return <div data-extent={bars&&!limit?(valid.length?'zero':'empty'):undefined} className={bars?'yearsPlot magnitude':'yearsPlot matrix'} onKeyDown={keys}>
      {rows.map((row,i)=>{
        const [y,a,b]=row
        const unknown=typeof a!=='number'||b===undefined
        const split=!unknown&&a*b<0
        const larger=!unknown&&Math.abs(a)>Math.abs(b)
        const match=!!group&&marked.some(r=>r[0]===y)
        const text=y+' · '+(unknown?missing+' · '+why(String(a)):
          labels[0]+' '+signed(a)+' '+unit+' · '+labels[1]+' '+signed(b)+' '+unit+(split?' · '+compare:'')+(larger?' · '+size(a,b):'')+(!a||!b?(zh?' · 含持平':' · includes flat'):'')+(match?' · '+names[group]:''))
        return <Fragment key={y}>
          {i%5===0&&<div aria-hidden="true" className="yLabels">{bars?limit?<><span>+{limit}</span>0<span>−{limit}</span></>:<span>{valid.length?'0':'—'}</span>:
            <><span>{zh?'年份':'Year'}</span><b>{labels[0]}</b><b>{labels[1]}</b></>}</div>}
          <button aria-label={text} title={text} data-total={larger||undefined} data-split={split||undefined}
            data-match={match||undefined}
            aria-pressed={y===selected} tabIndex={y===selected?0:-1} onClick={()=>select(y)}>
            <span>{y}</span>
            {bars?<b aria-hidden="true">{unknown?'×':[a,b].map((n,j)=>
              <i key={j} data-tiny={n!==0&&Math.abs(n)<limit/25?(n>0?'↑':'↓'):undefined} data-flat={n===0||undefined} style={{height:Math.abs(n)/(limit||1)*50+'%',[n>0?'bottom':'top']:'50%'}}/>)}</b>:
              [a,b].map((n,j)=><b key={j}>{unknown?'×':Number(n)>0?'↑':Number(n)<0?'↓':<small>{zh?'— 平':'Flat'}</small>}</b>)}
            <em>{unknown?why(String(a)):split?(zh?'↕ 反向':'Opp.'):larger?(zh?a<0?'总降更多':'总升更多':a<0?'Total ↓↓':'Total ↑↑'):y===selected?(zh?'选中':'Here'):''}</em>
          </button>
        </Fragment>
      })}
    </div>
  }
  return <section className="yearsPanel" aria-label={zh?'逐年比较失业率变化':'Annual changes in unemployment'} aria-busy={loading}>
    <div className="yearsTop">
      <label className="yearWindow"><b>{rows[0][0]}–{end} · {zh?'年变化':'Annual change'}</b> ⌄
        <select aria-label={rows[0][0]+'–'+end+(zh?' · 选择十年窗口，查看末年':' · Choose ten years and view the last year')}
          value={follow?'':end} onChange={e=>setEnd(Number(e.target.value)||null)}>
          <option value="">{zh?'跟随本批最新':'Latest in batch'}</option>
          {Array.from({length:newest-Math.min(end,laborWindow.first)+1},(_,i)=>newest-i).map(y=>
            <option key={y} value={y}>{y-9}–{y}</option>)}
        </select>
      </label>
      {!current&&!loading&&next&&<button className="yearsAction recoverYear" onClick={()=>setEnd(next)}>{zh?'查看可比年 ':'Compare in '}{next} →</button>}
      {restore||!!others.length&&exception(others[0][0],true)}
      {others.slice(restore?0:1).map(([y])=>exception(y))}
    </div>
    <div className="yearsLegend">{valid.length?<>{valid.length}{zh?' 次可比，':' comparable · '}
      <b>{same.length}{zh?' 次同向':' same way'}</b>{same.length>0&&(zh?'，其中 '+same.filter(beats).length+' 次青年变化更大':' · youth moved more in '+same.filter(beats).length+'/'+same.length)}
      {flat>0&&<> · {flat} {zh?'含持平':'with a flat rate'}</>}
      {!reverse.length&&<> · {zh?'未见反向':'No opposite moves'}</>}</>:zh?'无可比年':'No comparable pairs'}
      {gaps>0&&<> · {gaps} {missing} {rows.map(r=>r.length===2&&<span key={r[0]}> {r[0]} {why(r[1])}</span>)}</>}
    </div>
    <div className="yearsLegend sizeKey"><b>■ {labels[0]}</b>　<b>▧ {labels[1]}</b>　{unit}<span>{zh?'点年份看原值':'Select a year'}</span></div>
    {plot(true)}
    {(changed||base!==end)&&original&&<div className="originalYear">
      <span>{unit}</span><b>{labels[0]}</b><b>{labels[1]}</b>
      {current&&<><span>{zh?'当前':'Current'} {selected-1}–{selected}</span>
        <b>{signed(current[1])}</b><b>{signed(current[2])}</b></>}
      <span>{origin!=null&&origin!==selected?(zh?'原选':'Original'):(zh?'窗口末年对照':'Window end')} {base-1}–{base}</span>
      <b>{signed(original[1])}</b><b>{signed(original[2])}</b>
    </div>}
    {children}
    <div className="yearCases">
      {high>0&&valid.filter(r=>r[2]===high).map(([y])=><button key={y} onClick={()=>select(y)}>{zh?'青年升幅最大':'Largest youth rise'} {y}</button>)}
      {bigger.map(([y,a,b])=><button key={'b'+y} onClick={()=>select(y)}>{size(a,b)} {y}</button>)}
      {data?.latest_year&&<a href={'?story=jobs&country='+data.country}>{zh?'最新':'Latest'} {data.latest_year}</a>}
      {data&&<a id="jobCompare" href={'?page=comparison&country='+data.country+'&metric=unemployment_rate'}>{zh?'跨国比较':'Compare countries'}</a>}
    </div>
    <div className="yearsLegend yearCounts">
      <b>{zh?'青年变化幅度更大':'Larger absolute youth change'}</b>
      <span>{reverse.length} {compare} · {flat} {zh?'含持平':'with flat'} · {gaps} {missing} · {zh?'等幅':'Equal size'} {valid.length-valid.filter(beats).length-bigger.length}</span>
    </div>
    <div className="yearGroups" role="group" aria-label={zh?'青年变化幅度更大的次数占比，按方向标出年份':'Share of larger absolute youth changes. Highlight years by direction'}>
      {sets.map((set,i)=><button key={i} disabled={!set.length} aria-pressed={group===i} onClick={()=>mark(i)}>
        {names[i]} <b>{set.length?set.filter(beats).length+'/'+set.length:zh?'无样本':'No sample'}</b>
      </button>)}
    </div>
    {!!group&&<div role="status" className="yearsLegend">{zh?'下划线标出':'Underlined · '}{names[group]} · {marked.map(r=>r[0]).join(', ')}</div>}
    {plot(false)}
    {confirmed&&<><BackToChart/><button className="secondary jobCsv" onClick={save}>{zh?'下载逐年复算表':'Annual calculations'} CSV</button></>}
  </section>
}

export function JobsContext({country,year,data,snapshot,end}:{
  country:string,year:number,end:number,data:JobsWindow|null,snapshot:Snapshot
}){
  const {zh,tr}=useLanguage()
  const lang=zh?0:1
  const info=data&&currentShares(data)
  const row=info&&!info.issue&&info.start===year-1&&info.end===year?info:null
  const other=data&&shareExceptions(data,end).findLast(y=>y!==year)
  const link=(y:number)=>shareLink('check',country,{from:String(y-1),through:String(y)})
  const place=tr(snapshot.economies.find(e=>e.iso===country)?.name??country)
  return <div className="jobsContext">
    {data&&<div className="jobReason" tabIndex={-1}>
      <small>{place} · {year-1} → {year}</small>
      <h2>{data.direction==='opposite'?(zh?'为何能一升一降？':'How can they move apart?'):
        data.direction==='flat'?(zh?'持平意味着什么？':'What does a flat rate mean?'):
        (zh?(data.changes.headline>0?'同升':'同降')+'，为何幅度'+(data.changes.gap?'不同？':'相同？'):
         data.changes.gap?'Why different magnitudes?':'Why the same change?')}</h2>
      <p>{zh?'青年计入总体。各年龄组的劳动力占比不同，失业率变化可能相互抵消。':
        'The total includes youth. Age groups have different weights in the labour force, so their changes can offset each other.'}</p>
      <p>{zh?'入门岗位变动和毕业生集中求职都可能影响青年失业率。还需核对岗位数、新增求职者和分年龄参与率。':
        'Hiring and graduate job searches can both affect the youth rate. We need vacancies, new job seekers and participation by age to tell them apart.'}</p>
    </div>}
    <a className="jointLink" href={link(year)}>
      <strong>{shareLabels.check[lang]} ↗</strong>
      <small>{zh?'核对当期':'Current pair'} · {year-1}–{year}</small>
      {row&&(['u','p','e'] as const).map(k=><div key={k}><span>{shareLabels[k][lang]}</span>
        <b>{row.facts[k+'.'+(year-1)]}% → {row.facts[k+'.'+year]}%</b></div>)}
      {row?.exceptions.includes(year)&&<b>{zh?'失业率下降，就业占比未升。':'Unemployment fell without a rise in the employment share.'}</b>}
      <span>{row?(zh?'占比不代表人数':'Shares are not counts'):(zh?'查看原表与可比性':'Check values and coverage')}</span>
    </a>
    {other&&<a className="alsoCheck" href={link(other)}>{zh?'另一期反例':'Another counterexample'} · {other-1}–{other}
      {zh?'　失业率下降，就业占比未升 ↗':' · Both fell or the share held flat ↗'}</a>}
  </div>
}

export function JobsExamples({ask,snapshot}:{ask:(s:string,example:string)=>void,snapshot:Snapshot}){
  const {zh}=useLanguage()
  const has=(iso:string,metric:string)=>snapshot.economies.some(e=>e.iso===iso&&e.cards.some(c=>c.indicator_id===metric&&c.latest))
  const mean=zh?'中国和日本过去十年平均通胀率谁高？':'Which had higher average inflation over the past ten years, China or Japan?'
  const growth=zh?'德国经济增长和失业率有什么关系？':'How are GDP growth and unemployment related in Germany?'
  return <div className="askExamples">
      <button data-example="ask" onClick={()=>ask('','ask')}>{zh?'提出新问题':'Ask a new question'} ↗</button>
      {['CHN','JPN'].every(iso=>has(iso,'cpi_inflation'))&&<button data-example="mean" onClick={()=>ask(mean,'mean')}>{zh?'对比中日十年平均通胀率':'Compare 10-year inflation averages in China and Japan'}</button>}
      {has('DEU','unemployment_rate')&&has('DEU','gdp_real_growth')&&<button data-example="growth" onClick={()=>ask(growth,'growth')}>{zh?'分析德国增长与失业率':'Explore German growth and unemployment'}</button>}
  </div>
}
