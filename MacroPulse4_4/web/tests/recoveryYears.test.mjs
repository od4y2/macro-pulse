import test from 'node:test'
import assert from 'node:assert/strict'
import { parseQuestion } from '../src/research/studyPlan.ts'
import { recoveryRows } from '../src/workspace/recovery.ts'

test('Everyday questions offer descriptive series and explicitly reject gaps',()=>{
  const suggested=parseQuestion('美国工作好找了吗，东西还涨得快吗？')
  assert.equal(suggested.topic,'indicators')
  assert.deepEqual(suggested.metrics,['unemployment_rate','cpi_inflation'])
  assert.equal(parseQuestion('我想看看美国房价').error,'coverage')
  assert.equal(parseQuestion('明年找工作会容易吗').error,'scope')
})

test('Recovery questions distinguish after, since and explicit bounds',()=>{
  assert.deepEqual(parseQuestion('美国在2020年后经济恢复得怎么样？'),{country:'USA',topic:'recovery',period:{from:'2021'}})
  assert.deepEqual(parseQuestion('美国自2020年以来经济复苏情况如何？').period,{from:'2020'})
  assert.deepEqual(parseQuestion('中国2020年到2024年经济复苏情况如何？').period,{from:'2020',through:'2024'})
  assert.equal(parseQuestion('美国2024年到2020年经济复苏情况如何？').error,'period')
})

test('A change needs comparable source, vintage, frequency and unit',()=>{
  const row=(year,id,value,extra={})=>({
    indicator_id:id,period:year+'-01-01',value,frequency:'annual',vintage:'v1',source:'test',
    unit:id==='gdp_real_level'?'constant_local_currency':'percent', ...extra
  })
  const input=[
    row(2019,'gdp_real_level',100),row(2019,'unemployment_rate',5),
    row(2020,'gdp_real_level',80,{vintage:'v2'}),row(2020,'unemployment_rate',6,{source:'other'}),
    row(2021,'gdp_real_level',125),row(2021,'unemployment_rate',4),
    row(2022,'gdp_real_level',130,{frequency:'quarterly'}),row(2022,'unemployment_rate',3,{unit:'unknown'}),
  ]
  const result=recoveryRows(input,{base:2019,from:2020})
  assert.equal(result.end,2021)
  assert.equal(result.rows[1].gdp,null)
  assert.equal(result.rows[1].jobs,null)
  assert.equal(result.rows[2].gdp,25)
  assert.equal(result.rows[2].jobs,-1)
})
