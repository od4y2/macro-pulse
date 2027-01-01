import test from 'node:test'
import assert from 'node:assert/strict'
import { lookupCatalog,quickAction,reportQuery } from '../src/app/lookup.ts'
import { comparisonCatalog } from '../src/explore/metricIndex.ts'

const cards=['gdp_real_level_usa','unemployment_rate','cpi_inflation','gdp_real_growth'].map(indicator_id=>({
  title:indicator_id, indicator_id, latest:{source:{code:'example'}},
}))
const countries=[['USA','United States'],['JPN','Japan'],['CHN','China'],['IND','India']].map(([iso,name])=>({iso,name,cards}))
const find=(query,global=true)=>lookupCatalog(query,countries,countries[2],global)

test('search within a comparison uses the group unless an economy was named',()=>{
  const catalog=comparisonCatalog(countries)
  const search=text=>lookupCatalog(text,countries,countries[2],true,catalog)
  for(const query of ['','GDP','通胀','cpi_inflation']){
    assert.equal(search(query).catalog,catalog)
    assert.ok(search(query).choices.length>0)
  }
  for(const text of ['Japan','日本物价','CPI JPN']){
    assert.equal(search(text).catalog,undefined)
    assert.equal(search(text).target.iso,'JPN')
  }
})

test('US is a complete country token and download terms have an explicit destination',()=>{
  for(const text of ['US CPI','ＣＰＩ　ｕｓ','U.S. CPI','CPI U.S']){
    assert.equal(find(text).target.iso,'USA')
    assert.equal(find(text).choices[0].indicator_id,'cpi_inflation')
  }
  for(const text of ['industry','USAGE','trust','gdp_real_level_usa'])assert.equal(find(text).target.iso,'CHN')
  for(const term of [' PDF ','导出 PDF','报告下载','研究报告','download report'])assert.ok(reportQuery(term))
  for(const term of ['GDP','AI 简报','复核 ZIP','pdfium','宏观报告'])assert.ok(!reportQuery(term))
})

test('exact name and code matches lead to the country, not a country-specific series',()=>{
  for (const q of ['美国','United States','USA',' ｕＳａ ']){
    const {found,target,choices}=find(q)
    assert.equal(target.iso,'USA')
    assert.deepEqual(found,[countries[0]])
    assert.equal(choices[0].indicator_id,'gdp_real_growth')
  }
  assert.equal(find('indicator').target.iso,'CHN')
  assert.equal(find('美国',false).choices.length,0)
})

test('a country name and metric can be combined in either order',()=>{
  for (const query of ['日本物价','日本 CPI','CPI japan','jpn   cpi','ＪＰＮ　ＣＰＩ']){
    const {target,choices,found}=find(query)
    assert.equal(target.iso,'JPN')
    assert.deepEqual(found,[])
    assert.deepEqual(choices.map(c=>c.indicator_id),['cpi_inflation'])
  }
  assert.equal(find('United States 失业率').choices[0].indicator_id,'unemployment_rate')
  assert.equal(find('gdp_real_level_usa').target.iso,'CHN')
  assert.equal(find('gdp_real_level_usa').choices[0].indicator_id,'gdp_real_level_usa')
  assert.deepEqual(find('日本 没有这项读数').choices,[])
})

test('latest values preserve the economy and distinguish overall from youth unemployment',()=>{
  const japan={...countries[1],cards:[...cards,{indicator_id:'youth_unemployment_rate',title:'Youth unemployment'}]}
  const search=q=>lookupCatalog(q,[countries[2],japan],countries[2],true)
  for(const q of ['日本失业率','日本最新失业率','日本最近的失业率是多少？','目前日本的失业率']){
    const result=search(q)
    assert.equal(result.target.iso,'JPN')
    assert.deepEqual(result.choices.map(c=>c.indicator_id),['unemployment_rate','youth_unemployment_rate'])
  }
  assert.deepEqual(search('日本最新总体失业率').choices.map(c=>c.indicator_id),['unemployment_rate'])
  assert.deepEqual(search('日本最新青年失业率').choices.map(c=>c.indicator_id),['youth_unemployment_rate'])
  assert.deepEqual(search('日本最新通胀率').choices.map(c=>c.indicator_id),['cpi_inflation'])
})

test('whole comparisons are explicit and unsupported conditions stay intact for review',()=>{
  for(const q of ['中日通胀','中国和日本的通胀率谁更高','中国和日本最新的通胀率哪国高？']){
    assert.deepEqual(quickAction(q,countries),{kind:'pair',first:countries[2],second:countries[1],metric:'cpi_inflation'})
  }
  for(const q of ['中国和日本的核心通胀率谁更高','中国和日本2022年通胀率谁更高','中国和冰岛的通胀率谁更高','日本最新月度失业率','中国和日本和美国的通胀率谁更高']){
    assert.equal(quickAction(q,countries),undefined)
    assert.deepEqual(find(q).choices,[])
  }
})
