import { bilingual } from '../shared/bilingual.ts'
import { hosted, snapshotLabel } from '../shared/runtime.ts'
import { Supplement } from './Supplement.tsx'
import { useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { ChevronDown, Play, Table2, Upload } from 'lucide-react'
import { tabNames, type AnalysisTab, type CsvFlow } from './labTabs.ts'
import { useLanguage } from '../shared/Language.tsx'
import { useQuery } from '../shared/api.ts'
import { metrics, queryId, type Snapshot, type Metric } from '../shared/model.ts'
import { parseCsv, project, fields } from './localCsv.ts'
import { initial, loadCopy, saveCopy, copies, replaceFile, type Settings, type Result } from './localCopies.ts'
import './personal.css'

type Series = {
  key:Metric, count:number, stored:number, frequency:string, unit:string, first:string
  blocked:Record<string,number>
  last:{period:string,value:number,publication:string,vintage:string,retrieval_time:string,version:string,source:{code:string}|null}
}
export function Coverage({snapshot,country}:{snapshot:Snapshot,country:string}){
  const {zh,tr}=useLanguage()
  const [day,set]=useState(''),[year,choose]=useState('')
  const {data,error}=useQuery<Series[]>('/api/inventory?'+new URLSearchParams({country,day,year}),queryId(snapshot))
  return <>
    <label>{country} · {zh?'历史截止日':'As of'} <input type="date" value={day} onChange={e=>set(e.target.value)}/></label>
    <label>{zh?'观测年':'Observation year'} <select value={year} onChange={e=>choose(e.target.value)}>
      <option value="">{zh?'各自最近期':'Latest per series'}</option>
      {Array.from({length:160},(_,i)=>new Date().getFullYear()-i).map(t=><option key={t}>{t}</option>)}
    </select></label>
    {year&&<p>{zh?'只显示该年最后一个有效期。月度、季度不折算年均。':'Last valid period in that year only. No aggregation of monthly or quarterly series.'}</p>}
    <p>{zh?'截至当日 UTC 结束，核对发布、版本与该次采集。缺证排除，留空查看本批最新。':'Through end of day UTC. Requires release, vintage and retrieval of this revision. Blank shows latest.'}</p>
    <p>{zh?'主库批次':'Primary batch'} · {snapshot.batch_id.slice(0,12)}</p>
    <Supplement batch={queryId(snapshot)} country={country} day={day} year={year}/>
    {error||!data?<p role="status">{error||'…'}</p>:data.map(s=><p key={s.key}><b>{tr(metrics[s.key].label)}</b> · {s.frequency} · {s.count} {zh?'有效期 / 存档行':'periods / archived rows'} {s.stored}<br/>
      {s.count? <>{s.first} → {s.last.period} · {s.last.value} {s.unit} · {s.last.source?.code} · {zh?'发布':'Released'} {s.last.publication??'—'} · {zh?'版本':'Vintage'} {s.last.vintage} · {zh?'采集':'Retrieved'} {s.last.retrieval_time}</>:zh?'无可核实观测':'No verifiable observation'}
      {day&&s.stored>0&&<><br/>{zh?'未准入 / 发布缺证 / 晚于截止日':'Rejected / release unknown / after cutoff'} · {s.blocked.admission??0} / {s.blocked.unknown??0} / {s.blocked.later??0}</>}
    </p>)}
  </>
}

function Preview({p,zh,edit,labels}:{p:Settings,zh:boolean,edit:(p:Settings)=>void,labels:Record<string,string>}){
  const table=useMemo(()=>parseCsv(p.csv),[p.csv])
  if(!table)return <p>{zh?'检查 CSV 引号、行宽和表头，最多 128 列':'Check CSV quotes, row widths and header. Maximum 128 columns.'}</p>
  const {head,body}=table
  const years=body.map(row=>row[p.columns[1]]).filter(Boolean)
  const missing=body.filter(row=>p.columns.some(i=>i>=0&&!row[i])).length
  const duplicates=years.length-new Set(years).size
  return <section>
    <p>{zh?'字段预览 · 前三行':'Field preview · first three rows'} · {body.length} {zh?'行':'rows'} · {zh?'重复年份':'duplicate years'} {duplicates} · {zh?'含空值':'incomplete'} {missing}</p>
    <div className="localRows" tabIndex={0}>
      <table><thead><tr>{head.map((k,i)=><th key={i}>{k}</th>)}</tr></thead>
        <tbody>{body.slice(0,3).map((row,i)=><tr key={i}>{row.map((cell,j)=><td key={j}>{cell||'—'}</td>)}</tr>)}</tbody>
      </table>
    </div>
    <div className="localGrid">
      {fields.map((k,index)=><label key={k}>{labels[k]}
        <select value={p.columns[index]} onChange={e=>edit({...p,columns:p.columns.map((n,i)=>i===index?Number(e.target.value):n)})}>
          <option value={-2}>{zh?'请选择列':'Select column'}</option>
          {head.map((field,i)=><option key={i} value={i}>{i+1} · {field}</option>)}
          {[0,2,3,6].includes(index)&&<option value={-1}>{[p.country,'','annual','%','','',zh?'无':'None'][index]}</option>}
          {index>=5&&<option value={-3}>{zh?'同国年度 · 主库':'Annual · primary'} {k==='cpi'?'CPI':'U'}</option>}
        </select>
      </label>)}
    </div>
    <p>{zh?'无频率或单位列时，选 annual 或 % 即确认原值口径。主库只按同国同年匹配，缺年不替补。':'Selecting annual or % confirms input units. Primary data match the same country and calendar year only.'}</p>
  </section>
}

function Readings({result,p,labels,zh,sample=false,view}:{result:Result,p:Settings,labels:Record<string,string>,zh:boolean,sample?:boolean,view?:AnalysisTab}){
  const {points,model,common}=result
  const pair=view!=='factors',factors=view!=='pair'
  const excluded=factors?result.excluded:result.excluded.filter(row=>row[2]!=='OLS')
  const [index,select]=useState(0)
  const values=points.map(r=>r[2]),lo=Math.min(...values),hi=Math.max(...values)
  const unit=(key:string)=>p.change||key==='spread'?(zh?' 个百分点':' pp'):'%'
  const status:Record<string,string>=zh?
    {ok:'有效',short:'至少需 12 个共同年份',trend:'存在近线性时间趋势',collinear:'常量或共线',invalid:'数值不稳定'}:
    {ok:'OK',short:'Requires 12 common years',trend:'Near linear trend',collinear:'Constant or collinear',invalid:'Unstable fit'}
  const [year,x,y]=points[index]??[]
  const display=(n:number)=>sample||view?Number(n.toPrecision(4)):n
  const z=common.find(row=>row[0]===year)?.[3]
  const cx=(t:number)=>77+373*(t-p.start)/(p.end-p.start||1)
  const cy=(v:number)=>hi===lo?98:170-145*(v-lo)/(hi-lo)
  return <section className="localReadings">
    {sample&&!view&&<div className="sampleReading" aria-live="polite">
      <strong>{zh?'合成示例 · 实际工资增速':'Synthetic example · Real wage growth'}</strong>
      {points.length>0&&<p>{zh?
        `${year} 年，工资上涨 ${x}%，CPI 上涨 ${result.data[year].cpi}%，扣除物价影响后，实际工资增速为 ${y.toFixed(2)}%。`:
        `In ${year}, wages rose ${x}% and consumer prices rose ${result.data[year].cpi}%. Real wage growth was ${y.toFixed(2)}%.`}</p>}
    </div>}
    {result.official&&<details><summary>{zh?'本地主库匹配':'Local primary matches'} · {Object.entries(result.official).map(([k,rows])=>labels[k]+' '+Object.keys(rows).length+'/'+Object.keys(result.data).length).join(' · ')}</summary>
      <p>{zh?'批次':'Batch'} {result.batch}</p>
      {Object.entries(result.official).map(([k,rows])=>Object.entries(rows).map(([t,row])=><p key={k+t}>{t} · {row.code} · {result.data[t][k]}% · {zh?'发布':'Release'} {row.publication??'—'} · {zh?'版本':'Vintage'} {row.vintage}</p>))}
    </details>}
    {pair&&<p className="csvStat">{labels[p.y]} ({unit(p.y)}) · {p.start}–{p.end} · n={points.length} · r={result.r==null?(zh?'需至少三对且变量非常量':'Needs ≥3 nonconstant pairs'):display(result.r)}</p>}
    {pair&&!!points.length&&<>
      <svg viewBox="0 0 480 215" role="img" aria-label={labels[p.y]}>
        <g fill="currentColor" fontSize="17">
          {(hi===lo?[lo]:[lo,(hi+lo)/2,hi]).map((v,i)=><g key={i}>
            <line x1="77" x2="450" y1={cy(v)} y2={cy(v)} stroke="currentColor" opacity=".25"/>
            <text x="67" y={cy(v)+5} textAnchor="end">{Number(v.toPrecision(4))}</text>
          </g>)}
          {(p.start===p.end?[p.start]:[p.start,p.end]).map(t=><text key={t} x={cx(t)} y="201" textAnchor="middle">{t}</text>)}
        </g>
        <path d={points.map(([t,,v],i)=>(points[i-1]?.[0]===t-1?'L':'M')+cx(t)+' '+cy(v)).join(' ')} fill="none" stroke="var(--green)" strokeWidth="2"/>
        <path d={'M'+cx(year)+' 12v168'} stroke="currentColor" strokeDasharray="4 4"/>
        {points.map(([t,,v],i)=><circle key={t} cx={cx(t)} cy={cy(v)} r={i===index?7:4} fill={i===index?'currentColor':'var(--green)'} onClick={()=>select(i)}><title>{t} · {v}{unit(p.y)}</title></circle>)}
      </svg>
      <input type="range" aria-label={zh?'逐年读数':'Read by year'} aria-valuetext={String(year)} min={0} max={points.length-1} value={index} onChange={e=>select(Number(e.target.value))}/>
      <output>{year} · X {labels[p.x]} ({year-p.lag}) {x}{unit(p.x)} · Y {labels[p.y]} {display(y)}{unit(p.y)} · Z {labels[p.z]} {z==null?'—':z+unit(p.z)}</output>
    </>}
    {factors&&<p className="csvStat">Y ~ X{p.lag?'(t−'+p.lag+')':''} + Z · n={model.n} · {status[model.status]??model.status} · R²={model.r2==null?'—':display(model.r2)}</p>}
    {factors&&!!model.terms.length&&<div className="csvTerms" tabIndex={0}><table>
      <thead><tr><th>{zh?'变量':'Term'}</th><th>β</th><th>SE</th><th>HAC 95%</th></tr></thead>
      <tbody>{model.terms.map(t=><tr key={t.name}><th scope="row">{labels[t.name]}</th>
        <td>{display(t.estimate)}</td><td>{display(t.se)}</td>
        <td>[{display(t.low)}, {display(t.high)}]</td></tr>)}</tbody>
    </table></div>}
    <p>{zh?'配对用 X、Y，多因素还需同期 Z。滞后与差分可用起年前的数据。共用输入可能产生机械相关，不能推断因果。':'Pairs require X and Y, OLS also needs Z. Lags and differences can use earlier data. Shared inputs may induce correlation. No causal inference.'}</p>
    <details open={excluded.length>0&&excluded.length<6}><summary>{zh?'排除年份和原因':'Exclusions and reasons'} · {excluded.length}</summary>
      {excluded.map(([t,,kind])=><p key={t}>{t} · {kind==='OLS'?(zh?'仅多因素':'OLS only'):(zh?'两模型':'Both')} · {result.reasons[t].map(([field,when,reason])=>labels[field]+' ← '+when+' '+labels[reason]).join(' / ')}</p>)}
    </details>
    {pair&&<details><summary>{zh?'连续完整窗口 · 末年与 r':'Contiguous full windows · end year and r'} · {result.rolling.length}</summary>
      {result.rolling.map(([t,r])=><p key={t}>{t} · {r??'—'}</p>)}
    </details>}
    <details><summary>{zh?'逐年原值、公式结果与有效配对':'Inputs, formula output and matched pairs'}</summary>
      {Object.entries(result.data).map(([t,row])=><p key={t}>{t} · {Object.entries(row).map(([k,v])=>labels[k]+' '+(v==null?'—':v+(k==='spread'?' pp':'%'))).join(' / ')}</p>)}
      <pre>Year / X / Y / Z{(pair?points:common).map(([t,a,b])=>'\n'+[t,a,b,common.find(row=>row[0]===t)?.[3]??'—'].join(' / '))}</pre>
    </details>
    <small>{result.iso} · v{result.version} · {zh?'映射后输入':'Mapped input'} SHA-256 {result.input}</small>
  </section>
}

function verifyCopy(old:Result,current:Result){
  if(old.input!==current.input || JSON.stringify(old.points)!==JSON.stringify(current.points) ||
    (old.version>=2&&JSON.stringify(old)!==JSON.stringify(current)))throw Error()
}

export default function Personal({snapshot,country,children,flow}:{snapshot:Snapshot,country:string,children:ReactNode,flow:CsvFlow}){
  const {zh,tr}=useLanguage()
  const t=bilingual(zh)
  const fileInput=useRef<HTMLInputElement>(null)
  const tools=useRef<HTMLElement>(null)
  const [open,setOpen]=useState(false)
  const [sample,setSample]=useState<Result>()
  const [entryStatus,notify]=useState('')
  const hasDraft=useRef(false)
  useLayoutEffect(()=>{
    if(open)tools.current?.scrollIntoView({block:'start'})
  },[open,sample])
  const [p,set]=useState({...initial,country}),[prior,remember]=useState(p)
  const [name,rename]=useState(''),[library,refresh]=useState<ReturnType<typeof copies>>([])
  const [selected,select]=useState('')
  function leaveSample(){
    if(sample)flow.activate(hasDraft.current)
    setSample(undefined);notify('')
  }
  function openEditor(){
    const list=copies()
    refresh(list)
    select(key=>list.some(item=>item.key===key)?key:list[0]?.key??'')
    leaveSample();setOpen(true)
  }
  const formulas:Record<string,string>={
    real:'100 × ((1 + wage/100) / (1 + cpi/100) − 1) %',
    spread:'wage − cpi',blend:'('+p.weight+' × '+p.a+' + '+(100-p.weight)+' × '+p.b+') / 100'
  }
  const [busy,wait]=useState(false),[message,say]=useState('')
  const [result,show]=useState<Result>()
  const labels:Record<string,string>=zh?
    {iso:'经济体',frequency:'频率',unit:'单位',blend:'加权平均',wage:'工资增速',cpi:'CPI 增速',jobs:'失业率',real:'实际工资增速',spread:'工资与 CPI 增速差',intercept:'截距',year:'缺年',denominator:'分母为零'}:
    {iso:'Economy',frequency:'Frequency',unit:'Unit',blend:'Weighted mean',wage:'Wage growth',cpi:'CPI growth',jobs:'Unemployment',real:'Real wage growth',spread:'Wage–CPI spread',intercept:'Intercept',year:'Missing year',denominator:'Zero denominator'}
  const errors:Record<string,string>=zh?
    {coverage:'主库未覆盖该经济体',formula:'选择两个不同变量，权重 1–99 整数',duplicate:'年份重复',iso:'使用同一三位大写经济体代码',fields:'每行七列',header:'核对表头','annual %':'须先统一为年度百分数',range:'年份 1801–2200，滞后 0–10，窗口 3–100',variables:'选择三个不同变量',empty:'没有观测',jobs:'失业率 0–100'}:
    {coverage:'Economy not covered',formula:'Select distinct operands and integer weight 1–99',duplicate:'Duplicate year',iso:'Use one uppercase three-letter economy code',fields:'Seven fields required','annual %':'Convert to annual percentages first',range:'Years 1801–2200, lag 0–10, window 3–100',variables:'Choose three distinct variables',jobs:'Unemployment 0–100'}
  function edit(next:Settings){
    hasDraft.current=true
    flow.activate(true)
    remember(p);set(next);show(undefined);say('')
  }
  async function run(mode:'calculate'|'reopen'|'sample'='calculate'){
    const reopen=mode==='reopen'
    const example=mode==='sample'
    wait(true);say('');notify('')
    if(example)notify(t('正在试算合成数据…','Calculating the example…'))
    const report=example?notify:say
    try{
      const saved=reopen?loadCopy(selected):null
      // The example must never submit or replace the user's draft.
      const {csv,columns,country:iso,...settings}=example?initial:saved?.p??p
      let mapped
      try{
        mapped=project(csv,columns,iso)
      }catch{report(t('核对所有列的映射、行宽与引号。不可重复选列。','Check column choices, widths and quotes. Use distinct fields.'));return}
      if(saved?.result.batch&&saved.result.batch!==snapshot.batch_id){
        report(t('主库批次不同，保留原版。载入参数后可用本批另算。','Primary batch changed. Load settings to calculate a new version.'))
        return
      }
      if(!window.isSecureContext)throw Error()
      if(settings.formula!=='blend')settings.weight=50
      const res=await fetch('/api/personal',{method:'POST',headers:{'Content-Type':'application/json','X-MacroPulse-Intent':'calculate','X-MacroPulse-Processing':'memory-only','X-MacroPulse-Batch':queryId(snapshot)},body:JSON.stringify({...settings,...mapped}),signal:AbortSignal.timeout(12000),redirect:'error'})
      if(res.status===409){report(t('批次已变化，请更新数据再确认','Batch changed. Refresh and confirm again.'));return}
      if(!res.ok)throw Error()
      const data:Result&{error?:string,line?:number}=await res.json()
      if(data.error){
        report(t('请核对行与字段 ','Check row and field ')+(data.line??'')+' · '+(errors[data.error]??data.error))
        return
      }
      if(saved){
        verifyCopy(saved.result,data)
        edit(saved.legacy?{...saved.p,country}:saved.p);rename(saved.name)
        say(t('已复算并核对输入与配对','Recalculated and checked inputs and pairs'))
      }
      if(example){notify('');setSample(data);setOpen(true)}
      else{hasDraft.current=true;show(data)}
      flow.activate(true)
    }catch{report(reopen?t('副本缺失、复算不一致或服务不可用，已保留当前内容','Missing copy, mismatch or offline. Current inputs retained.'):t('请核对 CSV 和文件大小后重试','Check the CSV and its size, then try again'))}
    finally{wait(false)}
  }
  function persist(remove=false){
    try{
      if(remove){
        if(!window.confirm(t('删除此浏览器保存的副本？','Delete this browser copy?')))return
        localStorage.removeItem(selected)
        const list=copies()
        select(list[0]?.key??'');refresh(list)
        say(t('本机副本已删除','Local copy deleted'))
      }else{
        if(!result)return
        select(saveCopy(p,result,name.trim()||result.iso+' · '+labels[p.y]))
        refresh(copies())
        say(t('已保存到此浏览器','Saved locally'))
      }
    }catch{say(t('存储不可用或空间不足','Storage unavailable or full'))}
  }
  function choose(formula:string){
    const replace=(key:string)=>key===p.formula?formula:key
    edit({...p,formula,x:replace(p.x),y:replace(p.y),z:replace(p.z)})
  }
  const notice=<p>{hosted?
    t('「确认并复算」和「重开副本」会将所选列和参数发至本站服务器，仅在内存中计算，不保存、不发给 AI。请勿上传敏感数据。',
      'Calculate and Reopen send selected columns and settings to this server for in-memory processing. No server storage or AI. Avoid sensitive data. '):
    t('仅在本机复算，服务器不保存。','Local calculation only. No server storage. ')}
    {t('副本含原始 CSV，仅存于此浏览器。SYN 为合成示例。单一经济体、年度、百分数，缺值留空。',
      'Copies include the CSV in this browser only. SYN is synthetic. One economy, annual %, blanks for gaps.')}</p>
  const settings=<div className="mpStrip">
    {(['x','y','z'] as const).map(k=><label key={k}>{k.toUpperCase()} <select value={p[k]} onChange={e=>edit({...p,[k]:e.target.value})}>{['wage','cpi','jobs',p.formula].map(key=><option key={key} value={key}>{labels[key]}</option>)}</select></label>)}
    {(['start','end','lag','window'] as const).map((k,i)=><label key={k}>{zh?['起年','末年','X 滞后','滚动年数'][i]:k} <input type="number" style={{width:90}} value={p[k]} onChange={e=>edit({...p,[k]:Number(e.target.value)})}/></label>)}
    <label><input type="checkbox" checked={p.change} onChange={()=>edit({...p,change:!p.change})}/>{t('逐年变化','Annual differences')}</label>
    <button onClick={()=>edit(prior)}>{t('撤销','Undo')}</button>
    <button className="localRun" onClick={()=>run()}>{t('确认并复算','Calculate')}</button>
  </div>
  const continueTo=(tab:AnalysisTab)=><button className="csvNext" data-next={tab} onClick={()=>flow.select(tab)}>{tabNames[tab][zh?0:1]} →</button>
  const applied=sample?initial:p
  const output=sample??result
  const origin=applied.csv===initial.csv?t('合成示例','Sample data'):t('我的 CSV','My CSV')
  function backToData(){
    setOpen(true)
    flow.select('ask')
    requestAnimationFrame(()=>{
      tools.current?.querySelector('button')?.focus({preventScroll:true})
      tools.current?.scrollIntoView()
    })
  }
  if(flow.tab!=='ask'){
    if(!flow.available||flow.tab==='cases')return null
    const tab=flow.tab
    const sources=<div className="csvSources" role="group" aria-label={t('分析数据','Analysis data')}>
      <button type="button" aria-pressed={!flow.local} onClick={()=>flow.select(tab,false)}>{t('主库数据','Primary data')}</button>
      <button type="button" aria-pressed={flow.local} onClick={()=>flow.select(tab)}>{origin}</button>
    </div>
    if(!flow.local)return sources
    const pair=tab==='pair'
    return <section className="csvAnalysis localStudy mpNotes" aria-labelledby="csv-analysis">
      <div className="csvBar">
        {sources}
        <button type="button" onClick={backToData}>{t('返回数据与设置','Back to inputs')}</button>
      </div>
      <h2 id="csv-analysis">{labels[applied.y]}{pair?t(' 与 ',' & '):' ~ '}{labels[applied.x]}{!pair&&' + '+labels[applied.z]}</h2>
      <div className="csvBar">
        <span>{output&&output.iso+' · '}{applied.start}–{applied.end} · {applied.change?t('逐年变化','Annual differences'):t('原值','Levels')}
          {applied.lag>0&&(zh?' · X 滞后 '+applied.lag+' 年':' · X lag '+applied.lag)}</span>
        {continueTo(pair?'factors':'pair')}
      </div>
      {!sample&&<details className="csvSettings" open={!result}>
        <summary>{t('调整分析条件','Adjust settings')}</summary>
        {notice}
        <fieldset disabled={busy}>{settings}</fieldset>
      </details>}
      <p role="status">{busy?'…':!sample&&message||(!output&&t('请确认当前条件后计算。','Review your settings, then calculate.'))}</p>
      {output&&<Readings key={tab+output.input} result={output} p={applied} labels={labels} zh={zh} sample={!!sample} view={tab}/>}
    </section>
  }
  return <section className="localTools" aria-labelledby="csv-title" ref={tools}>
    <div className="localEntry">
      <button type="button" className="localToggle" aria-expanded={open} aria-controls="csv-panel"
        onClick={()=>{if(open){setOpen(false);leaveSample()}else openEditor()}} disabled={busy}>
        <Table2 size={24} aria-hidden="true"/>
        <span>
          <strong id="csv-title">{t('用自己的数据建模','Model your own data')} <ChevronDown size={17} aria-hidden="true"/></strong>
          <span>{t('导入年度工资增速，匹配 CPI 和失业率，计算实际工资增速并做回归分析。','Analyze annual wage growth, inflation and unemployment.')}</span>
        </span>
      </button>
      <div className="localActions">
        <button type="button" className="csvImport" onClick={()=>fileInput.current?.click()} disabled={busy}>
          <Upload size={16} aria-hidden="true"/>{t('导入 CSV','Import CSV')}
        </button>
        <button type="button" disabled={busy} onClick={()=>sample?openEditor():run('sample')} aria-controls="csv-panel">
          {sample?t('返回编辑','Back to editor'):<><Play size={15} aria-hidden="true"/>{t('试算示例','Try example')}</>}
        </button>
      </div>
    </div>
    <p className="entryStatus" role="status">{entryStatus}</p>
    <div id="csv-panel" className="mpNotes localStudy" hidden={!open}>
      <input hidden ref={fileInput} aria-label="CSV" type="file" accept=".csv" onChange={async e=>{
        const file=e.target.files?.[0];if(!file)return
        e.target.value=''
        notify('')
        if(file.size>60000){notify(t('文件过大，请选择 60 KB 以内的 CSV。','Choose a CSV file of 60 KB or less.'));return}
        wait(true)
        try{
          edit(replaceFile(p,await file.text()))
          openEditor()
        }catch{notify(t('无法读取 CSV，请检查文件。','Could not read the CSV file.'))}
        finally{wait(false)}
      }}/>
      {open&&!sample&&<section>
        <h3>{t('数据与字段','Data and columns')}</h3>
        {notice}
        <fieldset disabled={busy}>
          <label className="localRaw">{t('预览或粘贴 CSV · 最多 60 KB','Preview or paste CSV · 60 KB max')}
            <textarea aria-label="CSV preview" value={p.csv} rows={4} maxLength={60000} onChange={e=>edit(replaceFile(p,e.target.value))}/>
          </label>
          <Preview p={p} edit={edit} zh={zh} labels={{...labels,year:t('观测年','Year')}}/>
          {p.columns[0]===-1&&<label>{t('指定经济体','Assign economy')}<select value={p.country} onChange={e=>edit({...p,country:e.target.value})}>{snapshot.economies.map(e=><option key={e.iso}>{e.iso}</option>)}</select></label>}
          {p.columns.includes(-3)&&<p>{t('同国主库 · 当前批次','Same economy · current batch')} {queryId(snapshot).slice(0,18)} · {tr(snapshotLabel(snapshot))}</p>}
          <h3>{t('指标与模型','Indicators and model')}</h3>
          <label>{t('派生公式','Derived metric')} <select value={p.formula} onChange={e=>choose(e.target.value)}>{Object.keys(formulas).map(k=><option key={k} value={k}>{labels[k]}</option>)}</select></label>
          {p.formula==='blend'&&<div className="localGrid">
            {(['a','b'] as const).map(k=><label key={k}>{k.toUpperCase()}<select value={p[k]} onChange={e=>edit({...p,[k]:e.target.value})}>{fields.slice(4).map(field=><option key={field} value={field}>{labels[field]}</option>)}</select></label>)}
            <label>{t('A 权重 %','Weight A %')}<input type="number" min="1" max="99" value={p.weight} onChange={e=>edit({...p,weight:Number(e.target.value)})}/></label>
          </div>}
          <p>{p.formula} = {formulas[p.formula]} {p.formula==='spread'?'(pp)':''}</p>
          {settings}
          <div className="mpStrip">
            <label>{t('模型名称','Model name')}<input value={name} maxLength={64} placeholder={labels[p.y]} onChange={e=>rename(e.target.value)}/></label>
            <button disabled={!result} onClick={()=>persist()}>{t('保存本机副本','Save locally')}</button>
            <label>{t('已存版本','Versions')}<select value={selected} disabled={!library.length} onChange={e=>select(e.target.value)}>
              {library.map(item=><option value={item.key} key={item.key}>{item.title}</option>)}
            </select></label>
            <button disabled={!selected} onClick={()=>run('reopen')}>{t('重开副本','Reopen')}</button>
            <button disabled={!selected} onClick={()=>{
              try{const copy=loadCopy(selected);edit(copy.p);rename(copy.name)}
              catch{say(t('无法载入此版本','Cannot load this version'))}
            }}>{t('载入参数','Load settings')}</button>
            <button disabled={!selected} onClick={()=>persist(true)}>{t('删除副本','Delete copy')}</button>
          </div>
        </fieldset>
        <p role="status">{busy?'…':message}</p>
      </section>}
      {output&&<>
        <div className="csvSteps">{continueTo('pair')}{continueTo('factors')}</div>
        <Readings key={output.input+JSON.stringify([applied.start,applied.end,applied.lag,applied.change,applied.x,applied.y])}
          result={output} p={applied} zh={zh} labels={labels} sample={!!sample}/>
      </>}
      {children}
    </div>
  </section>
}
