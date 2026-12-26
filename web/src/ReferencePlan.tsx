import {useState} from 'react'
import {ArrowRight, ExternalLink} from 'lucide-react'
import {useLanguage} from './Language.tsx'
import {Country,useRevealResult} from './StudyFields.tsx'
import type {Snapshot} from './model.ts'
import type {GuideActions} from './guideRoute.ts'
import {subjects,type Subject,type WindowKind} from './researchSubjects.ts'
import {changeSincePrior,japanRelease,referenceReport,settlementLink,type Request,type Comparison} from './researchReference.ts'

const taxSubjects:Subject[]=['revenue','taxShare','burden','taxRate','incomeTax','corporateTax','consumptionTax','otherTax']
const explanations:Partial<Record<Subject,[string,string]>>={
  taxQuestion:['你想知道政府收了多少钱、个人交了多少税，还是税率有没有调整？','Do you mean tax receipts, what households pay, or the tax rate?'],
  taxRate:['要判断有没有减税，需核对具体税种的税率、扣除规则和生效日期。当前资料没有这些政策记录。','To assess a tax cut, compare rates, deductions and effective dates for the specific tax. These records are unavailable.'],
  burden:['要判断个人是否少交了税，需要同等收入下的应纳税额和扣除规则。当前资料没有个人税负数据。','Household tax changes require liabilities and deductions at comparable incomes. These data are unavailable.'],
  otherTax:['当前没有这个税种或地方政府的单独数据。','Separate figures for this tax or local authority are unavailable.'],
  taxShare:['衡量政府税收相当于经济总量的百分之几。比重下降时，税收金额仍可能增加。','This ratio can fall even when nominal receipts rise.'],
  births:['看每千人中当年出生的婴儿数。若要判断出生总人数，还需要出生人数统计。','Annual births per 1,000 people. A total birth count requires a separate series.'],
  fertility:['按当年各年龄段生育率估算一名女性一生平均生育的子女数。','Expected births per woman at current age-specific rates.'],
  perCapita:['按 2015 年不变美元计算人均产出，不能用来推断个人工资。','Output per person in constant 2015 US dollars. Personal wages can differ.'],
  debt:['看中央政府债务相对 GDP 的规模，不含完整的地方政府口径。','Central government debt relative to GDP. Local government coverage is limited.'],
  exports:['看扣除价格变化后，商品和服务出口比上年增长了多少。增速下降时，出口总量仍可能增加。','The annual change in real exports of goods and services. Slower growth can still mean rising exports.'],
  imports:['看扣除价格变化后，商品和服务进口比上年增长了多少。增速下降时，进口总量仍可能增加。','The annual change in real imports of goods and services. Slower growth can still mean rising imports.'],
}
type Report=NonNullable<ReturnType<typeof referenceReport>>

function periodLabel(row:Comparison,zh:boolean,japan:boolean,offset=0){
  const year=row.year-offset
  if(row.kind==='annual')return japan?(zh?year+' 财年':'FY '+year):String(year)
  const month=japanRelease.month
  const en=new Date(year,month-1,1).toLocaleString('en-US',{month:'short'})
  if(row.kind==='cumulative')return zh?year+' 年 4–'+month+' 月':'Apr–'+en+' '+year
  return zh?year+' 年 '+month+' 月':en+' '+year
}
function amount(value:number,unit:Report['unit'],zh:boolean){
  const format=(n:number,digits=2)=>n.toLocaleString(zh?'zh-CN':'en-US',{maximumFractionDigits:digits})
  if(unit==='millionYen')return format(value/1e6,3)+(zh?' 万亿日元':' trillion yen')
  const suffix={share:'%',growth:'%',perThousand:'‰',people:zh?' 人':' people',usd:' USD',
    children:zh?' 个孩子 / 女性':' births per woman',local:zh?' 本币单位':' LCU'}
  return format(value,3)+suffix[unit]
}
function ReferenceResults({report,latest}:{report:Report,latest:boolean}){
  const {zh}=useLanguage()
  const ref=useRevealResult(true)
  const japan=report.source==='MOF'
  const foldHistory=latest && !japan && report.rows.length>1
  function compare(row:Comparison){
      const change=changeSincePrior(row,report.unit)
      const current=periodLabel(row,zh,japan)
      const previous=periodLabel(row,zh,japan,1)
      const size=change && Math.abs(change.value)
      const delta=size===null?'':size!==0 && size<0.05?size.toPrecision(2):size.toFixed(change?.unit==='pp'?2:1)
      const direction=change && (change.value>0?(zh?'增加':'Up'):(zh?'减少':'Down'))
      return <div className="referenceRow" key={row.kind+row.year}>
        <div>
          <strong>{current}</strong>
          <span>{amount(row.value,report.unit,zh)}</span>
        </div>
        <div>
          <strong>{previous}</strong>
          <span>{row.prior===undefined?'—':amount(row.prior,report.unit,zh)}</span>
        </div>
        <b>{!change?(zh?'缺少可比基数':'No comparable base'):!change.value?(zh?'持平':'Unchanged'):
          direction+' '+delta+(change.unit==='pp'?(zh?' 个百分点':' pp'):'%')}</b>
      </div>
  }
  return <div className="guideResult referenceResult" ref={ref}>
    <h3 role="status">{zh?'与上年同期相比':'Compared with the same period one year earlier'}</h3>
    {foldHistory?<>{compare(report.rows[0])}
      <details><summary>{zh?'查看往年数据':'View earlier observations'}</summary>{report.rows.slice(1).map(compare)}</details>
    </>:report.rows.map(compare)}
    {japan && <details>
      <summary>{zh?'核对原值与来源':'Check figures and sources'}</summary>
      {report.rows.map(r=><p key={r.kind+r.year}>{periodLabel(r,zh,true)} · {r.value.toLocaleString('en-US')} /
        {r.prior?.toLocaleString('en-US')??'—'} {zh?'百万日元（本期 / 上年同期）':'million yen (current / prior)'}
        {r.kind==='annual' && [r.year,...(r.prior===undefined?[]:[r.year-1])].map(y=>
          <a key={y} target="_blank" rel="noreferrer" href={settlementLink(y)}>{y} PDF <ExternalLink size={13}/></a>)}</p>)}
    </details>}
  </div>
}

export function ReferencePlan({snapshot,draft,applied,onApply,onEdit}:{snapshot:Snapshot,draft:Request} & GuideActions){
  const {zh,tr}=useLanguage()
  const restored=applied?.topic==='reference'?applied:undefined
  const initial=restored??draft
  const [country,choose]=useState(initial.country)
  const [subject,select]=useState(initial.subject)
  const [window,setWindow]=useState(initial.window)
  const [confirmed,confirm]=useState(!!restored)
  const isTax=subject==='taxQuestion'||taxSubjects.includes(subject)
  const economy=snapshot.economies.find(e=>e.iso===country)
  const report=referenceReport({...draft,country,subject,window})
  const japan=report?.source==='MOF'
  const first=report?.rows[0]
  const {period}=draft
  const range=period?period.from+(period.through===period.from?'':period.through?'–'+period.through:(zh?' 年起':' onward')):''
  const label=subjects[subject][zh?0:1]
  const explanation=explanations[subject]?.[zh?0:1]
  return <div className="referencePlan">
    <div className="guideTitle">
      <h2>{economy?tr(economy.name)+' · ':''}{label}</h2>
      <span className="guideTag">{zh?'补充资料':'Supplementary data'}</span>
    </div>
    {isTax && !explanation && <p>{zh?'比较政府实际收到的税款。要看个人有没有少交税，或政府有没有减税，可以切换下方的口径。':'Compare taxes collected by the government. Select a different measure for household burdens or changes in tax policy.'}</p>}
    {explanation && <p>{explanation}</p>}
    <form onChange={()=>{confirm(false);onEdit()}} onSubmit={e=>{
      e.preventDefault()
      if(!first || !economy)return
      onApply({...draft,country,subject,window})
      confirm(true)
    }}>
      <div className="labInputs">
        <Country snapshot={snapshot} value={country} select={choose}/>
        {isTax && <label>{zh?'你关注的是':'Measure'}
          <select value={subject} onChange={e=>select(e.target.value as Subject)}>
            {subject==='taxQuestion' && <option value="taxQuestion" disabled>{label}</option>}
            {taxSubjects.map(key=><option key={key} value={key}>{subjects[key][zh?0:1]}</option>)}
          </select>
        </label>}
        {japan && !period && !draft.month && window!=='unavailable' &&
          <label>{zh?'比较期间':'Comparison period'}
            <select value={window} onChange={e=>setWindow(e.target.value as WindowKind)}>
              <option value="latest">{zh?'最近收录月份及财年累计':'Latest month and fiscal year to date'}</option>
              <option value="month">{zh?'最近收录月份':'Latest month'}</option>
              <option value="cumulative">{zh?'收录财年累计':'Fiscal year to date'}</option>
              <option value="annual">{zh?'完整财年':'Completed fiscal years'}</option>
            </select>
          </label>}
      </div>
      {!economy?<p role="status">{zh?'请选择经济体。':'Select an economy.'}</p>:subject==='taxQuestion'?null:!first?
        <div className="guideIssues" role="status">
          <strong>{tr(economy.name)} · {label} {range} {draft.month && (zh?draft.month+' 月':'month '+draft.month)}</strong>
          <p>{zh?'当前资料缺少这个口径或期间的数据，无法判断升降。':'No observations for this measure or period. The direction is unknown.'}</p>
        </div>:<>
          <p>{japan?(subject==='revenue'?(zh?'日本一般会计税收及印花收入':'Japan general account tax and stamp receipts'):(zh?'日本一般会计':'Japan general account')):(zh?'世界银行年度序列':'World Bank annual series')}
            {' · '}{zh?'数据截至':'Data through'} {periodLabel(first.kind==='cumulative'?{...first,kind:'month'}:first,zh,japan)}
            {range && period?.from!==period?.through && ' · '+range}</p>
          {!period && window==='latest' && first.year<Number(snapshot.retrieved.slice(0,4)) &&
            <p role="status">{zh?'这里仅能比较已公布的历史数据，无法判断今年的变化。':'These historical figures do not establish a change this year.'}</p>}
          {!confirmed && <button className="labPrimary">{zh?'确认并查看同比变化':'Confirm and compare'}<ArrowRight size={16}/></button>}
        </>}
    </form>
    {confirmed && report && first && <ReferenceResults report={report} latest={window==='latest'}/>}
    {report && economy && <p className="referenceSource">
      {tr(economy.name)} · {label} · {zh?'主库读取 ':'Main data read '}{snapshot.retrieved.slice(0,10)}<br/>
      <a href={report.url} target="_blank" rel="noreferrer">{japan?(zh?'日本财务省':'Japan Ministry of Finance'):'World Bank · WDI · '+report.source}<ExternalLink size={13}/></a>
      {zh?'资料日期 ':'Source date '}{report.version} · {zh?'独立存档，刷新主数据不会更新此表。':'Separate archive. Refreshing the main data does not update it.'}
      <br/>{zh?'只作同期对照。首次收录和完整修订链未知，不作当时可得回放。':'Period comparison only. First capture and revision history are unknown. No point-in-time replay.'}
    </p>}
  </div>
}
