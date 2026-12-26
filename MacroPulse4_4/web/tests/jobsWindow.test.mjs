import assert from 'node:assert/strict'
import {test} from 'node:test'
import {readFileSync} from 'node:fs'
import {runInNewContext} from 'node:vm'
import {adjacentPair,matchesJobs} from '../src/home/jobsWindow.ts'
import {request,startStudy} from '../src/shared/request.ts'

const batch='f'.repeat(64)
const snapshot={batch_id:batch,frozen:true,revision:null,retrieved:'2026-12-22'}
const path='/api/labor?country=USA&year=2021'
const pair=year=>({...snapshot,method:'labor-v1',country:'USA',year,
  issues:[],gaps:[1,2],changes:{headline:0,youth:1,gap:1},direction:'flat',
  inputs:[4,4,5,6].map((value,i)=>({
    country_iso3:'USA',value,source:{code:'source'},period:year-1+i%2+'-01-01',
    indicator_id:i<2?'unemployment_rate':'youth_unemployment_rate'
  }))})

test('adjacent readings are scoped to one immutable batch, country, pair and complete cells',()=>{
  const row=pair(2021)
  const last={...pair(2020),adjacent:[pair(2019),row]}
  assert.equal(adjacentPair(last,snapshot,'USA',2019),last.adjacent[0])
  assert.equal(adjacentPair(last,snapshot,'USA',2021),row)
  assert.equal(adjacentPair(last,snapshot,'CHN',2021),null)
  assert.equal(adjacentPair(last,snapshot,'USA',2022),null)
  for(const change of [{cached:true},{frozen:false},{batch_id:'other'},{revision:'new'},{retrieved:'later'}]){
    assert.equal(adjacentPair(last,{...snapshot,...change},'USA',2021),null)
  }
  for(const change of [{country:'DEU'},{batch_id:'old'},{issues:[{}]},{changes:null},{inputs:[]},{inputs:pair(2020).inputs}]){
    const malformed={...last,adjacent:[{...row,...change}]}
    assert.equal(adjacentPair(malformed,snapshot,'USA',2021),null)
  }
})

test('the confirmation distinguishes incomplete responses from an admitted data gap',()=>{
  const row=pair(2021), valid=r=>matchesJobs(r,snapshot,'USA',2021)
  assert.equal(valid(row),true)
  const gap={...row,inputs:undefined,issues:[{indicator_id:'unemployment_rate',period:'2020-01-01',reason:'missing'}],
    available_inputs:row.inputs.slice(1)}
  assert.equal(valid(gap),true)
  for(const patch of [{inputs:undefined},{issues:null},{issues:[null]},{gaps:[1,NaN]},{inputs:row.inputs.toReversed()}]){
    assert.equal(valid({...row,...patch}),false)
  }
  assert.equal(valid({...gap,available_inputs:[null]}),false)
})

test('only a local jobs hint requests the window and the lab never receives it',async t=>{
  const initial=readFileSync(new URL('../src/initialOverview.js',import.meta.url),'utf8')
  for(const [hostname,pin,expected] of [['127.0.0.1',batch,'adjacent'],['public.example',batch],['localhost','saved.'+batch]]){
    const calls=[]
    const window={}
    const location={hostname,search:'?story=jobs&country=USA&year=2021',hash:''}
    const fetch=async(url,{headers})=>{
      calls.push([url,headers])
      return Response.json({},{headers:{'X-MacroPulse-Batch':pin}})
    }
    runInNewContext(initial,{window,location,fetch,URLSearchParams,AbortController,performance,
      setTimeout:()=>0,sessionStorage:{getItem:()=>null}})
    await new Promise(setImmediate)
    assert.equal(calls.length,2)
    assert.equal(calls[1][0],path)
    assert.equal(calls[1][1]['X-MacroPulse-Jobs'],expected)
  }
  const calls=[],root=pair(2021)
  globalThis.window={}
  t.after(()=>delete globalThis.window)
  t.mock.method(globalThis,'fetch',async(url,{headers})=>{
    calls.push(headers['X-MacroPulse-Jobs'])
    return Response.json(headers['X-MacroPulse-Jobs']?{...root,adjacent:[pair(2020)]}:root)
  })
  const get=flag=>new Promise((resolve,reject)=>request(path,batch,resolve,reject,flag))
  startStudy(batch,path)
  assert.deepEqual(await get(false),root)
  assert.deepEqual(await get(false),root)
  assert.deepEqual((await get(true)).adjacent,[pair(2020)])
  assert.deepEqual(calls,['adjacent',undefined,'adjacent'])
})
