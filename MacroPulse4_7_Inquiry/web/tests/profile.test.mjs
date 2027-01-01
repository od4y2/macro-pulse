import test from 'node:test'
import assert from 'node:assert/strict'
import {profileValue,originalValue,profileChange} from '../src/comparison/profileModel.ts'
import {translate} from '../src/shared/messages.ts'

test('country readings distinguish missing, zero, percentage points and relative growth',()=>{
  assert.equal(profileValue(null,'percent',true).number,'—')
  assert.equal(profileValue(0,'percent',true).number,'0.00')
  assert.equal(profileValue(-0.0014,'percent',true).number,'-0.0014')
  assert.equal(profileValue(2.94952520485207,'percent_per_year',true).number,'2.95')
  assert.equal(profileChange('-1.17 pp',true),'−1.17 个百分点')
  assert.equal(profileChange('+2.16 %',false),'+2.16%')
  assert.equal(profileChange('+1.22 pp',false),'+1.22 pp')
  assert.equal(profileChange('0 pp',true),'0 个百分点')
  assert.equal(profileChange('+<0.01 pp',true),'+<0.01 个百分点')
})
test('large readings use the correct source scale while preserving raw precision',()=>{
  const n=25146527796000
  assert.equal(originalValue(n),'25,146,527,796,000')
  assert.equal(originalValue(2.94952520485207),'2.94952520485207')
  assert.deepEqual(profileValue(n,'constant_local_currency',true),{number:'25.15',suffix:'万亿本币'})
  assert.deepEqual(profileValue(24665.201,'billions_chained_2017_usd_saar',false),{number:'24.67',suffix:'tn USD'})
  assert.deepEqual(profileValue(712.13,'billions_chained_2017_usd_saar',true),{number:'712.13',suffix:'十亿美元'})
})
test('profile dates and age warnings use the supplied period and threshold',()=>{
  assert.equal(translate.zh('2026 Q3'),'2026 年第 3 季度')
  assert.equal(translate.en('2026 Q3'),'2026 Q3')
  assert.equal(translate.zh('stale'),'数据较旧')
  const age=translate.zh('Last observed 2024-01-01 is 2.917 frequency steps before as_of 2026-12-19 (lagging at >= 2 steps); the value is shown but flagged stale.')
  assert.match(age,/2024-01-01/)
  assert.match(age,/2.917/)
  assert.doesNotMatch(age,/stale/)
})
