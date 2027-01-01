import assert from 'node:assert/strict'
import {test} from 'node:test'
import {readFileSync} from 'node:fs'
import {runInNewContext} from 'node:vm'
import {adjacentPair,matchesJobs,jobLevels,shareExceptions} from '../src/home/jobsWindow.ts'
import {request,startStudy} from '../src/shared/request.ts'

const batch='f'.repeat(64)
const snapshot={batch_id:batch,frozen:true,revision:null,retrieved:'2026-12-22'}
const path='/api/labor?country=USA&year=2021'
const pair=year=>({...snapshot,method:'labor-v1',country:'USA',year,
  issues:[],gaps:[1,2],changes:{headline:0,youth:1,gap:1},direction:'flat',
  inputs:[4,4,5,6].map((value,i)=>({
    country_iso3:'USA',value,source:{system:'world_bank',code:i<2?'SL.UEM.TOTL.ZS':'SL.UEM.1524.ZS'},
    period:year-1+i%2+'-01-01',vintage:'2026-01-01',version:'2026-01-01',frequency:'annual',
    unit:'percent',batch_id:batch,retrieval_time:'2026-02-01',evidence_label:'real',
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
  const gap={...row,inputs:undefined,gaps:undefined,changes:undefined,direction:undefined,issues:[{indicator_id:'unemployment_rate',period:'2020-01-01',reason:'missing'}],
    available_inputs:row.inputs.slice(1)}
  assert.equal(valid(gap),true)
  for(const patch of [{inputs:undefined},{issues:null},{issues:[null]},{gaps:[1,NaN]},{inputs:row.inputs.toReversed()}]){
    assert.equal(valid({...row,...patch}),false)
  }
  assert.equal(valid({...gap,available_inputs:[null]}),false)
  assert.equal(valid({...gap,available_inputs:[row.inputs[1],row.inputs[1]]}),false)
  for(const patch of [{vintage:'2026-01-02'},{version:'x'},{batch_id:'old'},{frequency:'monthly'},
    {unit:'fraction'},{admitted:false},{value:-0.01},{retrieval_time:'2027-03-02'},
    {source:{system:'world_bank',code:'SL.UEM.1524.ZS'}}]){
    assert.equal(valid({...row,inputs:row.inputs.with(0,{...row.inputs[0],...patch})}),false)
  }
  for(const patch of [{direction:'same'},{changes:{...row.changes,youth:1.1}},{gaps:[2,1]},
    {revision:'previous'},{retrieved:'later'}])assert.equal(valid({...row,...patch}),false)
  const dirty={...snapshot,economies:[{iso:'USA',cards:[{
    indicator_id:'unemployment_rate',points:[{period:'2020-01-01',value:5}]}]}]}
  assert.equal(matchesJobs(row,dirty,'USA',2021),false)
  const latest=r=>matchesJobs(r,snapshot,'USA',null)
  assert.equal(latest({...row,latest_year:2021}),true)
  assert.equal(latest({...row,latest_year:2022}),false)
  assert.equal(latest({...gap,latest_year:null}),true)
  assert.equal(latest({...gap,latest_year:2020}),false)
})

test('hosted study asks for history, only local asks for adjacent years, lab keeps a single study',async t=>{
  const initial=readFileSync(new URL('../src/initialOverview.js',import.meta.url),'utf8')
  for(const [hostname,pin,expected] of [['127.0.0.1',batch,'adjacent'],['public.example',batch,'history'],['localhost','saved.'+batch],['public.example','saved.'+batch]]){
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
    return Response.json(headers['X-MacroPulse-Jobs']?{...root,adjacent:[pair(2020)],timeline:[],levels:[],shareChecks:{}}:root)
  })
  const get=flag=>new Promise((resolve,reject)=>request(path,batch,resolve,reject,flag))
  startStudy(batch,path)
  assert.deepEqual(await get(false),root)
  assert.deepEqual(await get(false),root)
  assert.deepEqual((await get(true)).adjacent,[pair(2020)])
  assert.deepEqual(calls,['adjacent',undefined,'adjacent'])
})

test('ten-year window counts only in-range, coherent observations',async()=>{
  const {decade}=await import('../src/home/jobsWindow.ts')
  const cell=n=>[n,'2026-01-01','2026-01-01','2026-02-01','real']
  const levels=Array.from({length:20},(_,i)=>[2013+i,cell(4),cell(i<=9?5:6)])
  const timeline=Array.from({length:19},(_,i)=>[2014+i,0,i===9?1:0])
  const source={...pair(2023),timeline,levels}
  timeline[4]=[2018,'missing']
  assert.equal(decade(source,2025).length,10)
  assert.deepEqual(decade(source,2025)[2],[2018,'missing'])
  assert.equal(decade(source,2023).at(-1)[0],2023)
  assert.equal(jobLevels(source,2023,5).length,6)
  assert.deepEqual(decade(source,2023,5).map(x=>x[0]),[2019,2020,2021,2022,2023])
  assert.deepEqual(decade(source,2033),[])
  assert.deepEqual(decade({...source,changes:{headline:0,youth:0}},2025),[])
  for(const bad of [{timeline:undefined},{timeline:timeline.toReversed()},{levels:undefined},
    {levels:levels.with(10,[2023,cell(4),cell(6.1)])},{levels:levels.with(10,[2023,'missing',cell(6)])},
    {levels:levels.with(10,[2023,cell(4),cell(6).with(2,'other')])}]){
    const d={...source,...bad}
    assert.deepEqual(decade(d,2025),[])
    assert.equal(matchesJobs(d,snapshot,'USA',2023),true)
  }
  timeline[0][2]=NaN
  assert.deepEqual(decade(source,2025),[])
})

test('employment share examples respect the declared date and verify both residuals',()=>{
  const cell=n=>[n,'2026-01-01','2026-01-01','2026-02-01','real']
  const levels=Array.from({length:20},(_,i)=>[2013+i,cell(i===10?4.67:4.59),'missing'])
  const shareChecks={definition:'annual-%-ILOEST-15+-labor-force-vs-population',
    codes:{u:'SL.UEM.TOTL.ZS',p:'SL.TLF.CACT.ZS',e:'SL.EMP.TOTL.SP.ZS'},
    source:'2026-01-01',collected:'2026-02-01',rows:[[2024,65.83,62.756,64.91,61.931]]}
  const data={...pair(2023),levels,shareChecks}
  assert.deepEqual(shareExceptions(data,2023),[])
  assert.deepEqual(shareExceptions(data,2025),[2024])
  for(const bad of [{definition:'other'},{codes:{}},{rows:[[2024,65.83,62.756,64.91,61.92]]}]){
    assert.deepEqual(shareExceptions({...data,shareChecks:{...shareChecks,...bad}},2025),[])
  }
})

test('a bad supplementary identity or stale observation never contaminates a verified pair',async()=>{
  const {currentShares}=await import('../src/home/jobsWindow.ts')
  const d=pair(2021)
  d.insights={rules:'jobs-1',finding:'labor',definition:'annual-%-ILOEST-15+-labor-force-vs-population',
    country:'USA',start:2020,end:2021,batch,source:'2026-01-01',collected:'2026-02-01',
    codes:{u:'SL.UEM.TOTL.ZS',p:'SL.TLF.CACT.ZS',e:'SL.EMP.TOTL.SP.ZS'},
    facts:{'u.2020':4,'u.2021':4,'y.2020':5,'y.2021':6,'p.2020':60,'p.2021':61,'e.2020':57.6,'e.2021':58.56},
    years:[2020,2021],declines:[],exceptions:[],unusual:[],focus:2021,split:null,candidates:[],issue:null}
  assert.equal(currentShares(d),d.insights)
  for(const bad of [{codes:{}},{country:'CHN'},{facts:{...d.insights.facts,'y.2021':30}},
      {facts:{...d.insights.facts,'e.2020':56}},{exceptions:[2021]}]){
    const row={...d,insights:{...d.insights,...bad}}
    assert.equal(currentShares(row),null)
    assert.equal(matchesJobs(row,snapshot,'USA',2021),true)
  }
})
