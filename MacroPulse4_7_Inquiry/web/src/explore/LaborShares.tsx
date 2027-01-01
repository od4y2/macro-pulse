import { SaveStudy } from '../workspace/SaveStudy.tsx'
import { useLayoutEffect, useState } from 'react'
import { useQuery } from '../shared/api.ts'
import { useLanguage } from '../shared/Language.tsx'
import { queryId, type Snapshot } from '../shared/model.ts'
import { storyHref } from '../home/storyRoute.ts'
import { fields, matchesShares, shareLabels, shareLink, shareResidual, type Ratios, type SharePlan, type ShareRow } from './laborShares.ts'

const percent=(v?:number)=>v==null?'—':v+'%'

export function LaborShares({plan,snapshot}:{plan:SharePlan,snapshot:Snapshot}){
  const {zh,tr}=useLanguage()
  const {country,share,period}=plan
  const path='/api/labor?'+new URLSearchParams({country,share,...period})
  const [attempt,retry]=useState(0)
  const {data,error,loading}=useQuery<Ratios>(path,queryId(snapshot),attempt)
  useLayoutEffect(()=>{
    if(loading||!history.state?.fromJobs)return
    const frame=requestAnimationFrame(()=>{
      const start=document.querySelector<HTMLButtonElement>('.laborShares .returnToJobs')
      if(!start||document.activeElement!==document.body)return
      start.focus({preventScroll:true})
      start.scrollIntoView({block:'start',behavior:'instant'})
    })
    return ()=>cancelAnimationFrame(frame)
  },[loading,path])
  const economy=snapshot.economies.find(e=>e.iso===country)
  const locationLabel=tr(economy?.name??country)
  const again=<button type="button" className="secondary" onClick={()=>retry(n=>n+1)}>{zh?'重试补充资料':'Retry supplement'}</button>
  const back=history.state?.fromJobs===true&&<button className="returnToJobs" onClick={()=>history.back()}>
    ← {zh?'返回原就业图':'Back to original jobs chart'}</button>
  if(loading)return <div>{back}<p role="status">{zh?'核对补充资料…':'Checking supplemental data…'}</p></div>
  if(!data||!matchesShares(data,plan,snapshot.batch_id)||data.retrieved!==snapshot.retrieved||data.revision!==snapshot.revision){
    const primary=economy?.cards.find(c=>c.indicator_id==='unemployment_rate')
    const rates=primary?.latest?.frequency==='annual'&&primary.latest.unit==='percent'&&primary.points.filter(p=>
      p.provider==='world_bank'&&p.code===shareLabels.u[2]&&p.evidence_label==='real'&&p.value!=null&&Number.isFinite(p.value)&&
      p.value>=0&&p.value<=100&&p.period.slice(0,4)>=(period?.from??'')&&p.period.slice(0,4)<=(period?.through??'2200'))
    return <div className="laborShares">{back}
      <p role="alert">{locationLabel} · {error?tr(error):zh?'无法核实补充表的来源、版本或读数。':'Could not verify the supplement source, edition or values.'}</p>
      {rates&&!!rates.length&&<p>{zh?'主库总体失业率':'Overall unemployment, main batch'} · {rates.map(p=>p.period.slice(0,4)+' '+p.value+'%').join(' / ')}</p>}
      {again}
      <a href={period?.through?storyHref(country,+period.through):'?story=jobs&country='+country}>{zh?'回到就业专题':'Return to jobs'}</a>
      <a href={'?page=overview&metric=unemployment_rate&country='+country}>{zh?'查主库失业率':'View main unemployment series'}</a>
    </div>
  }
  const lang=zh?0:1
  const rows=data.rows
  const from=rows[0].year,end=rows.at(-1)!.year
  const checked=rows.filter(r=>typeof r.decline==='boolean'&&!r.issue)
  const falls=checked.filter(r=>r.decline)
  const cases=falls.filter(r=>r.exception)
  const y=(cases.at(-1)??falls.at(-1)??checked.at(-1))?.year
  const target=share==='check'?'p':share
  const last=rows.findLast(r=>r[target]!=null)
  const pair=y?rows.slice(y-from-1,y-from+1):[]
  const yr=(r:ShareRow)=>r.year-1+'–'+r.year
  const scope=from===end?String(end):from+'–'+end
  return <section className="laborShares">{back}
    <small>{zh?'补充资料':'Supplement'} · {locationLabel} · {scope} · WDI / ILOEST</small>
    <h2 role="status">{shareLabels[share][lang]} {share!=='check'&&(last?
      (from===end?'':(zh?' · 最近观测 ':' · Last observation ')+last.year+' · ')+percent(last[target]):
      (zh?'未收录所选年值':'No readings in the requested years'))}</h2>
    {share==='check'&&<>
      {y&&<div className="shareFocus">
        <strong>{cases.length?(zh?'最近反例':'Latest exception'):(zh?'核对年对':'Check pair')} · {y-1}–{y}</strong>
        {fields.map(k=><span key={k}>{shareLabels[k][lang]} {pair.map(r=>percent(r[k])).join(' → ')}</span>)}
        {pair[1].exception&&pair[1].p!<pair[0].p!&&<p>{zh?'参与率下降，抵消了劳动力中就业比重上升的影响。':'Lower participation offset a higher employed share of the labour force.'}</p>}
        {pair[1].decline&&!pair[1].exception&&<p>{zh?'这两年失业率下降，就业人口占比上升。其他年份还要看参与率。':'Unemployment fell and the employment share rose here. Check participation in other years.'}</p>}
        <a href={storyHref(country,y)}>{zh?'对比总体和青年失业率':'Compare overall and youth unemployment'} →</a>
      </div>}
      {y&&<SaveStudy key={path} snapshot={snapshot} topic="shares" country={country} year={y} shares={data}/>}
      <p>{zh?'可核对相邻年对':'Verified adjacent years'} {checked.length}/{rows.length-1}
        {' · '}{zh?'失业率下降':'Unemployment fell'} {falls.length}
        {' · '}{zh?'其中就业人口占比未升':'Of these, employment share did not rise'} {cases.length}</p>
      {!checked.length?<p>{zh?'证据不足，至少需要两个连续可比年。':'Insufficient evidence. Two consecutive comparable years are required.'}</p>:
        !falls.length?<p>{zh?'已核对年对中失业率没有下降。':'No fall in unemployment in the verified pairs.'}</p>:
        !cases.length?<p>{zh?'在可核对的下降年份中未见反例。':'No exception in verified years of falling unemployment.'}</p>:
        <p>{zh?'反例':'Exceptions'} · {cases.map(r=><a key={r.year} href={'#share-'+r.year}>{yr(r)} </a>)}</p>}
    </>}
    <p>{zh?'失业率以劳动力为分母。参与率和就业人口占比以 15 岁及以上人口为分母，分子分别是劳动力和就业人口。仅凭比率无法判断就业人数、谁退出求职或政策效果。':
      'Unemployment uses the labour force. Participation and employment divide the labour force and employed people by the population aged 15+. Ratios cannot establish changes in headcount, individual exits or policy effects.'}</p>
    {share==='check'?(checked.length>0&&<div className="shareMath">
      <b>{zh?'就业人口占比 ≈ 参与率 ×（1 − 失业率 / 100）':'Employment share ≈ participation × (1 − unemployment / 100)'}</b>
      <small>{zh?'输入为百分数。残差为公布值减推算值，三项舍入容差为 0.001501 个百分点。':'Use percent inputs. Residual = published − implied. Combined rounding tolerance is 0.001501 pp.'}</small>
      {pair.map(r=>{
        const {implied,residual}=shareResidual(r)!
        return <span key={r.year}>{r.year} · {r.p} × (1 − {r.u} / 100) = {implied}%<br/>
          {zh?'残差':'Residual'} {r.e} − {implied} = {residual} {zh?'个百分点':'pp'}</span>
      })}
    </div>):
      <a href={shareLink('check',country,from===end&&end>1801?{from:String(end-1),through:String(end)}:period)}>
        {shareLabels.check[lang]} {from===end&&end>1801?end-1+'–'+end:scope} →</a>}
    {rows.some(r=>r.issue)&&again}
    <div className="shareTable" role="region" tabIndex={0} aria-label={zh?'补充资料原表':'Supplemental observations'}>
      <table><thead><tr><th scope="col">{zh?'年':'Year'}</th>
        {fields.map(k=><th scope="col" key={k}>{shareLabels[k][lang]}</th>)}
        {share==='check'&&<th scope="col">{zh?'与上年核对':'Prior-year check'}</th>}
      </tr></thead><tbody>
        {rows.map((r,i)=><tr key={r.year} id={'share-'+r.year} tabIndex={-1} data-exception={r.exception||undefined}>
          <th scope="row">{r.year}</th>
          {fields.map(k=><td key={k}>{percent(r[k])}</td>)}
          {share==='check'&&<td>{!i?'—':r.issue?
            (r.issue==='identity'?(zh?'恒等式不符':'Identity mismatch'):r.issue==='revision'?(zh?'主库修订不符':'Revision mismatch'):
              r.issue==='missing'?(zh?'缺少原值':'Missing data'):(zh?'无法核对':'Unverified')+' · '+r.issue):
              (r.exception?(zh?'反例':'Exception'):(zh?'已核对':'Verified'))+' · '+r.vintage+(r.version===r.vintage?'':' · '+r.version)}</td>}
        </tr>)}
      </tbody></table>
    </div>
    <p>{zh?'全表为年度模型估计。补充表更新':'Annual model estimates. Supplement updated'} {data.source} · {zh?'采集':'Collected'} {data.collected}
      {share==='check'&&<> · {zh?'同年失业率核对主库批次':'Unemployment checked against main batch'} {data.batch_id.slice(0,12)} · {zh?'读取':'Read'} {data.retrieved}</>}</p>
    {fields.map(k=><a key={k} target="_blank" rel="noreferrer" href={'https://data.worldbank.org/indicator/'+data.codes[k]}>{shareLabels[k][lang]} · {data.codes[k]} ↗</a>)}
  </section>
}
