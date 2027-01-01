import test from 'node:test'
import assert from 'node:assert/strict'
import { comparisonHref, comparisonPlan, comparisonRoute } from '../src/research/studyPlan.ts'
import { resumeTarget } from '../src/app/resumeView.ts'
import { topicSeries, topicLink, exceptions } from '../src/home/topicModel.ts'
import { growthInputs } from '../src/research/paired/growthInputs.ts'
import { pairPresentation } from '../src/research/paired/pairPresentation.ts'

const g='gdp_real_growth',u='unemployment_rate'
const start='2016-01-01',end='2025-12-31'
import {card,paired} from './topicFixtures.mjs'
const economy={iso:'DEU',cards:[
  card(g,[[2016,3],[2017,2],[2018,1],[2019,-1],[2020,1]]),
  card(u,[[2015,5],[2016,4],[2018,3],[2019,3],[2020,4]])]}
const snapshot={economies:[economy]}

test('mixed growth axes round-trip through draft, confirmation and saved views in either order',()=>{
  for(const reverse of [true,false]){
    const [x,y,tx,ty]=reverse?[u,g,'pp_change','level']:[g,u,'level','pp_change']
    const plan={x,y,tx,ty,mode:'time_series',annual:'',lag:'0',start,end}
    const href=comparisonHref('DEU',plan)
    const route=link=>comparisonRoute(new URLSearchParams(link),['DEU'])
    const saved=link=>resumeTarget({href:link,batch:'A',auto:false},snapshot)
    assert.deepEqual(comparisonPlan(route(href)),plan)
    assert.equal(saved(href).href,href)
    const request={x_indicator:x,y_indicator:y,x_transform:tx,y_transform:ty}
    const labels=pairPresentation({request,frequency:'annual'},[],false,s=>s,'guide')
    assert.match(reverse?labels.x:labels.y,/Change in Unemployment/)
    assert.doesNotMatch(reverse?labels.y:labels.x,/Change in/)
    for(const bad of [href+'&pairChanges=1',href+'&tx=pp_change',href.replace(/pairChanges=./,'pairChanges=xy')]){
      assert.equal(route(bad),null)
      assert.equal(saved(bad),null)
    }
  }
})
test('growth keeps exact calendar bases and rejects shifted inputs, vintages or invalid values',()=>{
  for(const reverse of [true,false]){
    const request={mode:'time_series',country_order:['DEU'],lag_steps:0,date_range:[start,'2020-12-31'],
      x_indicator:reverse?u:g,y_indicator:reverse?g:u,x_transform:reverse?'pp_change':'level',y_transform:reverse?'level':'pp_change'}
    const points=[[2016,3,-1],[2019,-1,0],[2020,1,1]].map(([year,a,b])=>({
      country_iso3:'DEU',x_value:reverse?b:a,y_value:reverse?a:b,x_period:year+'-01-01',y_period:year+'-01-01',x_vintage:'2026-12-01',y_vintage:'2026-12-01'}))
    const study=paired(request,points)
    const audited=growthInputs(study,snapshot)
    assert.equal(audited.swapped,reverse)
    assert.deepEqual(audited.rows.map(r=>r.b),[-1,null,null,0,1])
    assert.equal(audited.rows[0].inputs[1].period,'2015-01-01')
    const {count,n,hits}=exceptions('growth',audited.rows)
    assert.deepEqual([count,n,hits.map(r=>r.year)],[2,3,[2020]])
    for(const patch of [{x_vintage:'old'},{x_value:NaN},{y_value:11},{y_period:'2015-01-01'}]){
      assert.equal(growthInputs({...study,points:[{...study.points[0],...patch},...study.points.slice(1)]},snapshot),false)
    }
    assert.equal(growthInputs({...study,request:{...request,lag_steps:1}},snapshot),undefined)
    assert.equal(growthInputs({...study,request:{...request,x_transform:'level',y_transform:'level'}},snapshot),false)
    assert.equal(growthInputs({...study,sampleId:'a'.repeat(64)},snapshot),false)
    study.points[0].y_transform='yoy'
    assert.equal(growthInputs(study,snapshot),false)
  }
})
test('price observations outlive a broken index, but the fixed base and change comparisons never skip gaps',()=>{
  const e={cards:[card('cpi_inflation',[[2016,3],[2017,2],[2019,1],[2020,-1],[2026,3]])]}
  const href=topicLink('prices','DEU',2019,2025)
  const rows=topicSeries(e,'prices',Number(new URLSearchParams(href).get('topicEnd')))
  assert.deepEqual([rows[0].year,rows[0].b,rows[2].b,rows[3].a,rows[3].b],[2016,103,null,1,null])
  const {n,count,hits}=exceptions('prices',rows)
  assert.deepEqual([n,count,hits.map(r=>r.year)],[2,2,[2017]])
})
test('net easing followed by unchanged growth is not a slowdown, no event differs from no data',()=>{
  const pair=(a,b)=>({a,b})
  assert.deepEqual(exceptions('rates',[pair(null,-1)]),{n:0,count:0,hits:[]})
  assert.deepEqual(exceptions('rates',[pair(0,-1)]),{n:1,count:0,hits:[]})
  assert.deepEqual(exceptions('rates',[pair(-1,0)]),{n:1,count:1,hits:[]})
  assert.deepEqual(exceptions('rates',[pair(-2,-1),pair(-3,null)]),{n:1,count:1,hits:[pair(-2,-1)]})
})
