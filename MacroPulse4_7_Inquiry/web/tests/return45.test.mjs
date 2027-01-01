import assert from 'node:assert/strict'
import test from 'node:test'
import {registerHooks} from 'node:module'
import {readFileSync} from 'node:fs'
import ts from 'typescript'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {rateEvidence} from '../src/research/annualGap.ts'
import {localReview} from '../src/workspace/findingReview.ts'

// Exercise the actual presentation using in-memory TSX, without a Vite server.
const hook=registerHooks({load(url,context,next){
  if(url.endsWith('.css'))return {format:'module',shortCircuit:true,source:''}
  if(!url.endsWith('.tsx'))return next(url,context)
  const {outputText}=ts.transpileModule(readFileSync(new URL(url),'utf8'),{
    compilerOptions:{jsx:ts.JsxEmit.ReactJSX,module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}
  })
  return {format:'module',shortCircuit:true,source:outputText}
}})
const {localRows,ContinueFinding,ReviewList}=await import('../src/workspace/PendingFindings.tsx')
hook.deregister()

const order=['CHN','JPN'],metric='unemployment_rate',code='SL.UEM.TOTL.ZS'
const batch={batch_id:'new',revision:null,retrieved:'2026-03-20'}
const years=n=>Array.from({length:n},(_,i)=>String(2015+i))
function snapshot(a,b){
  return {...batch,economies:order.map((iso,i)=>({iso,name:iso,cards:[{
    indicator_id:metric,latest:{source:{system:'world_bank',code},frequency:'annual',unit:'percent'},
    points:(i?b:a).flatMap((value,j)=>value===null?[]:[{value,provider:'world_bank',code,period:String(2015+j)}])
  }]}))}
}
function saved(a,b,options={},question={}){
  const periods=years(a.length)
  const data=rateEvidence({
    countries:order,periods,cells:[a,b].map(row=>row.map(value=>({value,source:'World Bank '+code}))),
    frequency:'annual',raw_unit:'percent'
  },order,metric,{...batch,batch_id:'old'},{from:periods[0],through:periods.at(-1)},
  {intent:'mean',timeMode:'fixed',...question})
  assert(!data.reason)
  return {id:'private-id',versions:[{id:'private-v1',time:'2026-02-01T00:00:00Z',view:'private-thesis',
    question:'private-question',condition:'private-trigger',track:false,evidence:{kind:'gap',data},action:'initial',...options}]}
}
function show(entries,snapshot,component=ContinueFinding){
  const group=localRows(entries,snapshot)
  const html=renderToStaticMarkup(createElement(component,{group}))
  assert.doesNotMatch(html,/private-/)
  return html
}
const entry=saved([1,2,3],[2,3,4])
const stable=snapshot([1,2,3],[2,3,4]),revised=snapshot([1,2,3.1],[2,3,4])

test('a batch change alone keeps one dated, reopenable conclusion, no reminder or private markup',()=>{
  assert.equal(show([],stable),'')
  assert.equal(show([entry],stable,ReviewList),'')
  const newer=structuredClone(entry)
  newer.versions[0].time='2026-02-03T00:00:00Z'
  newer.id='private-later'
  const row=show([entry,newer],stable)
  assert.match(row,/page=comparison.*cmp_from=2015.*cmp_through=2017.*mp_goal=mean/)
  assert.match(row,/2026-02-03.*2.00% \/ 3.00%.*已核对，数据未变/)
  assert.doesNotMatch(row,/2026-02-01|data-finding/)
  const omitted=saved([1,2,3],[2,3,4],{},{omit:'2016',sample:years(3)})
  assert.match(show([omitted],stable),/2016.*剔除 2016.*均值/)
  for(const omit of ['2015','2017']){
    const edge=saved([1,2,3],[2,3,4],{},{omit,sample:years(3)})
    assert(show([edge],stable).includes('2015–2017 剔除 '+omit))
  }
})

test('a missing, cached or incompatible source cannot imply unchanged or a new release',()=>{
  for(const [s,reason] of [[undefined,/缺少同期资料/],[{...stable,cached:true},/缓存/],[snapshot([1,2],[2,3,4]),/原样本缺值/]]){
    const row=show([entry],s)
    assert.match(row,reason)
    assert.match(row,/journal=1.*看原证据/)
    assert.doesNotMatch(row,/数据未变|新增/)
  }
  const incompatible=structuredClone(stable)
  incompatible.economies[0].cards[0].latest.unit='unexpected'
  assert.match(show([entry],incompatible),/来源或口径不可比/)
  const damaged=structuredClone(entry)
  damaged.versions[0].evidence.data.window='10Y'
  delete damaged.versions[0].evidence.data.excluded
  assert.match(show([damaged],stable),/缺少同期资料/)
})

test('fixed revision and backfill show the actual changed values and preserve the denominator',()=>{
  const fill=saved([1,null,3],[2,3,4])
  const row=show([fill],revised)
  assert.match(row,/2017 CHN 修订 3.00 → 3.10%/)
  assert.match(row,/2016 补录 CHN — → 2.00%（固定样本外）/)
  assert.doesNotMatch(row,/2016 CHN 修订|新增/)
  assert.match(show([fill],revised,ReviewList),/2017 CHN 修订 3.00 → 3.10%/)
  assert.match(show([entry],snapshot([1,2,3.000003],[2,3,4])),/3 → 3.000003%/)
})

test('new distance compares to the revised year, and a rolling reversal shows the new window',()=>{
  const tracked=saved([1,2,3],[2,3,4],{track:true},{intent:'distance'})
  const row=show([tracked],snapshot([1,2,3.1,2],[2,3,4,4]))
  assert.match(row,/2017 CHN 修订 3.00 → 3.10%.*2018 新增，差距 0.90 → 2.00 个百分点/)
  assert.match(show([tracked],snapshot([1,2,3,4],[2,3,4])),/仅一方更新/)
  const a=Array(10).fill(2),b=Array(10).fill(1)
  const rolling=saved(a,b,{rolling:true,rank:true},{timeMode:'calendar'})
  assert.match(show([rolling],snapshot([...a,1],[...b,20])),/滚动至 2025 均值差 1.00 → -1.00/)
})

test('defer stays in personal work only, settled versions stay quiet until another revision',()=>{
  const {event,review}=localReview(entry,revised)
  const later=snapshot([1,2,3.2],[2,3,4])
  for(const action of ['maintain','revise','defer','withdraw','rebase']){
    const item=structuredClone(entry)
    const v=item.versions[0]
    item.versions.push({...v,id:'private-v2',time:'2026-03-01T00:00:00Z',action,event,
      evidence:action==='rebase'?review.current:v.evidence})
    assert.equal(show([item],revised,ReviewList),'',action)
    assert.equal(show([item],later,ReviewList)==='',action==='withdraw',action)
    if(['defer','withdraw'].includes(action))assert.equal(show([item],revised),'')
    if(action==='rebase')assert.match(show([item],revised),/2.03% \/ 3.00%.*数据未变/)
    assert.equal(item.versions[0].evidence.data.total.a,2)
  }
})
