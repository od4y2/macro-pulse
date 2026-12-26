import assert from 'node:assert/strict'
import test from 'node:test'
import { cardGroups, comparisonCatalog, coverageLabel, coreCards, matchesIndicator, metricGroups, metricOrder, orderedCards } from '../src/explore/metricIndex.ts'
import { metrics } from '../src/shared/model.ts'

const catalog=missing=>Object.keys(metrics).reverse().map(id=>({
  indicator_id:id,title:metrics[id].label,latest:missing.includes(id)?null:{value:0},
}))
const ids=rows=>rows.map(row=>row.indicator_id)
const usa=catalog([])
const china=catalog(['gdp_real_level_usa','policy_rate'])

test('comparison uses catalogue coverage, including zeroes and a US-only series, in either economy order',()=>{
  const cn={iso:'CHN',name:'China',cards:china}
  const us={iso:'USA',name:'United States',cards:usa}
  for(const input of [[cn,us],[us,cn]]){
    const catalog=comparisonCatalog(input)
    assert.equal(catalog.cards.length,15)
    assert.deepEqual(ids(catalog.groups.core),['gdp_real_growth','cpi_inflation','unemployment_rate','policy_rate_international'])
    assert.deepEqual(ids(catalog.groups.missing).sort(),['gdp_real_level_usa','policy_rate'])
    assert.equal(coverageLabel(catalog,'policy_rate_international',true),'覆盖 2 个经济体')
    assert.equal(coverageLabel(catalog,'policy_rate',true),'仅美国')
    assert.equal(coverageLabel(catalog,'policy_rate',false),'United States only')
  }
  const partial=comparisonCatalog([cn])
  assert.equal(coverageLabel(partial,'policy_rate',false),'No data')
  assert.equal(coverageLabel(partial,'policy_rate_international',true),'仅中国')
})

test('every known series has a place and the four core readings lead every list',()=>{
  assert.deepEqual([...metricOrder].sort(),Object.keys(metrics).sort())
  assert.deepEqual(ids(orderedCards(usa)),metricOrder)
  assert.deepEqual(ids(coreCards(usa)),['gdp_real_growth','cpi_inflation','unemployment_rate','policy_rate'])
  assert.deepEqual(ids(coreCards(china)),['gdp_real_growth','cpi_inflation','unemployment_rate','policy_rate_international'])
})

test('country tables and searches preserve missing entries after observations, including observed zero',()=>{
  const before=structuredClone(china)
  const rows=china.map(card=>({indicator_id:card.indicator_id,latest_value:card.latest?.value??null}))
  const result=metricGroups(rows,item=>item.latest_value!==null)
  assert.deepEqual(ids(Object.values(result).flat()),ids(orderedCards(china)))
  assert.deepEqual(ids(result.missing).sort(),['gdp_real_level_usa','policy_rate'])
  assert.deepEqual(china,before)
})

test('partial data never duplicates a rate or invents a shortcut',()=>{
  const subset=china.filter(c=>c.indicator_id.startsWith('policy_rate'))
  assert.deepEqual(ids(orderedCards(subset)),['policy_rate_international','policy_rate'])
  assert.deepEqual(ids(coreCards(subset)),['policy_rate_international'])
  const empty=subset.map(c=>({...c,latest:null}))
  assert.deepEqual(coreCards(empty),[])
  assert.equal(cardGroups(empty).missing.length,2)
})

test('index search recognizes source codes, identifiers, aliases, both languages and full-width text',()=>{
  const cpi={indicator_id:'cpi_inflation',title:'Consumer price inflation',
    latest:{source:{system:'world_bank',code:'FP.CPI.TOTL.ZG'}}}
  for(const query of ['fp.cpi.totl.zg','cpi_inflation','物价','消费价格','CPI 通胀','ＣＰＩ','inflation','']){
    assert.ok(matchesIndicator(cpi,query),query)
  }
  assert.ok(!matchesIndicator(cpi,'CPI 失业'))
  assert.deepEqual(ids(orderedCards(china).filter(c=>matchesIndicator(c,'利率'))),['policy_rate_international','policy_rate'])
})
