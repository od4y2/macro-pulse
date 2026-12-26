import { deltaValue, differences, pairChanges, sharedReading, type CalendarWindow } from './comparisonModel.ts'
import { useLanguage } from '../shared/Language.tsx'
import { useState } from 'react'
import { ChevronDown } from 'lucide-react'
import { changeDirection, type Snapshot } from '../shared/model.ts'
import { Flag, EconomyOption } from '../shared/Flag.tsx'
import { profileValue } from './profileModel.ts'
import { type Matrix, type Mode } from './comparisonTypes.ts'
import { fmt, stamp } from './comparisonFormat.ts'

function signedGap(delta:number|null,d:Matrix,indexed:boolean,zh:boolean){
  if(delta==null)return '—'
  const sign=delta>0?'+':''
  if(indexed)return sign+fmt(delta)+(zh?' 点':' pts')
  const {number,suffix}=profileValue(delta,d.raw_unit,zh)
  return sign+number+(d.raw_unit.startsWith('percent')?(zh?' 个百分点':' pp'):suffix)
}

export function ReadingGaps({d,mode,snapshot,calendar}:{d:Matrix,mode:Mode,snapshot:Snapshot,calendar:boolean}){
  const {zh,tr}=useLanguage()
  const [reference,setReference]=useState(d.countries[0])
  const name=(iso:string)=>tr(snapshot.economies.find(e=>e.iso===iso)?.name??iso)
  const indexed=d.cross_currency||mode==='Indexed'
  if(indexed&&!d.base)return null
  const field=indexed?'indexed':mode==='Common period'?'bars':'value'
  const shared=sharedReading(d,field)
  const precision=indexed?(zh?'按未舍入的指数相减。':'Differences use unrounded index values.'):
    (zh?'按未舍入的原值相减，显示值相减可能略有差异。':'Differences use unrounded values. Subtracting displayed values may give a different result.')
  const amount=(v:number|null)=>{
    if(indexed)return fmt(v)
    const {number,suffix}=profileValue(v,d.raw_unit,zh)
    return number+suffix
  }
  if(d.countries.length===2&&calendar&&d.periods.length>1){
    const [a,b]=d.countries
    return <details className="cmp-yearly" open={d.periods.length<=12}>
      <summary>{zh?'逐年差距':'Annual differences'} · {name(a)} − {name(b)}</summary>
      <small>{precision}</small>
      <div className="cmp-scroll" tabIndex={0}>
        <table><thead><tr><th>{zh?'年份':'Year'}</th><th>{name(a)}</th><th>{name(b)}</th><th>{a} − {b}</th></tr></thead>
          <tbody>{d.periods.map(p=>{
            const [first,second]=differences(d,p,b,indexed?'indexed':'value')
            return <tr key={p}><th>{p.slice(0,4)}</th><td>{amount(first.value)}</td><td>{amount(second.value)}</td><td data-direction={changeDirection(first.delta)}>{signedGap(first.delta,d,indexed,zh)}</td></tr>
          })}</tbody>
        </table>
      </div>
    </details>
  }
  if(d.countries.length<3)return null
  const period=shared?.period??(field==='bars'?undefined:d.periods.findLast((_,i)=>d.cells.some(row=>row[i][field]!=null)))
  if(!period)return null
  const rows=differences(d,period,reference,field)
  return <div className="cmp-reference">
    <label>{zh?'参照国':'Reference'} <select value={reference} onChange={e=>setReference(e.target.value)}>
      {d.countries.map(id=><EconomyOption key={id} iso={id} name={name(id)}/>)}
    </select> · {shared?(zh?'共同期':'Shared period'):(zh?'无全组共同期，仅对照有值国家':'No shared period. Only paired observations shown')} {tr(stamp(period,d.frequency))}</label>
    <p><small>{precision}</small></p>
    <div className="cmp-scroll" tabIndex={0}>
      <table><thead><tr><th>{zh?'经济体':'Economy'}</th><th>{indexed?(zh?'指数':'Index'):tr(d.unit)}</th><th>{zh?'本国':'Economy'} − {name(reference)}</th></tr></thead>
        <tbody>{rows.map(row=><tr key={row.country}><th>{name(row.country)}</th><td>{amount(row.value)}</td>
          <td data-direction={changeDirection(row.delta)}>{signedGap(row.delta,d,indexed,zh)}</td></tr>)}</tbody></table>
    </div>
  </div>
}

export function CalendarCoverage({d,snapshot,shared}:{d:Matrix,snapshot:Snapshot,shared:number}){
  const {zh,tr}=useLanguage()
  const missing=d.countries.flatMap((iso,i)=>{
    const years=d.periods.filter((_,j)=>d.cells[i][j].value==null).map(p=>p.slice(0,4))
    return years.length?[tr(snapshot.economies.find(e=>e.iso===iso)?.name??iso)+(zh?' 缺 ':' missing ')+years.join(zh?'、':', ')]:[]
  })
  const single=d.countries.length===1
  return <p className="cmp-coverage">{zh?d.periods.length+' 个日历年 · '+shared+(single?' 年有观测':' 年有共同观测'):
    d.periods.length+' calendar years · '+shared+(single?' with observations':' with shared observations')}
    {missing.length>0&&<> · {missing.join(' · ')}</>}
  </p>
}

export function ComparisonSummary({d,mode,snapshot,dates,changesOnly}:{changesOnly?:boolean,d:Matrix,mode:Mode,snapshot:Snapshot,dates?:CalendarWindow}){
  const {zh,tr}=useLanguage()
  const index=d.cross_currency||mode==='Indexed'
  if(index&&!d.base)return null
  const common=mode==='Common period'&&!index
  const match=sharedReading(d,index?'indexed':common?'bars':'value')
  if(!match)return <span>{zh?'当前没有共同观测期，请核对各地覆盖。':'No shared period. Check coverage by economy.'}</span>
  const {period,readings}=match
  const high=Math.max(...readings.map(r=>r.value))
  const low=Math.min(...readings.map(r=>r.value))
  const pair=readings.length===2
  const unit=index?'index':d.raw_unit
  const format=(value:number)=>{
    if(index)return fmt(value)
    const {number,suffix}=profileValue(value,unit,zh)
    return number+suffix
  }
  const label=dates&&dates.from===dates.through?(zh?'指定年份':'Requested year'):
    common?(period.length===4?(zh?'年均':'Annual mean'):(zh?'所选期间':'Selected period')):
    index?(zh?'同期指数':'Shared index'):(zh?'最近共同期':'Latest shared period')
  function reading(value:number,ids:string[],prefix?:string){
    const name=tr(snapshot.economies.find(e=>e.iso===ids[0])?.name??ids[0])
    return <span key={ids[0]} className="cmp-value">
      {prefix&&<span>{prefix}</span>}
      <Flag iso={ids[0]}/>{name}{ids.length>1&&(zh?'等 '+ids.length+' 个':' +'+(ids.length-1))}
      <b>{format(value)}</b>
    </span>
  }
  const gap=deltaValue(high,low)
  const higher=readings.find(r=>r.value===high)!,lower=readings.findLast(r=>r.value===low)!
  const changes=dates&&pair&&!common&&dates.from!==dates.through
  return <>
    {changes&&<div className="cmp-net">
      <span>{dates.from}–{dates.through} · {zh?'终值减起值':'End minus start'}</span>
      {pairChanges(d,index)?.map((v,i)=><span key={i}>
        {i===2?(zh?'变化之差':'Difference')+' ('+d.countries.join(' − ')+')':tr(snapshot.economies.find(e=>e.iso===d.countries[i])?.name??d.countries[i])}
        {' '}<b data-direction={changeDirection(v)}>{signedGap(v,d,index,zh)}</b>
      </span>)??(zh?'起止年份缺值，无法比较变化。':'Missing endpoint. Changes cannot be compared.')}
    </div>}
    {!changesOnly&&<>
    <span className="cmp-date">{label} <b>{tr(stamp(period,d.frequency))}</b></span>
    {pair?readings.map(r=>reading(r.value,[r.country])):
      gap===0?<span>{zh?'全部相同':'All equal'} <b>{format(high)}</b></span>:<>
        {reading(high,readings.filter(r=>r.value===high).map(r=>r.country),zh?'最高':'High')}
        {reading(low,readings.filter(r=>r.value===low).map(r=>r.country),zh?'最低':'Low')}
      </>}
    {(pair||gap>0)&&<details className="cmp-formula">
      <summary title={zh?'查看差额计算':'Show calculation'}>
        <span className="cmp-gap">{pair&&gap>0?tr(snapshot.economies.find(e=>e.iso===higher.country)?.name??higher.country)+(zh?'高出':' higher by'):zh?'相差':'Gap'} <b>{unit.startsWith('percent')
          ?profileValue(gap,unit,zh).number+(zh?' 个百分点':' pp')
          :index?fmt(gap)+(zh?' 点':' pts'):format(gap)}</b></span>
        <span className="cmp-formula-label">{zh?'查看差额计算':'Show calculation'}</span>
        <ChevronDown size={15} aria-hidden="true"/>
      </summary>
      <p>{tr(stamp(period,d.frequency))} · {higher.country} {high} − {lower.country} {low} = {gap} {index?(zh?'指数点':'index points'):unit.startsWith('percent')?(zh?'个百分点':'pp'):tr(d.unit)}</p>
      <p>{index?(zh?'按指数相减，摘要最多显示三位小数。':'Subtract the indices. The summary shows up to three decimal places.'):
        (zh?'先用原始读数相减，再将差额四舍五入到两位小数。小于 0.01 的非零差额显示三位有效数字。':
          'Subtract the original readings, then round the gap to two decimals. Nonzero gaps below 0.01 use three significant digits.')}</p>
    </details>}
    </>}
  </>
}
