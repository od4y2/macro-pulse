import test from 'node:test'
import assert from 'node:assert/strict'
import {researchNumber, researchCell} from '../src/research/researchFormat.ts'

test('estimates use fixed decimal places with no negative zero',()=>{
  assert.equal(researchNumber(0.7117574396333676),'0.71')
  assert.equal(researchNumber(-1.005),'-1.01')
  assert.equal(researchNumber(4),'4.00')
  assert.equal(researchNumber(-0),'0.00')
  assert.equal(researchNumber(0.005),'0.01')
  assert.equal(researchNumber(2.5,1),'2.5')
  assert.equal(researchNumber(2.5,4),'2.5000')
})

test('nonzero estimates and bounds stay distinguishable from zero',()=>{
  assert.equal(researchCell('ci_low',-0.0042),'-0.0042')
  assert.equal(researchCell('ci_high',0.00032),'0.00032')
  assert.equal(researchCell('slope_se',0.000000123),'1.2e-7')
  assert.equal(researchCell('residual',-1e-13),'-1e-13')
})

test('missing values have a placeholder and text is never parsed as a number',()=>{
  for(const value of [undefined,null,NaN,Infinity,-Infinity]){
    assert.equal(researchNumber(value),'—')
    assert.equal(researchCell('p_value',value),'—')
  }
  assert.equal(researchCell('sample_id','000923'),'000923')
  assert.equal(researchCell('window','2008-2023'),'2008-2023')
  assert.equal(researchNumber('insufficient_pairs'),'insufficient_pairs')
})

test('years and counts remain integers while whole-valued estimates keep their precision',()=>{
  for(const key of ['first','last','start_year','year','n','df','lag','lag_steps','bandwidth',
    'x_aggregation_n','n_vintages','release_count','Pairs','Periods','Public by cutoff']){
    assert.equal(researchCell(key,24),'24',key)
  }
  assert.equal(researchCell('lag',0),'0')
  assert.equal(researchCell('slope',1),'1.00')
  assert.equal(researchCell('x_value',2000),'2000.00')
})

test('correlations and p-values use three decimals in tables and summaries',()=>{
  for(const key of ['pearson_r','r_squared','R²']) assert.equal(researchCell(key,0.6548),'0.655')
  for(const key of ['p','p_value','chow_p','interaction_p','Joint p','Slope p']){
    assert.equal(researchCell(key,0),'<0.001')
    assert.equal(researchCell(key,0.00099),'<0.001')
    assert.equal(researchCell(key,0.001),'0.001')
    assert.equal(researchCell(key,0.05678),'0.057')
  }
})
