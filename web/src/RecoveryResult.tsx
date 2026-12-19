import {useQuery} from './api.ts'
import {useLanguage} from './Language.tsx'
import {useRevealResult} from './StudyFields.tsx'
import {metrics, queryId, type Snapshot} from './model.ts'
import {recoveryQuery, recoveryRows, type Observation, type RecoveryOptions} from './recovery.ts'

function number(n:number,digits:number){
  return n!==0 && Math.abs(n)<10**-digits ? String(+n.toPrecision(3)) : n.toFixed(digits)
}
function percent(n:number|null,digits=2){
  return n===null?'—':number(n,digits)+'%'
}

export function RecoveryResult({snapshot,options}:{snapshot:Snapshot,options:RecoveryOptions}){
  const {zh,tr}=useLanguage()
  const {country,base,from,prices,growth}=options
  const {data,error}=useQuery<{history:Observation[]}>(recoveryQuery(options),queryId(snapshot))
  const resultRef=useRevealResult(!!data)
  if(error)return <p role="alert">{tr(error)}</p>
  if(!data)return <p role="status">{tr('Loading country profile…')}</p>
  const result=recoveryRows(data.history,options)
  if(!result.rows)return <p role="status">{result.error==='base'
    ?(zh?'基准年缺少可用的实际 GDP 或失业率，请更换基准年。':'Real GDP or unemployment is unavailable for the base year. Choose another year.')
    :(zh?'所选期间没有同时提供实际 GDP 和失业率的年份，请调整起始年。':'No year in this period has both real GDP and unemployment. Adjust the start year.')}</p>
  const {end,rows}=result
  const last=rows[rows.length-1]
  const years=rows.slice(1)
  const count=years.filter(r=>r.gdp!==null && r.jobs!==null).length
  const reached=years.filter(r=>r.gdp!==null && r.gdp>=0 && r.jobs!==null && r.jobs<=0).map(r=>r.year)
  const gaps=rows.some(r=>r.gdp===null || r.jobs===null || (growth && r.growth===null) || (prices && r.inflation===null))
  function compare(delta:number|null,isRate:boolean){
    if(delta===null)return zh?'无法比较':'Unavailable'
    if(!delta)return zh?'持平':'Unchanged'
    const amount=number(Math.abs(delta),isRate?3:2)+(isRate?(zh?' 个百分点':' pp'):'%')
    if(zh)return (delta>0?'高出 ':'低了 ')+amount
    return amount+(delta>0?' higher':' lower')
  }
  return <div className="guideResult recoveryResult" ref={resultRef}>
    <h3 role="status">{country} · {zh?end+' 年与 '+base+' 年相比':end+' compared with '+base}</h3>
    <div className="labStats">
      <div>{zh?'实际 GDP':'Real GDP'}<strong>{compare(last.gdp,false)}</strong></div>
      <div>{tr('Unemployment')}<strong>{compare(last.jobs,true)}</strong></div>
    </div>
    {count>1 && <p>{zh?
      from+'–'+end+' 年间有 '+count+' 个可比年份。其中 '+reached.length+' 年'+
        (reached.length>0 && reached.length<=5?'（'+reached.join('、')+'）':'')+'的实际 GDP 达到或超过 '+base+' 年水平，失业率也不高于 '+base+' 年。':
      'In '+reached.length+' of '+count+' comparable years during '+from+'–'+end+', real GDP was at least as high as the baseline and unemployment was no higher.'}
    </p>}
    <div className="labTable" tabIndex={0} role="region" aria-label={zh?'年度对照表':'Annual comparison'}>
      <table>
        <thead><tr>
          <th scope="col">{zh?'年份':'Year'}</th>
          <th scope="col">{zh?'实际 GDP 较基准':'Real GDP vs. base'}</th>
          {growth && <th scope="col">{tr('Real GDP growth')}</th>}
          <th scope="col">{tr('Unemployment')}</th>
          {prices && <th scope="col">{tr('CPI inflation')}</th>}
        </tr></thead>
        <tbody>{rows.map(r=><tr key={r.year}>
          <th scope="row">{r.year}{r.year===base && <span>{zh?' 基准':' Base'}</span>}</th>
          <td>{r.gdp!==null && r.gdp>0?'+':''}{percent(r.gdp)}</td>
          {growth && <td>{percent(r.growth)}</td>}
          <td>{percent(r.unemployment,3)}</td>
          {prices && <td>{percent(r.inflation)}</td>}
        </tr>)}</tbody>
      </table>
    </div>
    {gaps && <p>{zh?'“—”表示数据缺失或口径不可比。缺失值不补零，也不借用其他年份。':'A dash marks missing or incompatible data. No zeros or adjacent years are substituted.'}</p>}
    <details>
      <summary>{zh?'计算方法与数据来源':'Methods and sources'}</summary>
      <p>{zh?'实际 GDP 采用不变价本币，较基准变化 =（当年值 ÷ 基准年值 − 1）× 100%。失业率差 = 当年失业率 − 基准年失业率，单位为百分点。每项差值仅使用同来源、同版本的年度值。':'Real GDP uses constant local currency. The change is (year ÷ base − 1) × 100%. Subtract the base unemployment rate from the annual rate for percentage points. Each comparison requires the same source and vintage within that series.'}</p>
      <div className="guideInputs">{data.history.filter(r=>[base,end].includes(+r.period.slice(0,4))).map(r=>
        <div key={r.indicator_id+r.period}>
          <strong>{r.period.slice(0,4)} · {tr(metrics[r.indicator_id].label)}</strong>
          <span>{r.value??'—'} · {tr(r.source??'—')}</span>
          <span>{zh?'版本':'Vintage'} · {r.vintage??'—'}</span>
        </div>)}</div>
      <p>{country} · {from}–{end} · {zh?'本地批次':'Local batch'} {snapshot.batch_id}</p>
    </details>
  </div>
}
