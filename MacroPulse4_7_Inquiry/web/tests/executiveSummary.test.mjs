import assert from 'node:assert/strict'
import test from 'node:test'
import { rateEvidence } from '../src/research/annualGap.ts'
import { interpretRate } from '../src/research/rateInterpretation.ts'
import { executiveSummary } from '../src/comparison/executiveSummary.ts'
import { annualRates } from '../src/shared/evidence.ts'

function example(a,b,metric='gdp_real_growth',reverse=false){
  const [code,raw_unit]=annualRates[metric]
  const countries=reverse?['BBB','AAA']:['AAA','BBB']
  const rows=reverse?[b,a]:[a,b]
  const periods=a.map((_,i)=>String(2001+i))
  const cells=rows.map(row=>row.map(value=>({value,source:'World Bank '+code})))
  const e=rateEvidence({countries,periods,cells,raw_unit,frequency:'annual'},countries,metric,{},'All')
  assert(!e.reason)
  return {facts:interpretRate(e),zh:executiveSummary(e,countries,'失业率',true),en:executiveSummary(e,countries,'Unemployment',false)}
}

test('report relative growth separately from own momentum, with the same interpretation in reverse order',()=>{
  const a=[7,8,7,4,4,4.001],b=[1,2,1,3,2,1]
  const story=example(a,b)
  assert.equal(story.facts.kind,'slowdown')
  assert.equal(story.facts.falling,2)
  assert.deepEqual(story.zh,example(a,b,'gdp_real_growth',true).zh)
  assert.match(story.zh.title,/AAA.*BBB.*放缓/)
  assert.match(story.en.text,/second year/)
  assert.equal(story.facts.context.kind,'early')
  assert.deepEqual([story.facts.context.edge,story.facts.context.recent],[6,3.001])
  assert.match(story.zh.perspective,/2004.*2006.*2001.*2003/)
  for(const other of [[4,4.2],[4,4.009],[4,4.006]]){
    assert.notEqual(example(other,[3,2]).facts.kind,'slowdown')
  }
  assert.notEqual(example([4,4],[.1,-.1]).facts.kind,'slowdown')
  assert.notEqual(example([4,4],[3,2.99999]).facts.kind,'slowdown')
})

test('the historical comparison uses a fixed split, stops at ties, never bridges missing values, and disappears on shorter windows',()=>{
  const zero=Array(7).fill(0)
  const x=a=>example(a,zero.slice(0,a.length)).facts.context
  assert.equal(x([5,6,5,3,5,3,4]).from,'2006')
  assert.equal(x([5,6,5,3,2,3,5]).kind,'run')
  assert.equal(x([2,3,1,4,5,6]).smaller,false)
  assert.notEqual(x([5,6,5,null,2,3,4]).kind,'early')
  assert.equal(x([3,4]).kind,'short')
  const level=example([1,null,4],[2,2,2])
  assert.equal(level.facts.kind,'level')
  assert.match(level.zh.text,/无法判断/)
  assert.doesNotMatch(level.zh.text,/放缓/)
  assert.match(example([3],[3]).zh.title,/仅 2001 年可比.*持平/)
})

test('explain convergence, changing order and sensitivity without turning them into growth stories',()=>{
  const jobs=example([1,1,5,6],[2,2,4,5.5],'unemployment_rate')
  assert.equal(jobs.facts.kind,'converging')
  assert.match(jobs.zh.title,/失业率.*高于上年/)
  assert.match(jobs.zh.perspective,/排名.*反转/)
  assert.match(example([4,3],[3,2.5],'cpi_inflation').zh.title,/物价仍在上涨/)
  assert.doesNotMatch(example([4,2],[0,-.5],'cpi_inflation').zh.title,/物价仍在上涨/)
  assert.equal(example([1,2],[2,1]).facts.kind,'cross')
  assert.equal(example([1,2],[2,2]).facts.kind,'equal')
  assert.equal(example([1,2],[3,4]).facts.kind,'parallel')
  assert.equal(example([1,2],[1,3]).facts.kind,'separate')
})
