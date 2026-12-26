// From the project copy, pipe python -m web.tests.study_matrix to this script.
// The adapter supplies original periods, units and the independent common-year list.
import {createInterface} from 'node:readline'
import assert from 'node:assert/strict'
import {parseQuestion} from '../src/research/studyPlan.ts'
import {guideRoute,guideHref,canCompareYears} from '../src/research/guideRoute.ts'
import {annualGap} from '../src/research/annualGap.ts'
import {metrics} from '../src/shared/model.ts'
import {translate} from '../src/shared/messages.ts'

const selected=process.argv.slice(2)
const count=new Map()
const seen=new Set()
let countries,ids,empty=0,one=0,split=0
for await(const line of createInterface({input:process.stdin})){
  const rec=JSON.parse(line)
  if(rec.batch){
    countries=rec.countries
    ids=Object.keys(countries)
    console.log('Batch',rec.batch.slice(0,12),ids.length,'economies')
    continue
  }
  const {id,dates,data}=rec
  if(selected.length&&!selected.includes(id))continue
  const [country,peer]=data.countries
  const label=[id,country,peer].join(' ')
  assert.ok(canCompareYears(id)&&country!==peer&&!seen.has(label),label)
  seen.add(label)
  const period=dates.cmp_from?{from:dates.cmp_from,through:dates.cmp_through}:undefined
  const plan={topic:'economies',country,peer,metric:id,...(period?{period}:{})}
  const parsed=guideRoute(new URLSearchParams(guideHref(plan)),ids)
  assert.deepEqual(parsed.plan,plan,label)
  for(const lang of ['zh','en']){
    const tr=translate[lang],zh=lang==='zh'
    const names=[country,peer].map(k=>tr(countries[k])).join(zh?'、':', ')
    const when=period?' '+period.from+'–'+period.through+(zh?' 年的':''):''
    const term=zh&&id==='health_expenditure_pct_gdp'?'医疗卫生支出占 GDP 比重':
      zh&&id==='tertiary_enrollment'?'高等教育毛入学率':!zh&&id==='cpi_inflation'?'CPI':tr(metrics[id].label)
    const question=names+when+' '+term+(zh?'差多少？':'?')
    assert.deepEqual(parseQuestion(question,2026),plan,question)
  }
  const result=annualGap(data,country,peer,period)
  assert.ok(result,label)
  assert.equal(result.per100,id==='mobile_subscriptions_per100',label)
  assert.deepEqual(result.rows.map(r=>r.year),data.common.map(p=>p.slice(0,4)),label)
  assert.equal(result.missing.length,data.periods.length-data.common.length,label)
  const n=data.common.length
  if(!n){assert.equal(result.total,null);empty++}
  else{
    const [a,b]=data.cells.map(row=>data.common.reduce((s,date)=>s+row[data.periods.indexOf(date)].value,0)/n)
    const t=result.total
    assert.ok(Math.abs(a-b-t.gap)<1e-9,label)
    assert.equal(t.higher+t.lower+t.tied,n,label)
    if(n===1)one++
    if(n>=3){
      assert.ok(result.split>0&&result.split<n,label)
      const withSplit={...plan,split:result.rows[result.split].year}
      assert.deepEqual(guideRoute(new URLSearchParams(guideHref(withSplit)),ids).plan,withSplit,label)
      split++
    }
  }
  count.set(id,(count.get(id)??0)+1)
  if(count.get(id)===ids.length*(ids.length-1))console.log('PASS',id,count.get(id))
}
assert.ok(ids?.length>1)
const expected=selected.length?selected:Object.keys(metrics).filter(canCompareYears)
assert.deepEqual([...count.keys()].sort(),expected.sort())
for(const n of count.values())assert.equal(n,ids.length*(ids.length-1))
console.log('PASS',seen.size,'ordered studies,',empty,'empty,',one,'single year,',split,'with subperiods')
