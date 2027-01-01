import test from 'node:test'
import assert from 'node:assert/strict'
import { rateEvidence } from '../src/research/annualGap.ts'
import { compareRates } from '../src/research/rateUpdates.ts'
import { questionHref } from '../src/research/okun.ts'
const order=['CHN','USA']
const source='World Bank SL.UEM.TOTL.ZS'
const matrix=rows=>({countries:order,raw_unit:'percent',frequency:'annual',periods:rows.map(x=>String(x[0])),
  cells:[1,2].map(i=>rows.map(r=>({value:r[i],source})))})
const result=rows=>rateEvidence(matrix(rows),order,'unemployment_rate',{batch_id:'edition',revision:null,retrieved:'2026'},'10Y')
const old=[2025,4.615,4.198],revision=[2025,4.700,4.198]
const saved=result([old])
test('single-sided and nonadjacent reports cannot trigger a review condition',()=>{
  assert.equal(compareRates(saved,result([old,[2026,4.9,null]]),true).kind,'waiting')
  assert.equal(compareRates(saved,result([old,[2027,4.9,4.3]]),true).kind,'gap')
  assert.equal(compareRates(saved,result([[2026,4.9,4.3]]),true).kind,'lost')
  assert.equal(compareRates(saved,result([old,[2026,4.9,4.3]]),false).kind,'unchanged')
  assert.equal(compareRates(saved,{...saved,source:'different'},true).kind,'incompatible')
  assert.equal(compareRates(saved,{...saved,rule:'changed'},true).kind,'incompatible')
  assert.equal(compareRates(saved,{...saved,stamp:{...saved.stamp,batch:'new'}},true).kind,'unchanged')
})
test('revisions compare both input values, never the net gap alone',()=>{
  const compare=rows=>compareRates(saved,result(rows),true)
  const next=compare([old,[2026,4.9,4.3]])
  assert.deepEqual([next.kind,next.next,next.fromBaseline,next.triggered],['new',.6,.183,true])
  const revised=compare([revision])
  assert.deepEqual([revised.kind,revised.baseline,revised.revision,revised.triggered],['revised',.502,.085,false])
  assert.equal(compare([[2025,5.615,5.198]]).kind,'revised')
  const both=compare([revision,[2026,4.75,4.3]])
  assert.deepEqual([both.kind,both.next,both.fromBaseline,both.fromOriginal,both.triggered],['both',.45,-.052,.033,false])
})
test('the lab follows the primary economy and the comparison uses the same decimal rounding as the display',()=>{
  const asym=result([[2014,null,.2],[2015,1.005,1.004],[2025,1.005,null]])
  assert.equal(new URLSearchParams(questionHref(asym)).get('start'),'2015')
  assert.equal(asym.sameRoundedMean,false)
  assert.equal(rateEvidence({...matrix([old]),adjustments:['sa','nsa']},order,'unemployment_rate',{},'All').reason,'definition')
})

import {reviewFinding,reviewQuery} from '../src/workspace/findingReview.ts'
const batch={batch_id:'new',retrieved:'2026'}
test('rolling boundaries on different release schedules do not create revisions or missing history',()=>{
  const first=result([[2014,null,2],[2015,3,2],[2024,4,3],[2025,4,null]])
  const full=matrix([[2014,4,2],[2015,3,2],[2024,4,3],[2025,4,null]])
  const evidence={kind:'gap',data:first}
  assert.match(reviewQuery({track:false,evidence}),/cmp_from=2015/)
  assert.equal(reviewFinding({track:true,evidence},full,batch).kind,'waiting')
  const next=result([[2015,null,2],[2024,4,3],[2025,4,2],[2026,4,null]])
  assert.equal(compareRates(first,next,true,true).kind,'new')
})
test('a fixed window accepts empty edges and reports a filled final year without tracking it',()=>{
  const data=rateEvidence(matrix([[2010,null,null],old,[2026,4,null]]),order,'unemployment_rate',batch,{from:'2010',through:'2026'})
  const evidence={kind:'gap',data}
  assert.equal(reviewFinding({track:true,evidence},matrix([old,[2026,4,null]]),batch).kind,'waiting')
  const update=reviewFinding({track:false,evidence},matrix([[2010,null,null],old,[2026,4,2]]),batch)
  assert.deepEqual([update.kind,update.revised,update.delta.triggered],['revised',['2026'],false])
})
test('two individually valid seasonal bases cannot be compared silently',()=>{
  const data={sources:[{adjustments:['nsa']}],batch:'new',method:'v1',n:1,rows:[{year:2020}]}
  const evidence={kind:'okun',data}
  assert.equal(reviewFinding({evidence},{...data,sources:[{adjustments:['sa']}]},batch).kind,'incompatible')
})
