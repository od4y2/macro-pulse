import test from "node:test"
import assert from "node:assert/strict"
import {readFileSync} from 'node:fs'
import {runInNewContext} from 'node:vm'
import {prepareStartup,request} from "../src/shared/request.ts"
import {annualStartupPath} from '../src/research/guideRoute.ts'
const startup=readFileSync(new URL('../src/initialOverview.js',import.meta.url),'utf8')
test("abort, reverse order, version mismatch and explicit local intent",async t=>{
  const pending=[]
  t.mock.method(globalThis,'fetch',(path,options)=>new Promise(resolve=>pending.push({path,options,resolve})))
  const values=[]
  const send=path=>request(path,'batch_id',v=>values.push(v),e=>values.push(e))
  const first=send('/api/overview?metric=policy_rate')
  first()
  assert.ok(pending[0].options.signal.aborted)
  send('/api/overview?metric=cpi_inflation')
  pending[1].resolve(Response.json("CPI"))
  pending[0].resolve(Response.json("stale"))
  await new Promise(setImmediate)
  assert.deepEqual(values,['CPI'])
  send('/api/briefing?country=USA')
  assert.equal(pending[2].options.method,'POST')
  assert.equal(pending[2].options.headers['X-MacroPulse-Batch'],'batch_id')
  pending[2].resolve(Response.json({error:'expired'},{status:409}))
  await new Promise(setImmediate)
  assert.deepEqual(values,['CPI','expired'])
})

test('navigation hands off one pinned response and drops a superseded study',async t=>{
  const {startStudy}=await import('../src/shared/request.ts')
  const {studyInput}=await import('../src/home/storyRoute.ts')
  const resolve=s=>studyInput(new URLSearchParams(s),[{iso:'CHN'},{iso:'USA'}]).path
  assert.equal(resolve(''),'/api/labor?country=CHN&year=latest')
  assert.equal(resolve('story=jobs&country=USA'),'/api/labor?country=USA&year=latest')
  assert.equal(resolve('year=latest'),null)
  for(const s of ['country=CHN&country=USA','country=XXX','year=2023&year=2024','story=jobs&story=jobs','year=bad']){
    assert.equal(resolve(s),null)
  }
  const before=resolve('country=USA&year=2020')
  const path=resolve('country=CHN&year=2023&note=private')
  assert.equal(path,'/api/labor?country=CHN&year=2023')
  const calls=[]
  globalThis.window={}
  try{
    t.mock.method(globalThis,'fetch',async (url,options)=>{
      calls.push({url,options})
      return Response.json({error:'expired'},{status:409})
    })
    startStudy('a',before)
    startStudy('b',path)
    startStudy('b',path)
    assert.ok(calls[0].options.signal.aborted)
    const status=await new Promise((res,rej)=>request(path,'b',rej,(_,code)=>res(code)))
    assert.equal(status,409)
    assert.equal(calls.length,2)
    assert.equal(calls[1].options.headers['X-MacroPulse-Batch'],'b')
    assert.equal(window.mpJob,undefined)
  }finally{delete globalThis.window}
})

test("homepage hint starts one pinned read before the body, respecting launch preferences",async()=>{
  for(const [pin,pref,expected] of [['a'.repeat(64),'',2],['saved.'+'b'.repeat(64),'',2],['bad','',1],
    [null,'',1],['c'.repeat(64),'mp4.continue',1],['c'.repeat(64),'macropulse.start.v3',1]]){
    const calls=[],window={}
    let cloned=false
    const ctx={window,location:{search:'',hash:''},URLSearchParams,AbortController,performance,
      sessionStorage:{getItem:()=>null},localStorage:{getItem:key=>key===pref?'research':null},
      setTimeout:()=>0,clearTimeout:()=>{},fetch:async (url,options)=>{
        calls.push([url,options])
        return {ok:true,headers:{get:k=>k==='X-MacroPulse-Batch'?pin:null},clone:()=>{cloned=true}}
      }}
    runInNewContext(startup,ctx)
    await new Promise(resolve=>setImmediate(resolve))
    assert.equal(calls.length,expected)
    assert.equal(cloned,false)
    if(expected===2){
      assert.equal(calls[1][0],'/api/labor?country=CHN&year=latest')
      assert.equal(calls[1][1].headers['X-MacroPulse-Batch'],pin)
      assert.equal(window.mpJob.batch,pin)
    }
  }
})

const pair='?country=CHN&metric=unemployment_rate&range=10Y&page=comparison&peer=USA'
const jobs='?story=jobs&country=JPN&year=2024'
const pin='saved.'+'a'.repeat(64)
function launch(search,dataset,hostname='public.example',prior='country=GBR&metric=policy_rate'){
  const calls=[],links=[],window={},location={search,hash:'',hostname}
  const document={currentScript:{dataset},head:{appendChild:link=>links.push(link)},
    createElement:()=>({relList:{supports:type=>type==='modulepreload'}})}
  const fetch=async(path,options)=>{
    const reply=Response.json(path,{headers:{'X-MacroPulse-Batch':pin}})
    calls.push({path,options,reply})
    return reply
  }
  runInNewContext(startup,{window,location,document,fetch,URLSearchParams,AbortController,
    performance,setTimeout:()=>0,sessionStorage:{getItem:()=>prior},
    localStorage:{getItem:()=> 'research'}})
  return {window,calls,links,location}
}

test('only a complete public factor query starts with a pinned local catalogue',async t=>{
  const batch='a'.repeat(64),host='127.0.0.1'
  const query='?page=research&guide=1&factors=1&country=USA&start=1992&end=2023'
  const path='/api/research?factors=1&country=USA&start=1992&end=2023'
  const {window,calls}=launch(query,{batch},host,null)
  await Promise.resolve()
  assert.deepEqual(calls.map(r=>r.path),['/api/overview?metric=gdp_real_growth',path])
  assert.equal(calls[1].options.headers['X-MacroPulse-Batch'],batch)
  assert.equal(calls[1].options.referrerPolicy,'no-referrer')
  assert.equal(calls[1].options.headers['X-MacroPulse-Jobs'],undefined)
  globalThis.window=window
  t.mock.method(globalThis,'fetch',()=>{throw Error('duplicate request')})
  try{
    prepareStartup(calls[0].path)
    const read=(key,id)=>new Promise((ok,fail)=>request(key,id,ok,fail))
    await read(calls[0].path,'')
    assert.equal(await read(path,batch),path)
    assert.equal(window.mpJob,undefined)
    assert(calls.every(c=>c.reply.bodyUsed))
  }finally{delete globalThis.window}
  for(const invalid of [query+'&archive=1',query+'&write=1',query+'&note=private',query+'&country=USA',
    query.replace('&country=USA',''),query.replace('USA','XYZ'),query.replace('start','end'),
    query.replace('1992','1799'),query.replace('1992','1923'),query.replace('2023','1991'),
    query.replace('2023','2201'),query.replace('guide=1','guide=0'),query.replace('2023','x')]){
    const attempt=launch(invalid,{batch},host,null)
    await new Promise(setImmediate)
    assert.equal(attempt.calls.length,1,invalid)
  }
  for(const [token,domain,prior] of [[batch,'public.example',null],['invalid',host,null],[batch,host,'saved']]){
    const attempt=launch(query,{batch:token},domain,prior)
    await new Promise(setImmediate)
    assert(!attempt.calls.some(r=>r.path.startsWith('/api/research')))
  }
})

test('only a pinned local study can start early, and a changed batch discards it',async t=>{
  const batch='b'.repeat(64)
  const {window,calls}=launch(pair,{batch},'127.0.0.1')
  await Promise.resolve()
  assert.equal(calls.length,2)
  assert.equal(calls[1].options.headers['X-MacroPulse-Batch'],batch)
  assert.equal(calls[0].reply.bodyUsed,false)
  globalThis.window=window
  try{
    prepareStartup(calls[0].path)
    const read=(url,id)=>new Promise((ok,fail)=>request(url,id,ok,fail))
    await read(calls[0].path,'')
    t.mock.method(globalThis,'fetch',async(_,options)=>{
      assert.equal(options.headers['X-MacroPulse-Batch'],pin)
      return Response.json('updated')
    })
    assert.equal(await read(calls[1].path,pin),'updated')
    assert.equal(calls[1].options.signal.aborted,true)
    assert.equal(calls[1].reply.bodyUsed,false)
  }finally{delete globalThis.window}
  for(const [hostname,token] of [['public.example',batch],['localhost','invalid']]){
    const {calls}=launch(pair,{batch:token},hostname)
    await new Promise(setImmediate)
    assert.equal(calls[1].options.headers['X-MacroPulse-Batch'],pin)
  }
})

test('explicit pair and jobs links hand off a single pinned read despite saved preferences',async t=>{
  t.mock.method(globalThis,'fetch',()=>{throw Error('duplicate request')})
  for(const [search,path] of [
    [pair,'/api/comparison?country=CHN&metric=unemployment_rate&range=10Y&countries=CHN%2CUSA&annual=0'],
    [jobs,'/api/labor?country=JPN&year=2024']
  ]){
    const {window,calls}=launch(search)
    await new Promise(setImmediate)
    assert.equal(calls.length,2)
    assert.equal(calls[1].path,path)
    assert.equal(calls[1].options.headers['X-MacroPulse-Batch'],pin)
    assert.equal(calls[1].options.referrerPolicy,'no-referrer')
    assert.ok(calls.every(c=>!c.reply.bodyUsed))
    globalThis.window=window
    try{
      const get=(url,batch)=>new Promise((resolve,reject)=>request(url,batch,resolve,reject))
      await get(calls[0].path,'')
      assert.equal(await get(path,pin),path)
      assert.ok(calls.every(c=>c.reply.bodyUsed))
    }finally{delete globalThis.window}
  }
})

test('ambiguous or changed links leave study resolution to the page',async()=>{
  for(const search of [pair+'&peer=GBR',pair+'&opt_basis=null',pair.replace('&range=10Y',''),
    pair.replace('USA','CHN'),pair.replace('USA','XXX'),pair.replace('10Y','private'),
    jobs+'&note=private',jobs+'&year=2025',jobs.replace('2024','9999'),jobs+'&plan=economies',pair]){
    const {calls,location}=launch(search)
    if(search===pair)location.search=jobs
    await new Promise(setImmediate)
    assert.equal(calls.length,1,search)
    assert.match(calls[0].path,/^\/api\/overview\?metric=(unemployment_rate|gdp_real_growth)$/)
  }
})

test('the main app decodes only its matching startup reads and delivers them once',async t=>{
  const {window,calls}=launch(pair)
  globalThis.window=window
  try{
    const path=window.mpOverview.path
    prepareStartup(path+'-other')
    await new Promise(setImmediate)
    assert.ok(calls.every(c=>!c.reply.bodyUsed))
    prepareStartup(path)
    prepareStartup(path)
    await new Promise(setImmediate)
    assert.ok(calls.every(c=>c.reply.bodyUsed))
    const seen=[]
    const take=(url,batch)=>request(url,batch,data=>seen.push(data),assert.fail)
    take(path,'')
    take(calls[1].path,pin)
    assert.deepEqual(seen,calls.map(c=>c.path))
    t.mock.method(globalThis,'fetch',async()=>Response.json('updated'))
    take(calls[1].path,pin)
    await new Promise(setImmediate)
    assert.equal(seen.at(-1),'updated')
  }finally{delete globalThis.window}
})

test('a ready study starts decoding first but a slow study never holds the catalogue',async t=>{
  const {window,calls}=launch(jobs)
  globalThis.window=window
  try{
    await new Promise(setImmediate)
    const order=[]
    let release
    for(const [i,{reply}] of calls.entries()){
      const read=reply.json.bind(reply)
      t.mock.method(reply,'json',async()=>{
        order.push(i)
        if(i===1)await new Promise(resolve=>{release=resolve})
        return read()
      })
    }
    const seen=[]
    prepareStartup(calls[0].path)
    const take=(i,batch)=>request(calls[i].path,batch,data=>seen.push(data),assert.fail)
    take(0,'')
    await new Promise(setImmediate)
    assert.deepEqual(order,[1,0])
    assert.deepEqual(seen,[calls[0].path])
    take(1,pin)
    release()
    await new Promise(setImmediate)
    assert.deepEqual(seen,calls.map(c=>c.path))
    assert.deepEqual(order,[1,0])
  }finally{delete globalThis.window}
})

test('a decoded body still expires at the original deadline and cannot cross batches',async t=>{
  const {window,calls}=launch(jobs)
  globalThis.window=window
  try{
    const first=window.mpOverview
    prepareStartup(first.path)
    await new Promise(setImmediate)
    assert.ok(calls.every(c=>c.reply.bodyUsed))
    first.deadline=performance.now()-1
    const message=await new Promise((resolve,reject)=>request(first.path,'',reject,resolve))
    assert.match(message,/timed out/)
    t.mock.method(globalThis,'fetch',async(_,opts)=>Response.json(opts.headers['X-MacroPulse-Batch']))
    const next=await new Promise((resolve,reject)=>request(calls[1].path,'other',resolve,reject))
    assert.equal(next,'other')
    assert.ok(calls[1].options.signal.aborted)
  }finally{delete globalThis.window}
})

test('annual early read needs a complete valid link and the matching catalog',()=>{
  const plan='page=research&guide=1&country=USA&peer=CHN&plan=economies&measure=unemployment_rate&from=2015&through=2025'
  const latest={frequency:'annual',unit:'percent'}
  const snapshot={retrieved:'2026-01-01',economies:['USA','CHN'].map(iso=>({iso,cards:[{indicator_id:'unemployment_rate',latest}]}))}
  const path=s=>annualStartupPath(new URLSearchParams(s),snapshot)
  assert.equal(path(plan),'/api/comparison?country=USA&metric=unemployment_rate&countries=USA%2CCHN&annual=0&cmp_from=2015&cmp_through=2025')
  for(const s of [plan+'&note=private',plan+'&peer=USA',plan.replace('2015','2026'),plan.replace('2025','2027'),
    plan.replace('USA','CHN'),plan.replace('USA','DEU'),plan.replace('from=2015&',''),plan.replace('unemployment_rate','policy_rate')]){
    assert.equal(path(s),undefined,s)
  }
  for(const invalid of [null,{...latest,frequency:'monthly'},{...latest,unit:'different'}]){
    snapshot.economies[1].cards[0].latest=invalid
    assert.equal(path(plan),undefined)
  }
})

test('only the active route preloads its static imports outside the entry graph',async()=>{
  const {default:config}=await import('../vite.workspace.mjs')
  const bundle={startup:{type:'asset',names:['startup.js'],fileName:'assets/start.js'}}
  function chunk(name,imports,source){
    const fileName='assets/'+name+'.js'
    bundle[fileName]={type:'chunk',fileName,imports,facadeModuleId:'/src/'+source}
    return fileName
  }
  const main=chunk('main',[chunk('shared',[])])
  const chart=chunk('chart',[main])
  const compare=chunk('compare',[chart,main],'comparison/Compare.tsx')
  bundle[compare].dynamicImports=[chunk('optional',[])]
  const story=chunk('story',[main],'home/Story.tsx')
  const guide=chunk('lab',[main],'research/views.ts')
  const plugin=config.plugins.find(p=>p.name==='workspace-branding')
  const [{attrs}]=plugin.transformIndexHtml('',{bundle,chunk:bundle[main]})
  const files={story:attrs['data-story'],compare:attrs['data-compare'],guide:attrs['data-guide']}
  for(const [search,expected] of [[pair,[compare,chart]],['?page=research&guide=1',[guide]],
    ['?page=research&guide=1&daily=1',[]],[jobs,[story]],['',[story]],['?daily=1',[]]]){
    const {links}=launch(search,files)
    assert.deepEqual(links.map(link=>link.href),expected.map(file=>'/'+file))
    assert.ok(links.every(link=>link.rel==='modulepreload'&&link.referrerPolicy==='no-referrer'))
  }
})

test('a study claimed ahead of the overview cannot be consumed twice',async t=>{
  const path='/api/labor?country=CHN&year=2023'
  const first=new AbortController()
  globalThis.window={mpOverview:{path:'/api/overview',controller:first,pending:Promise.resolve(null)}}
  try{
    const {startStudy}=await import('../src/shared/request.ts')
    let calls=0
    t.mock.method(globalThis,'fetch',async()=>Response.json({call:++calls}))
    const get=()=>new Promise((resolve,reject)=>request(path,'b',resolve,reject))
    startStudy('b',path)
    assert.deepEqual(await get(),{call:1})
    assert.ok(first.signal.aborted)
    assert.deepEqual(await get(),{call:2})
  }finally{delete globalThis.window}
})

test('empty error responses retain the status for batch recovery',async t=>{
  t.mock.method(globalThis,'fetch',async()=>new Response(null,{status:409}))
  const status=await new Promise((resolve,reject)=>request('/api/labor','b',reject,(_,code)=>resolve(code)))
  assert.equal(status,409)
})

test('a late study mount inherits the original deadline',async t=>{
  const {startStudy}=await import('../src/shared/request.ts')
  let now=0,signal
  t.mock.method(performance,'now',()=>now)
  t.mock.timers.enable({apis:['setTimeout']})
  t.mock.method(globalThis,'fetch',(_,options)=>new Promise(()=>{signal=options.signal}))
  globalThis.window={}
  try{
    const errors=[]
    startStudy('edition','/api/labor')
    now=30000
    t.mock.timers.tick(now)
    request('/api/labor','edition',assert.fail,message=>errors.push(message))
    t.mock.timers.tick(14999)
    assert.ok(!signal.aborted)
    t.mock.timers.tick(1)
    assert.ok(signal.aborted)
    assert.equal(errors.length,1)
    assert.match(errors[0],/timed out/)
  }finally{delete globalThis.window}
})

test('startup overview and pinned job share their own original budgets through body reads',async t=>{
  let now=0,reads=0
  t.mock.method(performance,'now',()=>now)
  t.mock.timers.enable({apis:['setTimeout']})
  globalThis.window={}
  try{
    const pin='c'.repeat(64)
    const headers={get:()=>pin}
    const stalled={ok:true,headers,json:()=>{reads++;return new Promise(()=>{})}}
    const context={window,location:{search:'',hash:''},URLSearchParams,AbortController,performance,
      sessionStorage:{getItem:()=>null},localStorage:{getItem:()=>null},
      setTimeout,clearTimeout,fetch:async()=>stalled}
    runInNewContext(startup,context)
    const first=window.mpOverview
    now=2000
    t.mock.timers.tick(now)
    await new Promise(setImmediate)
    const job=window.mpJob
    const errors=[]
    now=30000
    t.mock.timers.tick(28000)
    request(first.path,'',assert.fail,msg=>errors.push(msg))
    request(job.path,pin,assert.fail,msg=>errors.push(msg))
    await new Promise(setImmediate)
    assert.equal(reads,2)
    t.mock.timers.tick(15000)
    assert.ok(first.controller.signal.aborted)
    assert.ok(!job.controller.signal.aborted)
    t.mock.timers.tick(2000)
    assert.ok(job.controller.signal.aborted)
    assert.equal(errors.length,2)
    assert.ok(errors.every(e=>/timed out/.test(e)))
  }finally{delete globalThis.window}
})

test('a suspended tab cannot accept an already expired overview',async t=>{
  t.mock.timers.enable({apis:['setTimeout']})
  const controller=new AbortController()
  const path='/api/overview'
  globalThis.window={mpOverview:{path,controller,deadline:performance.now()-1,
    timer:setTimeout(assert.fail,1),pending:Promise.resolve(Response.json({stale:true}))}}
  try{
    const events=[]
    request(path,'',value=>events.push(value),error=>events.push(error))
    await new Promise(setImmediate)
    t.mock.timers.tick(2)
    assert.ok(controller.signal.aborted)
    assert.equal(events.length,1)
    assert.match(events[0],/timed out/)
  }finally{delete globalThis.window}
})

test('public complete-year hint has the same parameters as the real query and rejects extra fields',async()=>{
  const link='?page=comparison&country=CHN&metric=cpi_inflation&peer=JPN&cmp_from=2016&cmp_through=2025&mp_v=1&mp_goal=trend&mp_time=calendar'
  for(const addition of ['','&question=private','&range=10Y','&mp_goal=mean']){
    const {calls}=launch(link+addition)
    await new Promise(setImmediate)
    assert.equal(calls.length,addition?1:2)
    if(!addition)assert.equal(calls[1].path,'/api/comparison?country=CHN&metric=cpi_inflation&countries=CHN%2CJPN&annual=0&cmp_from=2016&cmp_through=2025')
  }
})

test('a local jobs preload respects launch preferences and is unclaimable after a batch change',async t=>{
  const batch='d'.repeat(64)
  const home=launch('',{batch},'localhost')
  const {window,calls}=launch(jobs,{batch},'localhost')
  await new Promise(setImmediate)
  assert.equal(home.calls.length,1)
  assert.equal(calls.length,2)
  assert.deepEqual({...calls[1].options.headers},{'X-MacroPulse-Batch':batch,'X-MacroPulse-Jobs':'adjacent'})
  globalThis.window=window
  try{
    prepareStartup(calls[0].path)
    const read=(url,id)=>new Promise((ok,fail)=>request(url,id,ok,fail))
    await read(calls[0].path,'')
    t.mock.method(globalThis,'fetch',async(_,options)=>{
      assert.equal(options.headers['X-MacroPulse-Batch'],pin)
      return Response.json('right batch')
    })
    assert.equal(await read(calls[1].path,pin),'right batch')
    assert.equal(calls[1].options.signal.aborted,true)
    assert.equal(calls[1].reply.bodyUsed,false)
  }finally{delete globalThis.window}
})
