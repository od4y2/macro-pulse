import test from 'node:test'
import assert from 'node:assert/strict'
import { chartStatistics, compareObservations, inspectObservation, jobWindow } from '../src/charts/chartTools.ts'
import { series } from '../src/shared/model.ts'

const observation = (year,value,extra={})=>({period:year+'-01-01',value,provider:'test',code:'series',...extra})
const cardFor = (points,latest=points.findLast(p=>p.value!==null))=>({
  points,latest:{...latest,frequency:'annual',unit:'percent',source:{system:'test',code:'series'}},change:null,
})
const points = [2,null,0,4,4].map((value,index)=>observation(2000+index,value))

test('employment study marks two real adjacent values and never substitutes an old year or source',()=>{
  const rows=[4.98,4.67,4.59,4.615].map((value,i)=>observation(2022+i,value,
    {provider:'world_bank',code:'SL.UEM.TOTL.ZS',vintage:'v1'}))
  const card={...cardFor(rows),indicator_id:'unemployment_rate'}
  card.latest.source={system:'world_bank',code:'SL.UEM.TOTL.ZS'}
  assert.deepEqual(jobWindow(card,2023),{points:rows.slice(0,2),delta:-.31})
  assert.deepEqual(jobWindow(card,2025),{points:rows.slice(2),delta:.025})
  assert.equal(jobWindow(card,2022),null)
  assert.equal(jobWindow({...card,indicator_id:'gdp_real_growth'},2023),null)
  for(const patch of [{value:null},{provider:'other'},{vintage:'v2'},{code:'other'}]){
    const points=[{...rows[0],...patch},...rows.slice(1)]
    assert.equal(jobWindow({...card,points},2023),null)
  }
  assert.equal(jobWindow({...card,points:[...rows,rows[1]]},2023),null)
})

test('mean, earliest tied extrema, explicit missing points and selected interval',()=>{
  const card = cardFor(points)
  const stats = chartStatistics(card,series(card,'All'))
  assert.deepEqual(stats,{count:4,gaps:1,mean:2.5,min:{point:points[2],count:1},max:{point:points[3],count:2}})
  assert.equal(inspectObservation(card,points[2]).reason,'missing')
  assert.deepEqual(compareObservations(card,points,points[3],points[0]),
    {start:points[0],end:points[3],delta:2,gaps:1,percentagePoints:true})
})

test('a missing row breaks prior comparison and counts as a gap',()=>{
  const card = cardFor([points[0],points[2],points[3],points[4]])
  assert.equal(inspectObservation(card,points[2]).reason,'absent')
  assert.equal(chartStatistics(card,card.points).gaps,1)
  assert.equal(compareObservations(card,card.points,points[0],points[3]).gaps,1)
  assert.equal(compareObservations(card,card.points,points[0],points[0]).reason,'same')
  assert.equal(compareObservations(card,card.points,points[0],points[1]).reason,'missing')
  assert.equal(inspectObservation(card,points[3]).delta,4)
})

test('change records require the adjacent comparable period and preserve recorded display',()=>{
  const record={prior_period:points[2].period,prior_value_display:'0',change_display:'+4 pp',direction:'up'}
  const current={...points[3],change:record}
  const card=cardFor([points[2],current])
  assert.equal(inspectObservation(card,current).record,record)
  assert.equal(inspectObservation(card,{...current,change:{...record,prior_period:points[0].period}}).record,undefined)
  assert.equal(inspectObservation({...card,change:record},points[3]).record,record)
})

test('uses unrounded raw values and handles negatives and nonpercentage units',()=>{
  const data = [observation(2017,-1.007,{display:'-1.01'}),observation(2018,0),
    observation(2024,0.0101,{display:'0.01'}),observation(2025,0.0152,{display:'0.02'})]
  const card = cardFor(data)
  card.latest.unit='index'
  const shown=series(card,'5Y')
  assert.equal(shown.length,2)
  assert.equal(chartStatistics(card,shown).mean,(0.0101+0.0152)/2)
  const result=compareObservations(card,shown,shown[0],shown[1])
  assert.equal(result.delta,0.0152-0.0101)
  assert.equal(result.percentagePoints,false)
  assert.equal(chartStatistics(card,data).min.point.value,-1.007)
})

test('reports single, empty and incompatible samples and constant series',()=>{
  const constant = [observation(2020,-2),observation(2021,-2)]
  const card=cardFor(constant)
  assert.equal(chartStatistics(card,constant).max.count,2)
  assert.equal(chartStatistics(card,constant).min.point,constant[0])
  assert.deepEqual(chartStatistics(card,[constant[0]]),{reason:'sample',count:1,gaps:0})
  assert.deepEqual(chartStatistics(card,[observation(2020,null)]),{reason:'sample',count:0,gaps:1})
  assert.equal(chartStatistics(card,[constant[0],constant[0]]).reason,'basis')
  const changedSource = {...constant[1],provider:'different'}
  assert.equal(chartStatistics(card,[constant[0],changedSource]).reason,'basis')
  assert.equal(compareObservations(card,[constant[0],changedSource],constant[0],changedSource).reason,'basis')
  const quarterly={...card,latest:{...card.latest,frequency:'quarterly'}}
  const january=observation(2025,1)
  const april=observation(2025,0,{period:'2025-04-01'})
  assert.equal(inspectObservation({...quarterly,points:[january,april]},april).delta,-1)
})
