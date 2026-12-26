import assert from 'node:assert/strict'
import test from 'node:test'
import { topicSeries } from '../src/home/topicModel.ts'
import { topicCopy, topicReading } from '../src/home/topicReading.ts'
import { boardRows } from '../src/home/boardModel.ts'
import { initialMetric } from '../src/explore/exploration.ts'

function card(id,observations,month='01'){
  const points=observations.map(([year,value])=>({period:year+'-'+month+'-01',value,code:id,provider:'local'}))
  return {indicator_id:id,points,latest:{source:{system:'local',code:id},frequency:month==='12'?'monthly':'annual',...points.at(-1)}}
}
test('topic readings compare raw inflation even after a gap breaks the price index',()=>{
  const row={year:2025,a:0.061,b:null,inputs:[]}
  const previous={...row,year:2024,a:0.063}
  const zh=topicReading('prices',row,previous,true)
  const en=topicReading('prices',row,previous,false)
  assert.equal(zh.conclusion,'通胀放缓，物价仍在上涨')
  assert.equal(en.conclusion,'Inflation slowed as prices kept rising')
  assert.equal(en.text,'Inflation fell from 0.06% to 0.06%. Average prices rose from the prior year.')
  assert.equal(topicCopy('prices',2015,true).labels[1],'价格指数 · 2015 年为 100')
  assert.equal(topicReading('prices',row,undefined,false).conclusion,'Average prices rose')
})
test('topic readings distinguish missing growth from a zero change in the next year',()=>{
  const row={year:2020,a:-0.003456,b:0,inputs:[]}
  assert.equal(topicReading('rates',row,undefined,true).text,
    '12 月政策利率较上年同期下降 0.00346 个百分点，2021 年实际 GDP 增速持平。')
  assert.equal(topicReading('rates',row,undefined,false).conclusion,
    'Year-end rates fell and growth held steady the next year')
  assert.equal(topicReading('rates',{...row,b:null},undefined,false).conclusion,null)
  assert.equal(topicReading('growth',{...row,a:2,b:0.5},undefined,true).conclusion,
    '实际产出增长，失业率也上升')
})

test('a missing inflation rate breaks the base-100 chain and a later rate remains readable',()=>{
  const prices=card('cpi_inflation',[[2016,10],[2017,-5],[2019,1],[2025,2]])
  const rows=topicSeries({cards:[prices]},'prices')
  assert.ok(Math.abs(rows[1].b-104.5)<1e-10)
  assert.equal(rows[2].a,null)
  assert.equal(rows.at(-1).b,null)
  assert.equal(rows.at(-1).a,2)
})
test('growth uses same-year changes and the December rate comparison uses the following year',()=>{
  const cards=[
    card('gdp_real_growth',[[2022,2],[2023,3],[2024,2.2],[2025,2.2]]),
    card('policy_rate_international',[[2021,5],[2022,4],[2023,3.5],[2024,3]],'12'),
    card('unemployment_rate',[[2023,4.5],[2024,4.7],[2025,4.6]])]
  assert.equal(initialMetric('?story=rates&country=CHN'),'policy_rate_international')
  const growth=topicSeries({cards},'growth').at(-1)
  assert.deepEqual([growth.year,growth.a,growth.b],[2025,2.2,-.1])
  const rates=topicSeries({cards},'rates')
  assert.deepEqual(rates.slice(-2).map(x=>[x.year,x.a,x.b]),[[2023,-.5,-.8],[2024,-.5,0]])
  cards[1].points.splice(1,1)
  assert.equal(topicSeries({cards},'rates').at(-2).a,null)
})
test('a date shared by two earlier series outside the rolling window stays comparable',()=>{
  const rows=[['CHN',[[1998,2],[2025,3]]],['JPN',[[1998,2.5],[2024,4]]],['DEU',[[1998,1]]],['USA',[[1999,3]]]]
    .map(([iso,data])=>({iso,name:iso,cards:[card('cpi_inflation',data)]}))
  const same=boardRows(rows,'cpi_inflation','5Y','1998-01-01','low',s=>s,false)
  assert.deepEqual(same.rows.map(r=>r.economy.iso),['DEU','CHN','JPN','USA'])
  assert.equal(same.rows[1].outside,true)
  assert.equal(same.rows[3].value,undefined)
  assert.equal(same.rows[1].delta,null)
})
