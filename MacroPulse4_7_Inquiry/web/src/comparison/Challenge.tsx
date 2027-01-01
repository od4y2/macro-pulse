import { useRef, useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import { fivePlan, originalRows, originalSummary, type RateEvidence } from '../research/annualGap.ts'
import { interpretRate } from '../research/rateInterpretation.ts'
import { researchNumber } from '../research/researchFormat.ts'
import { annualCounts, meanRank, rankFlips } from './annualHeadline.ts'

function checks(n:number,count:number,zh:boolean){
  return zh?'逐年剔除 '+n+' 次，排序反转 '+count+' 次':count+' reversals in '+n+' single-year exclusions'
}

export type ChangeTrial={change:(year?:string)=>void,five?:(restore:boolean)=>void}
export function Trial({e,names,change,five}:ChangeTrial & {e:RateEvidence,names:string[]}){
  const {zh}=useLanguage()
  const {omit,sensitivity:s,total:t}=e
  const signed=(x:number)=>(x>0?'+':'')+researchNumber(x,4)+(zh?' 个百分点':' pp')
  const shorter=five&&fivePlan(e)&&<button type="button" className="tryFive" onClick={()=>five(false)}>
    {zh?'只看最近五个完整年':'Last five complete years'}</button>
  if(!omit&&!e.origin){
    if(!s)return <>{shorter}<small>{zh?'至少须有 3 个共同年，才能分别试去掉一年。':'The one-year check needs at least three shared years.'}</small></>
    const flips=rankFlips(e),year=flips[0]??t.first
    return <div className="researchChoices">
      <button type="button" className="tryYear" onClick={()=>change(year)}>{zh?'试试去掉 '+year+' 年':'Try excluding '+year}</button>
      {shorter}
      <small>{checks(s.results.length,flips.length,zh)}{!flips.length&&<> · {zh?'均差范围 ':'Mean gap range '}{signed(s.min)} – {signed(s.max)}</>}</small>
    </div>
  }
  const before=originalSummary(e)
  const a=meanRank(before),b=meanRank(t)
  const rank=(x:typeof t)=>!x.gap?(zh?'完全持平':'Exact tie'):!meanRank(x)?(zh?'按当前精度近似持平':'Nearly tied at this precision'):
    names[Number(x.gap<0)]+(zh?'更高':' higher')
  return <div className="yearTrial">
    <div className="researchChoices">
      {e.origin?<>{e.timeMode==='matched'&&shorter}
        <button type="button" className="restoreFive" onClick={()=>five?.(true)}>{zh?'恢复原十年':'Restore original ten years'}</button></>:<>
      <label className="goalPicker">{zh?'仅去掉':'Exclude only'}<select value={omit} onChange={ev=>change(ev.target.value)}>
        {e.sample!.map(y=><option key={y}>{y}</option>)}</select></label>
      <button type="button" onClick={()=>change()}>{zh?'恢复原样本':'Restore full sample'}</button></>}
    </div>
    <div className="trialPair" aria-live="polite">{[before,t].map((v,i)=>
      <div key={i}>
        <strong>{i?(zh?'对照':'Trial'):(zh?'原样本':'Original')} · n = {v.n}</strong>
        <span>{names[0]} {researchNumber(v.a)}%<br/>{names[1]} {researchNumber(v.b)}%</span>
        <b>{e.order.join(' − ')}<br/>{signed(v.gap)}</b>
        <span>{rank(v)}</span>
        {e.origin&&<small>{annualCounts(v,names,zh)}</small>}
        <small>{(i?e.rows.map(r=>r.year):e.ten?.years??e.sample!).join(', ')}</small>
      </div>)}</div>
    <p><b>{a*b<0?(zh?'排序反转':'Order reversed'):a*b>0?(zh?'排序不变':'Order unchanged'):
      (zh?'持平或接近持平，无法确认反转':'No clear reversal given a tie or near tie')}</b>
      {zh?'。这只反映均值对样本的敏感度，不能说明该年有误或差异显著。':'. This checks sensitivity, not errors or statistical significance.'}</p>
  </div>
}

function Calculation({e}:{e:RateEvidence}){
  const {zh}=useLanguage()
  const [a,b]=e.order
  const {latest,move,streak}=e
  const {context}=interpretRate(e)
  const unit=zh?' 个百分点':' pp'
  const first=e.rows[0]
  const since=e.intent?first.year:streak&&streak.steps>0?streak.start.year:move?.before.year??latest.year
  return <>
    <p>{zh?'高低看有符号差值，距离取绝对值。年度变化只与相邻上年比较。':'The signed difference shows order. Distance uses its absolute value. Changes use adjacent years only.'}</p>
    {e.intent==='mean'&&<p>{a} − {b} · {e.total.n} {zh?'年等权均值':e.total.n===1?'matched year':'equally weighted years'} · {researchNumber(e.total.a,5)}% − {researchNumber(e.total.b,5)}% ≈ {researchNumber(e.total.gap,5)}{unit}</p>}
    {e.intent==='trend'&&<p>{[a,b].map((iso,i)=>{
      const k=i?'b':'a'
      const points=e.rows.flatMap((r,j)=>j&&+r.year===+e.rows[j-1].year+1?[r[k]-e.rows[j-1][k]]:[])
      const up=points.filter(x=>x>0).length,down=points.filter(x=>x<0).length
      return iso+' · '+(zh?'相邻年上升 / 下降 / 持平 ':'Adjacent years up / down / flat ')+[up,down,points.length-up-down].join(' / ')
    }).join(' · ')}</p>}
    {e.intent==='count'&&<p>{a} / {b} / {zh?'持平':'ties'} · {e.total.higher} / {e.total.lower} / {e.total.tied}</p>}
    {e.intent==='distance'&&e.total.n>1&&<p>{latest.year} − {first.year} · {latest.distance} − {first.distance} ≈ {researchNumber(latest.distance-first.distance,5)}{unit}</p>}
    <p>{latest.year} · |{latest.a} − {latest.b}| = {latest.distance}{unit}
      {move&&<> · {latest.distance} − {move.before.distance} = {move.delta}{unit}</>}</p>
    {context.kind==='early'&&<p>
      {zh?'按共同年份数量分段，先取前半段作为参照，再从末年逐年往前核对，直到差距不再满足同一条件。':
        'Use the first half of the matched years as a reference. Work back from the end while the same comparison holds.'}<br/>
      {e.total.first}–{context.through} {context.smaller?(zh?'最小差距':'minimum gap'):(zh?'最大差距':'maximum gap')} {researchNumber(context.edge,4)}{unit}
      {' · '}{context.from===latest.year?latest.year:context.from+'–'+latest.year}
      {' '}{context.smaller?(zh?'最大差距':'maximum gap'):(zh?'最小差距':'minimum gap')} {researchNumber(context.recent,4)}{unit}
    </p>}
    <p>{e.sample?.[0]??e.total.first}–{e.sample?.at(-1)??e.total.last} · {zh?'原值（%）与差距（百分点），标出本次涉及的年份':'Raw rates (%) and gaps (pp). Highlight marks the years behind the finding.'}</p>
    <div className="cmp-scroll" role="region" tabIndex={0} aria-label={zh?'年度原值与差距':'Annual rates and differences'}><table className="cmp-grid">
      <thead><tr><th>{zh?'年':'Year'}</th><th>{a}</th><th>{b}</th><th>{a}−{b}</th><th>{zh?'距离':'Distance'}</th></tr></thead>
      <tbody>{originalRows(e).toReversed().map(r=><tr key={r.year} data-relevant={r.year!==e.omit&&r.year>=since||undefined}>
        <th scope="row">{r.year}{r.year===e.omit&&(zh?' 已剔除':' omitted')}</th><td>{r.a}</td><td>{r.b}</td><td>{r.gap}</td><td>{r.distance}</td>
      </tr>)}</tbody>
    </table></div>
    {!!e.excluded.length&&<p>{zh?'缺值，未配对':'Unmatched, missing'} · {e.excluded.map(r=>r.year+' '+r.missing.join('/')).join(', ')}</p>}
    <p>{e.source} · {e.metric} · {e.adjustment} · {zh?'年度原值，先计算再舍入。':'Annual levels, rounded only for display.'}</p>
    <small>{zh?'资料版本':'Vintages'} · {[...new Set(e.references.flatMap(r=>r.vintages))].map(v=>v??'—').join(', ')}
      <br/>{zh?'批次':'Batch'} {e.stamp.batch.slice(0,12)} · {zh?'读取':'Read'} {e.stamp.retrieved} · {e.rule}<br/>
      {zh?'上游版本未锁定，重开链接会读取届时可用的批次。':'Upstream releases are not pinned. Links reopen the available batch.'}</small>
  </>
}

function Means({e,names}:{e:RateEvidence,names:string[]}){
  const {zh}=useLanguage()
  const {sensitivity:s,total:t,run}=e
  const flips=rankFlips(e)
  const signed=(x:number,places=4)=>(x>0?'+':'')+researchNumber(x,places)
  const unit=zh?' 个百分点':' pp'
  return <>
    <p>{t.n}{zh?' 个共同年等权。':t.n===1?' matched year. ':' matched years, equally weighted. '}
      {e.sameRoundedMean?(zh?'按当前精度，两国均值均约为 ':'Both means round to ')+researchNumber(t.a)+'%':
        names[0]+' '+researchNumber(t.a)+'% · '+names[1]+' '+researchNumber(t.b)+'%'}<br/>
      {names[0]} − {names[1]} ≈ <b>{signed(t.gap,6)}{unit}</b></p>
    <p>{annualCounts(t,names,zh)}{zh?'。':'. '}
      {run&&<>{run.first}–{run.last} · {names[run.gap>0?0:1]}{zh?'每年都更高。':' higher every year.'}</>}</p>
    {s?<><strong>{checks(s.results.length,flips.length,zh)}</strong>
      <p>{zh?'逐年剔除后的平均差范围 ':'Range of mean differences after omitting one year at a time '}
        {signed(s.min)} – {signed(s.max)}{unit}。
        {zh?'例如，去掉 ':' For example, omit '}{t.first} → {signed(s.results[0].gap)}{unit}</p>
      {!!flips.length&&<p>{zh?'去掉以下年份之一会翻转':'Omissions reversing the order'} · {flips.join(', ')}</p>}
      <p>{zh?'均差绝对值低于 0.005 个百分点或两均值显示相同，按近似持平处理，不计反转。':
        'Gaps below 0.005 pp in magnitude or identical displayed means count as near ties, excluded from reversals.'}</p>
      {!!s.zeros.length&&<p>{zh?'去掉后持平':'Omissions resulting in ties'} · {s.zeros.join(', ')}</p>}
      <details><summary>{zh?'查看全部逐年结果':'All leave-one-out means'}</summary>
        <table><thead><tr><th>{zh?'剔除年':'Omitted'}</th><th>{zh?'平均差（百分点）':'Mean difference (pp)'}</th></tr></thead>
          <tbody>{s.results.map(r=><tr key={r.year}><th scope="row">{r.year}</th><td>{signed(r.gap,6)}</td></tr>)}</tbody>
        </table>
      </details>
      <small>{zh?'这里只检查均值排序，不检验最近的连续变化，也不能证明统计显著。':
        'This checks the ranking of means only. It does not test the recent run or statistical significance.'}</small>
    </>:<p>{e.omit?(zh?'本次仅剔除 ':'Only one year excluded · ')+e.omit:zh?'至少需要 3 个共同年才能检查均值排名。':'At least three shared years are needed for this check.'}</p>}
  </>
}

export function Challenge({e,names}:{e:RateEvidence,names:string[]}){
  const {zh}=useLanguage()
  const [show,set]=useState<'values'|'means'|null>(null)
  const opener=useRef<HTMLButtonElement|null>(null)
  function close(){
    set(null)
    opener.current?.focus()
  }
  return <>
    {(['values','means'] as const).map(key=><button key={key} type="button" aria-expanded={show===key}
      aria-controls="gap-detail" onClick={event=>{
        opener.current=event.currentTarget
        set(show===key?null:key)
      }}>{key==='values'?(zh?'看怎么算的':'Check the calculation'):(zh?'均值排名可靠吗？':'Check the mean ranking')}</button>)}
    <div className="gapDetail" id="gap-detail" hidden={!show} onKeyDown={event=>{
      if(event.key==='Escape'){event.stopPropagation();close()}
    }}>
      {show&&<><button type="button" onClick={close}>{zh?'收起并返回':'Close and return'}</button>
        {show==='values'?<Calculation e={e}/>:<Means e={e} names={names}/>}</>}
    </div>
  </>
}
