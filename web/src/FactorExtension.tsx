import {useEffect,useState} from 'react'
import {useLanguage} from './Language.tsx'
import {appendHistory,compareRuns,confirm,type FactorHistory,type FactorRun} from './factorHistory.ts'
import {checkFactor,type FactorCheck} from './factorRecheck.ts'
import type {Snapshot} from './model.ts'

function gapText(reasons:Record<string,string>,zh:boolean){
  const fields:Record<string,string>=zh?{growth:'GDP 增速',lag_growth:'上年 GDP 增速',inflation:'CPI 通胀率',unemployment:'失业率',previous:'上年失业率'}:
    {growth:'GDP growth',lag_growth:'Prior GDP growth',inflation:'CPI inflation',unemployment:'Unemployment',previous:'Prior unemployment'}
  return Object.entries(reasons).map(([name,why])=>{
    const label=why==='missing'?(zh?'缺失':'missing'):why==='coverage'?(zh?'暂无该年覆盖':'year not covered'):
      why==='source'?(zh?'来源不符':'source mismatch'):(zh?'未通过核验':'unverified')
    return (fields[name]??name)+' '+label
  }).join(zh?'、':', ')||(zh?'未取得完整共同样本':'No complete common sample')
}

function slope(run:FactorRun){
  const fit=run.fit as {terms?:{name:string,estimate:number}[]}|undefined
  const estimate=fit?.terms?.find?.(term=>term?.name==='growth')?.estimate
  return typeof estimate==='number'?estimate.toFixed(5):'—'
}

export function FactorExtension({snapshot,history,shown}:{snapshot:Snapshot,history:FactorHistory,shown:FactorRun}){
  const {zh}=useLanguage()
  const [requested,request]=useState(()=>new URLSearchParams(location.search).get('check')==='1')
  const [preview,show]=useState<{history:FactorHistory,shown:FactorRun,result?:FactorCheck}>()
  const [pending,setPending]=useState(false)
  const [message,set]=useState<'saved'|'revised'|'failed'>()
  useEffect(()=>{
    if(!requested)return
    const controller=new AbortController()
    checkFactor(history,snapshot,controller.signal,shown).then(result=>{
      if(!controller.signal.aborted)show({history,shown,result})
    }).catch(()=>{if(!controller.signal.aborted)show({history,shown})})
    return ()=>controller.abort()
  },[requested,history,snapshot,shown])
  const ready=preview?.history===history&&preview.shown===shown
  const check=ready?preview.result:undefined
  // The main study editor is bound to the original URL. After an append,
  // recheck the latest confirmed cutoff separately, excluding later years.
  const diff=check&&check.prior.end!==shown.end?compareRuns(check.prior,check.current):null
  const revised=diff&&diff.status!=='failed'&&diff.status!=='missing'&&
    (diff.revisedYears.length>0||diff.newYears.length>0)
  async function save(action:'append'|'revise'){
    if(!check||pending)return
    setPending(true)
    try{
      if(action==='revise'){
        if(!revised)return
        await confirm(history.id,check.current,null,history)
        set('revised')
      }else{
        if(!check.extension)return
        await appendHistory(history,check.extension)
        set('saved')
      }
      request(false)
    }catch{set('failed')}
    finally{setPending(false)}
  }
  const next=check?.extension
  return <section className="factorRead">
    <button type="button" className="factorPreview" disabled={pending} aria-expanded={requested} onClick={()=>{
      request(!requested);show(undefined);set(undefined)
    }}>{requested?(zh?'收起追加预览':'Close preview'):(zh?'检查修订与可追加年份':'Check revisions and complete years')}</button>
    {requested&&(!ready?<p role="status">{zh?'核对完整年份…':'Checking complete years…'}</p>:
      !check?<p role="alert">{zh?'无法核对同一口径的结果，保留原版。':'Unable to verify comparable data. Original retained.'}</p>:<>
        <p>{zh?'按当前版本回算，不能还原当时已知信息。':'Recomputed with current data. Historical availability is unverified.'}</p>
        <p>{zh?'上次确认截止年':'Last confirmed cutoff'} · {check.prior.end}　{zh?'最新完整年':'Latest complete year'} · {check.available??'—'}</p>
        <div className="factorWindow" aria-live="polite">
          <strong>{zh?'原窗口':'Saved window'} · {check.prior.start}–{check.prior.end}</strong>
          <p>{zh?'原窗口有效样本':'Complete observations in the original window'} · {check.prior.rows.length} → {check.current.rows.length}</p>
          {check.diff.newYears.some(y=>y<=check.prior.end)&&
            <p>{zh?'原窗口恢复可用':'Now complete within the original window'} · {check.diff.newYears.filter(y=>y<=check.prior.end).join(', ')}</p>}
          <strong>{zh?'延长窗口 · 新增有效样本':'Extension · Additional complete observations'} · {check.appended.length}
            {check.appended.length>0&&<>　{check.appended.join(', ')}</>}</strong>
          {check.gaps.map(gap=><p key={gap.year}>{gap.year} · {gapText(gap.reasons,zh)} ·
            {gap.year>check.prior.end?(zh?' 从该年起暂停追加':' Append stops here'):(zh?' 原窗口有缺口，暂停追加':' Gap in saved window. Append paused')}</p>)}
        </div>
        {!!check.diff.revisedYears.length&&<p>{zh?'同时有历史修订':'Historical revisions also detected'} · {check.diff.revisedYears.join(', ')}</p>}
        {revised&&<>
          <p>{check.prior.start}–{check.prior.end} · {zh?'共同样本（年）':'Common years'} · {check.prior.rows.length} → {check.current.rows.length}　
            {zh?'增长系数（控制通胀）':'Growth coefficient, controlling for inflation'} · {slope(check.prior)} → {slope(check.current)}</p>
          <button type="button" className="factorRevision" disabled={pending} onClick={()=>save('revise')}>
            {zh?'确认截至 '+check.current.end+' 年的修订并保留原版':'Save revisions through '+check.current.end+' and retain original'}</button>
        </>}
        {diff?.status==='missing'&&<p>{zh?'上次确认的样本有缺口，暂停保存修订。':'Previously confirmed years are missing. Revision saving is paused.'}</p>}
        {next?<><p>{zh?'共同样本（年）':'Common years'} · {check.prior.rows.length} → {next.rows.length}　
          {zh?'增长系数（控制通胀）':'Growth coefficient, controlling for inflation'} · {slope(check.prior)} → {slope(next)}</p>
          {next.rows.filter(row=>row.year>check.prior.end).map(row=><p key={row.year}>{row.year} · GDP {row.growth.toFixed(3)}% · CPI {row.inflation.toFixed(3)}% · {zh?'失业率变化':'Unemployment change'} {row.delta} {zh?'个百分点':'pp'}</p>)}
          <button type="button" className="factorAppend" disabled={pending} onClick={()=>save('append')}>
            {zh?'确认追加至 '+next.end+' 年并保留原版':'Append through '+next.end+' and retain original'}</button></>:
          <p>{zh?'没有可连续追加的完整年。缺增长、通胀或失业率时保留上次确认版本。':'No complete year to append. Missing growth, inflation or unemployment leaves the prior version intact.'}</p>}
      </>)}
    {message==='saved'&&<p role="status">{zh?'已增加本机版本。下方图表仍为原期计算，可在版本列表查看追加结果。':'New version saved. The chart retains the original scope. Select the new version in history.'}</p>}
    {message==='revised'&&<p role="status">{zh?'已保留原版并保存修订。下方图表仍对应最初的截止年。':'Revision saved alongside the original. The chart retains the original cutoff.'}</p>}
    {message==='failed'&&<p role="alert">{zh?'记录已变化或无法写入，请重新核对。':'History changed or storage unavailable. Check again.'}</p>}
  </section>
}
