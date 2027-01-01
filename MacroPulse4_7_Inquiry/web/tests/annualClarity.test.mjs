import test from 'node:test'
import assert from 'node:assert/strict'
import {parseQuestion} from '../src/research/studyPlan.ts'
import {annualHeadline} from '../src/comparison/annualHeadline.ts'
import {rateEvidence,validFive,fivePlan,auditRows,auditTable,originalSummary} from '../src/research/annualGap.ts'
import {readAnnual,sharedCount,newGoal,asShared} from '../src/research/annualQuestion.ts'
import {guideHref,guideRoute} from '../src/research/guideRoute.ts'
import {comparisonHref} from '../src/research/okun.ts'
import {annualRates} from '../src/shared/evidence.ts'
const order=['CHN','JPN'],batch={batch_id:'0123456789ab',retrieved:'2026-01-01',revision:null}
const metric='cpi_inflation'
const matrix=(from,m=metric)=>{
  const periods=Array.from({length:2026-from},(_,i)=>String(from+i))
  return {periods,countries:order,frequency:'annual',raw_unit:annualRates[m][1],cells:order.map((_,i)=>periods.map(y=>({
    value:i?2:y==='2023'?null:+y-2020,vintage:'synthetic',source:'World Bank '+annualRates[m][0]})))}
}
const ten={from:'2016',through:'2025'},q={intent:'mean',timeMode:'calendar'}
const root=matrix(2016),base=rateEvidence(root,order,metric,batch,ten,q)
const five={...q,...fivePlan(base)}
const trial=(d=matrix(2021),spec=five,old=root)=>rateEvidence(d,order,metric,batch,spec.period,spec,old)

test('natural comparison, incomplete economy and goal, ambiguity and exclusion isolation',()=>{
  const q=t=>parseQuestion(t,2026)
  const full=q('中日过去十年平均通胀率谁高')
  assert.equal(full.intent,'mean')
  assert.deepEqual([full.country,full.peer],order)
  for(const raw of ['中日谁表现好','Who performed better, China or Japan?','谁表现好']){
    const sketch=q(raw).repair
    assert(sketch,raw)
    assert.equal(sketch.intent,undefined)
    assert.equal(sketch.metric,'')
    if(raw!=='谁表现好')assert.deepEqual([sketch.country,sketch.peer],order)
  }
  const partial=q('中国过去十年平均通胀率谁高').repair
  assert.deepEqual([partial.country,partial.peer,partial.metric,partial.period,partial.intent],['CHN','',metric,ten,'mean'])
  assert.notEqual(q('去掉 2016').topic,'economies')
  for(const raw of ['中日核心通胀谁高','中国失业率和美国CPI谁更高'])assert.equal(q(raw).repair,undefined)
})
test('ten original years and five calendar years stay distinct with a missing shared year',()=>{
  const e=trial()
  assert(validFive(e))
  assert.deepEqual(e.origin,base)
  assert.deepEqual(fivePlan(e,true),{timeMode:'calendar',period:ten,members:undefined})
  assert.deepEqual([e.total.n,e.total.a,e.total.b,e.total.gap],[4,3,2,1])
  assert.deepEqual(e.missing,['2023'])
  const url=new URLSearchParams(comparisonHref(e))
  assert.equal(url.get('mp_v'),'3')
  const request=readAnnual(url)
  assert.equal(sharedCount(request),5)
  assert.deepEqual(trial(undefined,{...request,period:five.period}),e)
  const shared=asShared(request,['2020','2021','2022','2024','2025'],5)
  const cross=trial(matrix(2020),shared)
  assert(validFive(cross))
  assert.equal(cross.total.n,5)
  assert.equal(cross.total.a,12/5)
  const draft={topic:'economies',country:'CHN',peer:'JPN',metric,...shared}
  const link=guideHref(draft)
  assert.equal(guideRoute(new URLSearchParams(link),order).href,link)
  assert.equal(sharedCount(readAnnual(new URLSearchParams(comparisonHref(cross)))),5)
  const changed={...shared,...newGoal(shared,'trend')}
  assert.equal(changed.ten,undefined)
  assert.equal(sharedCount(changed),5)
  const few=asShared(changed,['2022','2024','2025'],5)
  assert.equal(sharedCount(readAnnual(new URLSearchParams(guideHref({...draft,...few})))),5)
  const [head,row]=auditRows([['year'],['2024']],0,cross)
  assert.equal(row.length,head.length)
  assert.equal(row[head.indexOf('original_mean_gap')],base.total.gap)
  assert.deepEqual(JSON.parse(row[head.indexOf('original_year_first_second_vintages')]).map(r=>r[0]),base.rows.map(r=>r.year))
})
test('trial rejects malformed links, mismatched vintage, old sample, unverified changes or stacked omissions',()=>{
  const params=new URLSearchParams(comparisonHref(trial()))
  for(const [name,value] of Object.entries({mp_v:'2',mp_time:'fixed',mp_n:'4',mp_origin:'unknown',mp_goal:'trend',cmp_through:'2026',mp_sample:'2021,2022,2024',mp_omit:'2024'})){
    const p=new URLSearchParams(params);p.set(name,value)
    assert.equal(readAnnual(p),null,name)
  }
  for(const key of ['mp_n','mp_origin','mp_v']){
    const p=new URLSearchParams(params);p.append(key,p.get(key))
    assert.equal(readAnnual(p),null)
    p.delete(key);assert.equal(readAnnual(p),null)
  }
  const changed=matrix(2021)
  changed.cells[0][0].vintage='different'
  assert.equal(trial(changed).reason,'period')
  const altered=matrix(2016)
  altered.cells[0][7].value=12
  assert.equal(trial(undefined,five,altered).reason,'period')
  assert.equal(trial(undefined,{...five,ten:{...five.ten,batch:'ffeeddccbbaa'}}).reason,'period')
  assert.equal(trial(undefined,five,null).reason,'period')
  assert.equal(trial(undefined,{...five,omit:'2024',sample:['2021','2022','2024','2025']}).reason,'period')
  assert(!validFive({...trial(),origin:trial()}))
})
test('four annual rates allow replacement of a single omission and count only matched years',()=>{
  for(const m of Object.keys(annualRates)){
    const d=matrix(2016,m),sample=d.periods.filter(y=>y!=='2023')
    for(const omit of ['2016','2021','2025']){
      const e=rateEvidence(d,order,m,batch,ten,{...q,omit,sample})
      assert.equal(e.total.n,8)
      assert.equal(e.total.a,sample.filter(y=>y!==omit).reduce((s,y)=>s+(+y-2020),0)/8)
      assert.equal(e.skipped.year,omit)
      assert.equal(fivePlan(e),undefined)
    }
  }
})
test('a missing interior year allows only distance between endpoints; a single year cannot answer cross-year targets',()=>{
  const d=matrix(2021)
  const current=trial(d)
  assert.match(annualHeadline({...current,intent:'distance'},order,'CPI',true).text,/中间有缺口/)
  for(const row of d.cells)for(const c of row.slice(1))c.value=null
  for(const intent of ['trend','mean','distance','count']){
    const e=rateEvidence(d,order,metric,batch,five.period,{...q,intent})
    const text=annualHeadline(e,order,'CPI',false)
    assert.equal(text.primary,'last')
    assert.match(text.text,/multi-year/)
  }
})

test('shared trial summary and audit table use the same original and current rows',()=>{
  const table=matrix(2021),full=trial(table)
  assert.equal(originalSummary(full).gap,base.total.gap)
  const omit=rateEvidence(root,order,metric,batch,ten,{...q,omit:'2016',sample:base.rows.map(r=>r.year)})
  assert.equal(originalSummary(omit).gap,originalSummary(base).gap)
  for(const [matrix,e] of [[root,omit],[table,full]]){
    const [header,...data]=auditTable(matrix,e,e)
    assert.equal(data.length,matrix.periods.length)
    for(const row of data){
      assert.equal(row.length,header.length)
      const get=k=>row[header.indexOf(k)]
      const y=get('year')
      assert.equal(get('sample_status'),y===e.omit?'omitted_by_user':y==='2023'?'missing':'included')
      assert.equal(get('matched_n'),e.total.n)
      assert.equal(get('first_mean'),e.total.a)
      assert.equal(get('mean_gap_pp'),e.total.gap)
      assert.equal(get('CHN'),y==='2023'?null:+y-2020)
      assert.equal(get('JPN'),2)
    }
  }
})
