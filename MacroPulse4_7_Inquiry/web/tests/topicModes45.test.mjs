import test from 'node:test'
import assert from 'node:assert/strict'
import {topicSeries,topicLink,growthPlot,exceptions} from '../src/home/topicModel.ts'
import {topicReading} from '../src/home/topicReading.ts'
import {growthInputs} from '../src/research/paired/growthInputs.ts'

import {card,paired} from './topicFixtures.mjs'
const g='gdp_real_growth',u='unemployment_rate'
test('index mode shares its original base and cannot reconnect across a missing year',()=>{
  const href=topicLink('prices','DEU',2021,2022,true)
  assert.equal(href,'?story=prices&country=DEU&year=2021&topicEnd=2022&topicMode=1')
  const e={cards:[card('cpi_inflation',[[2013,3],[2014,2],[2021,1]])]}
  const rows=topicSeries(e,'prices',2022,undefined,true)
  assert.equal(rows[0].year-1,2012)
  assert.ok(Math.abs(rows[1].b-105.06)<1e-10)
  assert.deepEqual([rows[8].a,rows[8].b],[1,null])
})
test('unemployment levels follow the same years, not the previous baseline, and survive swapped axes',()=>{
  const values=[[2016,2],[2017,1],[2018,3],[2019,2],[2020,-2]]
  const economy={iso:'DEU',cards:[card(g,values),card(u,values.map(([y,v])=>[y,5-v]))]}
  const read=mode=>topicSeries(economy,'growth',2020,2016,mode)
  const rows=read(true),change=read(false)
  assert.equal(change[0].b,null)
  assert.equal(growthPlot(change,'DEU').fit,null)
  assert.ok(Math.abs(growthPlot(rows,'DEU').fit.r+1)<1e-10)
  assert.equal(growthPlot(rows.map(r=>({...r,b:1})),'DEU').fit,null)
  assert.equal(exceptions('growth',rows,true).count,4)
  for(const reverse of [true,false]){
    const points=rows.map(({year,a,b})=>({country_iso3:'DEU',x_period:year+'-01-01',y_period:year+'-01-01',
      x_value:reverse?b:a,y_value:reverse?a:b,x_vintage:'2026-12-01',y_vintage:'2026-12-01'}))
    const study=paired({mode:'time_series',lag_steps:0,x_indicator:reverse?u:g,
      y_indicator:reverse?g:u,x_transform:'level',y_transform:'level',country_order:['DEU']},points)
    const snapshot={economies:[economy]}
    const result=growthInputs(study,snapshot)
    assert.ok(result.alternate)
    assert.equal(result.swapped,reverse)
    assert.deepEqual(result.rows,rows)
    study.points[2].x_vintage='v2'
    assert.equal(growthInputs(study,snapshot),false)
  }
})
test('second lag rematches t+1 and t+2 without shifting policy years, substituting months or skipping gaps',()=>{
  const e={cards:[
    card('policy_rate_international',[[2020,4],[2021,3],[2022,2],[2023,3],[2024,4]],'12'),
    card(g,[[2021,2],[2022,3],[2023,1],[2025,4]])]}
  const one=topicSeries(e,'rates')
  const two=topicSeries(e,'rates',undefined,undefined,true)
  assert.deepEqual(one.map(r=>r.year),two.map(r=>r.year))
  assert.deepEqual([one.at(-4).b,two.at(-4).b],[1,-2])
  assert.deepEqual(two.at(-4).inputs.map(p=>p.period),['2020-12-01','2021-12-01','2022-01-01','2023-01-01'])
  assert.match(topicReading('rates',two.at(-4),undefined,true,true).text,/2023 年实际 GDP 增速下降 2/)
  assert.deepEqual(two.slice(-3).map(r=>r.b),[null,null,null])
  assert.equal(exceptions('rates',two).count,1)
  e.cards[0].points[0].period='2020-11-01'
  assert.equal(topicSeries(e,'rates',undefined,undefined,true).at(-4).a,null)
})

test('positive slowdown, flat prices, deflation and acceleration are distinct outcomes',()=>{
  const e={cards:[card('cpi_inflation',[[2015,3],[2016,2],[2017,0],[2018,-1],[2019,3]])]}
  const rows=topicSeries(e,'prices',2019,2015)
  const text=rows.map((r,i)=>topicReading('prices',r,rows[i-1],true).text)
  assert.match(text[1],/降至 .*上涨/)
  assert.match(text[2],/降至 0\.00%.*持平/)
  assert.match(text[3],/降至 .*下降/)
  assert.match(text[4],/升至 .*上涨/)
  const {n,count,hits}=exceptions('prices',rows)
  assert.deepEqual([n,count,hits.map(r=>r.year)],[4,3,[2016]])
  e.cards[0].points.push({...e.cards[0].points[2]})
  const broken=topicSeries(e,'prices',2019,2015)
  assert.deepEqual([broken[2].conflict,broken[4].a,broken[4].b],[true,3,null])
})
test('no fitted line with three pairs, undefined correlation for a constant, source and unit mismatches excluded',()=>{
  const e={cards:[card(g,[[2022,1],[2023,2],[2024,3]]),card(u,[[2021,5],[2022,4],[2023,2],[2024,1]])]}
  const series=()=>topicSeries(e,'growth',2024,2022)
  const plot=growthPlot(series(),'DEU')
  assert.equal(plot.fit,null)
  assert.ok(Number.isFinite(plot.r))
  assert.equal(growthPlot(series().map(r=>({...r,a:3})),'DEU').r,undefined)
  e.cards[1].points[0].provider='bis'
  assert.deepEqual(series().map(r=>r.b),[null,-2,-1])
  e.cards[0].latest.unit='percent'
  assert.ok(series().every(r=>r.conflict&&r.a===null))
})
test('hikes, cuts, no move, missing December and vintage disagreement use separate denominators',()=>{
  const e={cards:[card('policy_rate_international',[[2014,2],[2015,3],[2016,4],[2017,3],[2018,2],[2019,2]],'12'),
   card(g,[[2015,4],[2016,3],[2017,3],[2018,2],[2019,3],[2020,4]])]}
  const rows=()=>topicSeries(e,'rates',2019,2015)
  const group=hikes=>{
    const {n,count,hits}=exceptions('rates',rows(),false,hikes)
    return [n,count,hits.map(r=>r.year)]
  }
  assert.deepEqual(rows().map(({a,b})=>[a,b]),[[1,-1],[1,0],[-1,-1],[-1,1],[0,1]])
  assert.deepEqual(group(true),[5,2,[2016]])
  assert.deepEqual(group(false),[5,2,[2017]])
  assert.equal(rows().filter(r=>r.a===0).length,1)
  e.cards[0].points.splice(1,1)
  assert.deepEqual(group(true),[3,0,[]])
  e.cards[1].points[2].vintage='2025-12-01'
  assert.equal(rows()[2].conflict,true)
  assert.deepEqual(group(false),[2,1,[]])
  e.cards[0].latest.frequency='annual'
  assert.deepEqual(group(false),[0,0,[]])
})
