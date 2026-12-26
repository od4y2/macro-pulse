import { useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import { useQuery } from '../shared/api.ts'
import { changeDirection, type Metric } from '../shared/model.ts'

type Props={batch:string,country:string,metric:Metric,date?:string}
type CPI={source:string,method:string,change:number,months:number,2024:number,2025:number}
type Values=Record<string,number>

// A separate source may explain a gap. It must never change a primary chart,
// the scale of a comparison, a board sort key, or the rows exported from it.
export function ReferenceSeries(props:Props){
  const {country,metric}=props
  const kind=metric==='neet_rate'?'neet':country==='DEU'&&metric==='policy_rate_international'?'euro':
    country==='USA'&&metric==='cpi_inflation'?'bls':null
  return kind?<Reading key={country+kind} {...props} kind={kind}/>:null
}

function Reading({batch,country,date,kind}:Props&{kind:'bls'|'euro'|'neet'}){
  const {zh}=useLanguage()
  const [selection,pick]=useState('')
  const [attempt,retry]=useState(0)
  const {data,error}=useQuery<CPI|Values>('/api/supplement?'+new URLSearchParams({country,kind}),batch,attempt)
  if(!data)return <div className="refSeries" role="status">{error?
    <button onClick={()=>retry(attempt+1)}>{zh?'重新读取补充数据':'Retry reference data'}</button>:
    (zh?'读取补充数据…':'Loading reference…')}</div>
  const scope=zh ?'独立参考，不计入主序列和排名。':'Separate reference, excluded from the main series and rankings.'
  if(kind==='bls'){
    const cpi=data as CPI
    return <div className="refSeries">
      <div><strong>{zh?'美国 · 2025 年 CPI-U 年均涨幅':'US · 2025 annual average CPI-U change'}</strong>
        <b data-direction={changeDirection(cpi.change)}>{cpi.change}%</b></div>
      <p>{zh?'美国劳工统计局按已发布的 11 个月计算年均值，10 月缺报。':'BLS used 11 published months. October was unavailable.'} {scope}</p>
      <small>{zh?'年均指数':'Annual index'}　{cpi[2024]} → {cpi[2025]}　<a href={cpi.source} target="_blank" rel="noreferrer">BLS ↗</a> · <a href={cpi.method} target="_blank" rel="noreferrer">{zh?'计算说明':'Method'} ↗</a></small>
    </div>
  }
  const values=data as Values
  const periods=Object.keys(values).sort().reverse()
  const period=date?.slice(0,7)||selection||periods[0]
  if(values[period]==null)return null
  const euro=kind==='euro'
  const label=euro?(zh?'欧元区政策利率':'Euro area policy rate'):(zh?'青年 NEET 比例 · ILO 模型估计':'Youth NEET share · ILO modelled')
  const url=euro?'https://data.bis.org/topics/CBPOL/BIS%2CWS_CBPOL%2C1.0/M.XM':'https://data.worldbank.org/indicator/SL.UEM.NEET.ME.ZS'
  return <div className="refSeries">
    <div><strong>{label}</strong>
      {date?<time>{period}</time>:<select aria-label={label} value={period} onChange={e=>pick(e.target.value)}>
        {periods.map(p=><option key={p}>{p}</option>)}
      </select>}
      <b aria-live="polite" data-direction={euro?changeDirection(values[period]):undefined}>{values[period]}%</b>
    </div>
    <p>{euro?(zh?'德国本国序列止于 1998 年 12 月。1999 年起可参考欧元区共同利率。':'Germany’s national series ended in December 1998. The common euro area rate applies from 1999.'):
      (zh?'上图为原统计序列。此处为未就业、未接受教育或培训的青年占比估算。':'The chart uses the original series. This estimate covers young people outside employment, education and training.')} {scope}</p>
    <small>{periods.at(-1)} – {periods[0]} · <a href={url} target="_blank" rel="noreferrer">{euro?'BIS · M.XM':'WDI · SL.UEM.NEET.ME.ZS'} ↗</a></small>
  </div>
}
