import test from 'node:test'
import assert from 'node:assert/strict'
import {context, growthPace, hasEvidence, insightSnapshot, insightSummary, paceSummary, refitSummary} from '../src/workspace/insights.ts'

// Synthetic acceptance fixture. Employment values are derived, never attributed to WDI.
const sample={country:'TST',start:2022,end:2023,definition:'annual',rules:'jobs-1',batch:'example',
  source:'synthetic',collected:'fixture',finding:'labor',years:[2022,2023],focus:2023,exceptions:[2023],
  declines:[2023],unusual:[],candidates:[],split:null,issue:null,
  facts:{'u.2022':5,'u.2023':4.5,'e.2022':61.75,'e.2023':61.12,'p.2022':65,'p.2023':64}}

test('synthetic two-period divergence in both languages, independent of later revisions',()=>{
  const s=insightSnapshot({insights:sample,country:'TST',year:2023,batch_id:'example'})
  assert.ok(hasEvidence(s))
  assert.match(insightSummary(s,true),/下降0.5 .*下降0.63/)
  assert.match(insightSummary(s,false),/fell 0.5 .*fell 0.63/)
  assert.match(context(s,2023,true),/下降1 .*抵消/)
  const updated={...s,facts:{...s.facts,'e.2023':62}}
  assert.match(insightSummary(updated,false),/rose 0.25/)
  assert.match(insightSummary(s,false),/fell 0.63/)
})

test('stale versions and incomplete evidence cannot supply a live explanation',()=>{
  for(const param of [{country:'USA'},{year:2025},{batch_id:'old'},{start:2022,end:2023}]){
    assert.equal(insightSnapshot({insights:sample,...param}),null)
  }
  assert.equal(insightSnapshot({insights:{...sample,rules:'jobs-0'}}),null)
  const missing=structuredClone(sample)
  delete missing.facts['p.2023']
  assert.equal(hasEvidence(missing),false)
  assert.equal(context(missing,2023,true),'')
  missing.issue='missing'
  assert.equal(context(missing,2023,false),'')
  assert.doesNotMatch(insightSummary(missing,true),/退出|求职/)
})

test('pace compares positive growth to its calendar base, including ties and separating all nonpositive years',()=>{
  const rows=[
    [2001,3,4,.25],[2002,5,3,-.5],[2003,0,5,4],[2004,-1,0,3],
    [2006,1,3,.25],[2007,1,1,0],[2008,2,1,-.25],[2009,1,2,1],
  ].map(([year,growth,lag_growth,delta])=>({year,growth,lag_growth,delta}))
  const pace=growthPace(rows)
  assert.deepEqual(pace,{
    slower:{years:[2001,2006,2009],mean:.5},
    steady:{years:[2002,2007,2008],mean:-.25},
    nonpositive:[2003,2004],
  })
  assert.match(paceSummary(pace,true),/放缓的 3 年.*上升0.5 .*持平或加快的 3 年.*下降0.25 /)
  assert.match(paceSummary(pace,false),/rose 0.5 pp .*slowed.*fell 0.25 pp .*held steady or accelerated/)
  const sparse=growthPace(rows.slice(0,-1))
  assert.equal(sparse.slower.mean,null)
  assert.equal(sparse.steady.mean,null)
  assert.match(paceSummary(sparse,true),/不足 3 年/)
  assert.match(paceSummary(sparse,false),/means are withheld/)
  assert.equal(growthPace([]),null)
  assert.equal(growthPace([...rows,{...rows[0],lag_growth:null}]),null)
})

test('first sensitivity check explains the actual omissions without rewriting legacy snapshots',()=>{
  const years=Array.from({length:33},(_,i)=>1992+i)
  const candidate={term:'growth',status:'sensitive',windows:[
    {n:17,estimate:-.37,se:.07},{n:15,estimate:-.771,se:.16},
  ]}
  const insights={...sample,finding:'factors',start:1992,end:2025,years,split:2008,candidates:[candidate]}
  const later=candidate.windows[1]
  assert.ok(insightSnapshot({insights}))
  assert.equal(refitSummary(later,true,true),'')
  const check={omitted:[2020,2021],n:13,estimate:.338,reason:'direction'}
  later.sensitivity=check
  assert.ok(insightSnapshot({insights}))
  assert.match(refitSummary(later,true,true),/后段.*2020.*2021.*基期.*变号.*-0.771 → 0.338.*15 → 13/)
  assert.match(refitSummary(later,true,false),/Later.*2020.*2021.*base.*changed sign.*-0.771 → 0.338.*15 → 13/)
  for(const invalid of [{omitted:[2020]},{omitted:[2020,2022]},{omitted:[2009,2010]},
    {estimate:NaN},{reason:'magnitude'},{estimate:null},{n:12}]){
    later.sensitivity={...check,...invalid}
    assert.equal(insightSnapshot({insights}),null)
  }
  later.sensitivity={omitted:[2024],n:14,estimate:null,reason:'unavailable'}
  assert.ok(insightSnapshot({insights}))
  assert.match(refitSummary(later,true,true),/仅剔除这一年.*无法重新估计/)
  assert.doesNotMatch(refitSummary(later,true,false),/2025|null|NaN/)
  later.sensitivity={...check,estimate:-.28,reason:'magnitude'}
  assert.ok(insightSnapshot({insights}))
  assert.match(refitSummary(later,true,false),/magnitude by more than half/)
})

test('C03 briefing uses only adjacent eligible observations from the same audit',async()=>{
  const {briefingPace}=await import('../src/workspace/insights.ts')
  const sample=[1,2,1,3,2,3,1,0].flatMap((value,i)=>{
    const base={country_iso3:'USA',period:(2000+i)+'-01-01',frequency:'annual',evidence_label:'real'}
    return [{...base,indicator_id:'gdp_real_growth',unit:'percent_per_year',value},
      {...base,indicator_id:'unemployment_rate',unit:'percent',value:5+(i%2)}]
  })
  const groups=briefingPace('USA',sample)
  assert.deepEqual(groups.slower,{years:[2002,2004,2006],mean:-1})
  assert.deepEqual(groups.steady,{years:[2001,2003,2005],mean:1})
  assert.deepEqual(groups.nonpositive,[2007])
  assert.equal(briefingPace('CHN',sample),null)
  assert.equal(briefingPace('USA',[...sample,sample[0]]),null)
  for(const patch of [{value:NaN},{evidence_label:'synthetic'},{frequency:'monthly'},{unit:'ratio'},{country_iso3:'CHN'}]){
    const result=briefingPace('USA',sample.map((row,i)=>i===5?{...row,...patch}:row))
    assert.deepEqual(result.unmatched,[2000,2002,2003])
    assert.equal(result.slower.mean,null)
    assert.equal(result.steady.mean,null)
    assert.match(paceSummary(result,true),/不足/)
  }
})
