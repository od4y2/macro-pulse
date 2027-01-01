import {readFileSync} from 'node:fs'
import {parseQuestion,comparisonOffer} from '../src/research/studyPlan.ts'
import {readAnnual} from '../src/research/annualQuestion.ts'
import {annualRates} from '../src/shared/evidence.ts'
import {rateEvidence} from '../src/research/annualGap.ts'
import {executiveSummary} from '../src/comparison/executiveSummary.ts'
import {calendarWindow} from '../src/comparison/comparisonModel.ts'

const file=name=>readFileSync(process.argv[2]+'/'+name,'utf8')
const {retrieved,release_seed,series,source_codes,countries}=JSON.parse(file('golden.json'))
const batch={retrieved,batch_id:release_seed}
function answer(question){
  const anchor=+retrieved.slice(0,4)
  const draft=parseQuestion(question,anchor)
  if(draft.error)throw Error(question+' '+draft.error)
  const p=new URLSearchParams(comparisonOffer(draft,anchor).href)
  const settings=readAnnual(p), dates=calendarWindow(p)
  const metric=p.get('metric'),country=p.get('country'),peer=p.get('peer'),order=[country,peer]
  const from=+dates.from,through=+dates.through
  const periods=Array.from({length:through-from+1},(_,i)=>String(from+i))
  const cells=order.map(id=>periods.map(y=>({value:series[metric][id][y]??null,source:'World Bank '+source_codes[metric],vintage:retrieved})))
  const e=rateEvidence({countries:order,periods,cells,raw_unit:annualRates[metric][1],frequency:'annual'},order,metric,batch,dates,settings)
  if(e.reason)throw Error(question+' '+e.reason)
  const {primary}=executiveSummary(e,order.map(id=>countries[id]),metric,true)
  return {country,peer,metric,from,through,intent:e.intent,primary,years:e.rows.map(r=>+r.year),first_mean:e.total.a,second_mean:e.total.b,last_gap:e.latest.gap}
}
const results=file('queries.csv').trim().split(/\r?\n/).slice(1).map(line=>{
  const [id,question]=line.split(',',2)
  return {id,...answer(question)}
})
console.log(JSON.stringify(results,null,2))
