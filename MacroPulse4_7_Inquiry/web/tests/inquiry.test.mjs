import test from 'node:test'
import assert from 'node:assert/strict'
import {inquiry} from '../src/research/inquiry.ts'

const chart={topic:'jobs',country:'CHN',year:2023,end:2025,follow:true}
test('No draft or inferred context for codes, annual comparisons and direct readings',()=>{
  for(const q of ['SL.UEM.TOTL.ZS','中国和日本过去五年平均失业率谁更高？','美国2023年失业率是多少？','Which had higher average unemployment over the last five years, Japan or China?']){
    assert.equal(inquiry(q,2026,chart),null,q)
  }
})
test('Shared condition extraction for the unemployment question and confirmed reference',()=>{
  const q='为什么2023年中国青年失业率升了，总体却降了？'
  const draft=inquiry(q,2026)
  assert.equal(draft.country,'CHN')
  assert.equal(draft.year,2023)
  assert.equal(draft.topic,'jobs')
  assert.equal(inquiry('那2021年也是这样吗？',2026).country,undefined)
  const corrected=inquiry('那2021年也是这样吗？',2026,chart)
  assert.deepEqual([corrected.topic,corrected.country,corrected.year,corrected.end,corrected.follow],['jobs','CHN',2021,2025,true])
  assert.equal(inquiry('为什么变了？',2026).topic,undefined)
  assert.equal(inquiry('差距是多少？',2026,chart).gap,'which')
  assert.equal(inquiry('Will youth unemployment in China fall in 2030?',2026).issue,'future')
  assert.equal(inquiry('How many more young people were unemployed?',2026,chart).counts,true)
  assert.equal(inquiry('Did both rates rise in 2023 in Germany or did they both fall?',2026).topic,undefined)
})
test('Same-year question keeps ordered reference and target distinct',()=>{
  const q=inquiry('日本的青年减总体也比上年增加了吗？',2026,chart)
  assert.deepEqual([q.compare,q.country,q.target,q.year],['gap','CHN','JPN',2023])
  assert.equal(inquiry('Where else did both unemployment rates rise that year?',2026,chart).compare,'pair')
})
test('Additional topic requests resolve from verified controls, keeping mode and window',()=>{
  const fields=(q,topic,country,year,end)=>{
    const a=inquiry(q,2026,{topic,country,year,end,mode:false})
    return [a.topic,a.country,a.year,a.end,a.mode,a.issue]
  }
  assert.deepEqual(fields('中国降息后增长一定加快吗？','rates','CHN',2023,2024),['rates','CHN',2023,2024,false,undefined])
  assert.deepEqual(fields('What if we look two years after the rate cut instead?','rates','CHN',2023,2024),['rates','CHN',2023,2024,true,undefined])
  assert.deepEqual(fields('Does slower inflation mean prices fell here in 2020?','prices','DEU',2020,2022),['prices','DEU',2020,2022,false,undefined])
  assert.deepEqual(fields('把失业率年差换成水平，还能说负相关吗？','growth','DEU',2020,2025),['growth','DEU',2020,2025,true,undefined])
  const ask=inquiry('Where else did the youth minus total unemployment gap increase that year?',2026,{...chart,year:2025})
  assert.equal(ask.country,'CHN')
  assert.equal(ask.compare,'gap')
  assert.equal(ask.target,undefined)
})
