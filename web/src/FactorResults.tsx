import {FactorInsights} from './Insights.tsx'
import {growthPace,paceSummary} from './insights.ts'
import {showInsights} from './display.ts'
import {useState} from 'react'
import {useLanguage} from './Language.tsx'
import './factorResults.css'

type Row={year:number,unemployment:number,previous:number,delta:number,growth:number,lag_growth:number,inflation:number}
type Field=Exclude<keyof Row,'year'|'delta'>
type Term={name:string,estimate:number,low:number,high:number,se:number}
type Fit={
  status:'ok'|'short'|'collinear'|'trend'|'invalid'|'perfect',
  n:number,terms:Term[],r2:number|null,warnings:string[],bandwidth:1,
}
type Group={timing:'current'|'lag',positive:boolean,n:number,mean:number|null}
type Evidence={
  indicator:string,year:number,value:number|null,reason:string|null,code:string|null,
  vintage:string|null,version:string|null,unit:string|null,publication:string|null,quality:string|null,
}
export type Run={
  schema:'mp-factors-1',id:string,question:string,country:string,start:number,end:number,
  batch_id:string,revision:string|null,retrieved:string,code:string|null,method:string,
  rows:Row[],fit:Fit,alternative:Fit,groups:Group[],
  excluded:{year:number,reasons:Partial<Record<Field,string>>}[],evidence:Evidence[],
}

const language={
  unemployment:['失业率','Unemployment'],
  previous:['上年失业率','Prior unemployment'],
  growth:['实际 GDP 增速','Real GDP growth'],
  lag_growth:['上年实际 GDP 增速','Prior-year real GDP growth'],
  inflation:['CPI 通胀率','CPI inflation'],
  delta:['失业率变化','Unemployment change'],
  intercept:['截距','Intercept'],
} as const
const worldBank={
  gdp_real_growth:{field:'growth',url:'https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG'},
  unemployment_rate:{field:'unemployment',url:'https://data.worldbank.org/indicator/SL.UEM.TOTL.ZS'},
  cpi_inflation:{field:'inflation',url:'https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG'},
} as const
const statuses={
  short:['共同样本不足，无法可靠估计。','Too few common observations for estimation.'],
  collinear:['变量恒定或高度共线，无法区分各自的关联。','Constant or highly collinear series prevent separate estimates.'],
  trend:['序列接近时间趋势，水平或趋势可能产生误导性关联。','A strong time trend risks a misleading association.'],
  invalid:['数据或估计结果无效。','Invalid data or numerical estimates.'],
  perfect:['拟合接近完美，无法给出可靠的 HAC 区间。','The near-perfect fit prevents a reliable HAC interval.'],
} as const
const fields=['growth','lag_growth','inflation','previous','unemployment','delta'] as const
const fmt=(value:number|null,detail=false)=>value===null?'—':
  detail?String(value):value!==0&&Math.abs(value)<.001?value.toPrecision(3):
    new Intl.NumberFormat('en',{maximumFractionDigits:3}).format(value)
const mean=(values:number[])=>values.length?values.reduce((sum,value)=>sum+value,0)/values.length:null
const termName=(name:string,zh:boolean)=>Object.hasOwn(language,name)?language[name as keyof typeof language][zh?0:1]:name

function axis(values:number[]) {
  const low=Math.min(0,...values),high=Math.max(0,...values)
  const raw=(high-low||1)/4
  const unit=10**Math.floor(Math.log10(raw))
  const step=([1,2,2.5,5,10].find(value=>value*unit>=raw)??10)*unit
  const min=Math.floor(low/step)*step,max=Math.ceil(high/step)*step||step
  const count=Math.round((max-min)/step)
  const ticks=Array.from({length:count+1},(_,index)=>{
    const value=min+index*step
    return Math.abs(value)<step*1e-10?0:value
  })
  return {min,max,ticks}
}

function Scatter({rows,zh}:{rows:Row[],zh:boolean}) {
  const [year,pick]=useState<number>()
  const selected=rows.find(row=>row.year===year)??rows.at(-1)!
  const a=axis(rows.map(row=>row.growth)),b=axis(rows.map(row=>row.delta))
  const x=(value:number)=>66+392*(value-a.min)/(a.max-a.min)
  const y=(value:number)=>205-181*(value-b.min)/(b.max-b.min)
  return <figure className="factorResultsPlot">
    <figcaption>
      <div>
        <strong>{zh?'增长与失业率变化':'Growth and unemployment changes'}</strong>
        <span>{zh?'每个点代表一个共同样本年份':'One point per common-sample year'}</span>
      </div>
      <label>
        <span>{zh?'观测年':'Year'}</span>
        <select value={selected.year} onChange={event=>pick(Number(event.currentTarget.value))}>
          {rows.map(row=><option key={row.year} value={row.year}>{row.year}</option>)}
        </select>
      </label>
    </figcaption>
    <p className="factorResultsYAxis">{zh?'失业率变化（百分点）':'Unemployment change (pp)'}</p>
    <svg viewBox="0 0 480 240" role="img"
      aria-label={zh?'散点图：横轴为实际 GDP 增速，纵轴为同年失业率变化':'Scatter plot of real GDP growth and same-year unemployment change'}>
      {a.ticks.map(value=><g key={value} className={Math.abs(value)<1e-10?'factorResultsOrigin':'factorResultsGrid'}>
        <line x1={x(value)} y1="24" x2={x(value)} y2="205"/>
        <text x={x(value)} y="229" textAnchor="middle">{fmt(value)}</text>
      </g>)}
      {b.ticks.map(value=><g key={value} className={Math.abs(value)<1e-10?'factorResultsOrigin':'factorResultsGrid'}>
        <line x1="66" y1={y(value)} x2="458" y2={y(value)}/>
        <text x="54" y={y(value)} textAnchor="end" dominantBaseline="central">{fmt(value)}</text>
      </g>)}
      {rows.filter(row=>row.year!==selected.year).map(row=><circle key={row.year}
        className="factorResultsDot" cx={x(row.growth)} cy={y(row.delta)} r="5.5"
        onPointerEnter={()=>pick(row.year)} onClick={()=>pick(row.year)}/>)}
      <circle className="factorResultsDotSelected" cx={x(selected.growth)} cy={y(selected.delta)} r="7.5"/>
    </svg>
    <p className="factorResultsXAxis">{zh?'实际 GDP 增速（%）':'Real GDP growth (%)'}</p>
    <div className="factorResultsPoint">
      <strong>{selected.year}</strong>
      <span>{zh?'增长':'Growth'} <b>{fmt(selected.growth)}%</b></span>
      <span>{zh?'失业率变化':'Unemployment change'} <b>{fmt(selected.delta)} {zh?'百分点':'pp'}</b></span>
    </div>
  </figure>
}

function Model({fit,title,zh}:{fit:Fit,title:string,zh:boolean}) {
  const index=zh?0:1
  return <div className="factorResultsModel">
    <h4>{title}</h4>
    {fit.status==='ok'?<>
      <small>n = {fit.n} · R² = {fmt(fit.r2)}</small>
      <table>
        <thead><tr><th scope="col">{zh?'变量':'Term'}</th><th scope="col">{zh?'估计值':'Estimate'}</th><th scope="col">{zh?'95% 区间':'95% interval'}</th></tr></thead>
        <tbody>{fit.terms.map(term=><tr key={term.name}>
          <th scope="row">{termName(term.name,zh)}</th>
          <td>{fmt(term.estimate)}</td><td>{fmt(term.low)}<br/><span aria-hidden="true">↳ </span>{fmt(term.high)}</td>
        </tr>)}</tbody>
      </table>
    </>:<p>{statuses[fit.status][index]} <span>n = {fit.n}</span></p>}
    {!!fit.warnings.length&&(!zh||fit.status!=='ok')&&<details className="factorResultsDiagnostics">
      <summary>{zh?'估计诊断':'Model diagnostics'}</summary>
      <ul>{fit.warnings.map(warning=><li key={warning}>{warning}</li>)}</ul>
    </details>}
  </div>
}

function reasonLabel(reason:string,zh:boolean) {
  if(reason==='missing')return zh?'缺失观测':'Missing observation'
  if(reason==='source')return zh?'来源角色或频率不符':'Source role or frequency mismatch'
  return reason.replaceAll('_',' ')
}

function GrowthPace({rows,zh}:{rows:Row[],zh:boolean}){
  const pace=growthPace(rows)
  if(!pace)return null
  const list=(years:number[])=>years.join(', ')||(zh?'无':'None')
  return <div className="factorGrowthPace">
    <p>{paceSummary(pace,zh)}</p>
    <p className="factorResultsHint">{zh?
      '与上一公历年实际 GDP 增速比较。当年零增长或负增长的 '+pace.nonpositive.length+' 年单列。分组均值未控制通胀，不能说明因果。':
      'Compared with real GDP growth in the previous calendar year. Years with zero or negative growth are counted separately ('+pace.nonpositive.length+'). These averages do not adjust for inflation or establish causation.'}</p>
    <details>
      <summary>{zh?'核对增速分组年份':'Check the years in each growth group'}</summary>
      <p>{zh?'正增长且放缓':'Positive and slower'} · {list(pace.slower.years)}</p>
      <p>{zh?'正增长且持平或加快':'Positive and steady or faster'} · {list(pace.steady.years)}</p>
      <p>{zh?'零增长或负增长':'Zero or negative growth'} · {list(pace.nonpositive)}</p>
    </details>
  </div>
}

export function FactorResults({run}:{run:Run}) {
  const {zh}=useLanguage()
  const label=(name:string)=>termName(name,zh)
  const missing='—'
  return <div className="factorResults">
    <section className="factorResultsSection">
      <h3>{zh?'描述共同样本':'Describe the common sample'}</h3>
      <div className="factorResultsFacts">
        <div><small>{zh?'纳入观测年':'Included years'}</small><strong>{run.rows.length}</strong></div>
        <div><small>{zh?'平均实际增速':'Mean real growth'}</small><strong>{fmt(mean(run.rows.map(row=>row.growth)))}{run.rows.length?'%':''}</strong></div>
        <div><small>{zh?'平均失业率变化':'Mean unemployment change'}</small><strong>{fmt(mean(run.rows.map(row=>row.delta)))} {run.rows.length?(zh?'百分点':'pp'):''}</strong></div>
      </div>
      {!!run.rows.length?<div className="readingGrid"><Scatter key={run.id} rows={run.rows} zh={zh}/><FactorInsights run={run}/></div>:
        <p>{zh?'所选期间没有完整的共同样本。':'The requested period has no complete common-sample rows.'}</p>}
    </section>
    <section className="factorResultsSection">
      <h3>{zh?'按增长分组及滞后一年的对照':'Compare growth groups and the one-year lag'}</h3>
      <p>{zh?'按当年或上年实际增速是否大于零分组，比较组内当年失业率的平均变化。两种分组沿用同一批观测年。':
        'Group years by whether current or prior-year real growth was above zero. Compare mean unemployment changes across groups drawn from the same sample.'}</p>
      <table className="factorResultsGroups">
        <thead><tr><th scope="col">{zh?'增长读数':'Growth reading'}</th><th scope="col">{zh?'组别':'Group'}</th><th scope="col">n</th><th scope="col">{zh?'均值（百分点）':'Mean (pp)'}</th></tr></thead>
        <tbody>{run.groups.map(group=><tr key={group.timing+group.positive}>
          <th scope="row">{group.timing==='current'?(zh?'当年':'Current'):(zh?'上年':'Prior year')}</th>
          <td>{group.positive?'> 0':'≤ 0'}</td><td>{group.n}</td><td>{fmt(group.mean)}</td>
        </tr>)}</tbody>
      </table>
      {showInsights&&<GrowthPace key={run.id} rows={run.rows} zh={zh}/>}
    </section>
    <section className="factorResultsSection">
      <h3>{zh?'条件关联与替代模型':'Conditional associations and alternative model'}</h3>
      <p>{zh?'控制 CPI 通胀率后，系数表示实际增速每高 1 个百分点所对应的平均失业率变化差异。主模型用当年增速，替代模型用上一公历年增速。两组为描述性关联，无法说明因果、就业岗位数量或预测表现。':
        'Holding CPI inflation fixed, the growth coefficient describes the average difference in unemployment change per percentage point of real growth. The main model uses current growth and the alternative uses growth in the previous calendar year. These are descriptive associations. They cannot establish causes, count jobs, or demonstrate predictive ability.'}</p>
      <p className="factorResultsHint">{zh?'一阶 Bartlett HAC，按公历年间隔计算。表中为 95% 渐近区间。':'Bartlett HAC with one calendar-year lag. The table shows asymptotic 95% intervals.'}</p>
      <div className="factorResultsModels">
        <Model fit={run.fit} title={zh?'主模型 · 当年增长':'Main · Current growth'} zh={zh}/>
        <Model fit={run.alternative} title={zh?'替代模型 · 上年增长':'Alternative · Prior-year growth'} zh={zh}/>
      </div>
    </section>
    <section className="factorResultsSection" id="factor-evidence" tabIndex={-1}>
      <h3>{zh?'共同样本与原始资料':'Common sample and source observations'}</h3>
      <p>{run.country} · {run.start}–{run.end} · {zh?'纳入':'Included'} {run.rows.length} · {zh?'排除':'Excluded'} {run.excluded.length}</p>
      <p className="factorResultsHint">{zh?'批次':'Batch'} {run.batch_id}{run.revision?' · '+run.revision:''}{run.retrieved?' · '+run.retrieved:''}</p>
      <div className="factorResultsSources">
        {Object.values(worldBank).map(({field,url})=><a key={field} href={url} target="_blank" rel="noreferrer">
          {(zh?'世界银行 · ':'World Bank · ')+label(field)}
        </a>)}
      </div>
      <details>
        <summary>{zh?'共同样本原值':'Common-sample values'} · {run.rows.length}</summary>
        <div className="factorResultsScroll" tabIndex={0} role="region" aria-label={zh?'共同样本原值表':'Common-sample values table'}>
          <table>
            <thead><tr><th scope="col">{zh?'观测年':'Year'}</th>{fields.map(field=><th key={field} scope="col">
              {label(field)} ({field==='delta'?(zh?'百分点':'pp'):'%'})
            </th>)}</tr></thead>
            <tbody>{run.rows.map(row=><tr key={row.year}><th scope="row">{row.year}</th>
              {fields.map(field=><td key={field}>{fmt(row[field],true)}</td>)}
            </tr>)}</tbody>
          </table>
        </div>
      </details>
      <details>
        <summary>{zh?'来源版本与发布标记':'Source versions and publication markers'} · {run.evidence.length}</summary>
        <div className="factorResultsScroll" tabIndex={0} role="region" aria-label={zh?'来源版本表':'Source versions table'}>
          <table>
            <thead><tr>{(zh?
              ['观测年','指标与来源代码','值与单位','版本与历史版本日期','已确认发布','证据状态']:
              ['Year','Series and source code','Value and unit','Version and vintage','Confirmed release','Evidence status']
            ).map(text=><th key={text} scope="col">{text}</th>)}</tr></thead>
            <tbody>{run.evidence.map(row=><tr key={row.indicator+row.year}>
              <th scope="row">{row.year}</th>
              <td>{Object.hasOwn(worldBank,row.indicator)?label(worldBank[row.indicator as keyof typeof worldBank].field):row.indicator}<small>{row.code??missing}</small></td>
              <td>{fmt(row.value,true)} {row.unit??''}</td>
              <td>{row.version??missing}<small>{row.vintage??missing}</small></td>
              <td>{row.publication??missing}</td>
              <td>{row.reason?reasonLabel(row.reason,zh):row.quality??missing}</td>
            </tr>)}</tbody>
          </table>
        </div>
      </details>
      <details>
        <summary>{zh?'排除年份及原因':'Excluded years and reasons'} · {run.excluded.length}</summary>
        {!run.excluded.length?<p>{zh?'没有排除年份。':'No years were excluded.'}</p>:<table>
          <thead><tr><th scope="col">{zh?'观测年':'Year'}</th><th scope="col">{zh?'未纳入原因':'Reason for exclusion'}</th></tr></thead>
          <tbody>{run.excluded.map(row=><tr key={row.year}><th scope="row">{row.year}</th>
            <td>{Object.entries(row.reasons).map(([field,reason])=>label(field)+' · '+reasonLabel(reason,zh)).join(' / ')}</td>
          </tr>)}</tbody>
        </table>}
      </details>
    </section>
  </div>
}
