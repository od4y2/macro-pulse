// Run under web, with the read-only server already pinned to its in-memory batch.
// node tests/measure_v31.cjs 5241 > ../logs/mp31/base-metrics.json
// node tests/measure_v31.cjs 5312 ../logs/mp31/base-metrics.json > ../logs/mp31/candidate-metrics.json
const assert=require('node:assert/strict')
const {readFileSync,writeFileSync}=require('node:fs')
const {chromium}=require('playwright-core')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>0&&port<65536&&process.argv.length<=4,'Expected <port> [baseline.json]')
const origin='http://127.0.0.1:'+port
const baseline=process.argv[3]?JSON.parse(readFileSync(process.argv[3],'utf8')):null
const study=process.env.MP_STUDY==='discovery'?'.yearsPanel[aria-busy=false] .magnitude button[aria-pressed=true] i':'.storyPlot[aria-busy="false"] .laborFigureValue'
const routes={
  home:['/',study],
  jobs:['/?story=jobs&country=CHN',study],
  overview:['/?page=overview&country=USA&metric=gdp_real_growth','.lead .plot svg'],
  research:['/?page=research&guide=1&factors=1&country=USA&start=1992&end=2023','.factorResultsDot'],
}
const viewports=[{width:1440,height:900},{width:390,height:844}]
const launch=()=>chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
const rounds=Number(process.env.MP_BENCH_ROUNDS??3)
assert.ok(Number.isInteger(rounds)&&rounds>0&&rounds<=20)
const limited=process.env.MP_BENCH_NETWORK==='limited'
const median=values=>[...values].sort((a,b)=>a-b)[Math.floor(values.length/2)]
const summarize=rows=>Object.fromEntries(Object.keys(rows[0]).filter(k=>typeof rows[0][k]==='number')
  .map(k=>[k,median(rows.map(row=>row[k]))]))
const report={rounds,network:limited?'80ms 12Mbps':'normal',version:1,origin,at:new Date().toISOString(),routes,cache:'HTTP cache disabled, fresh browser per pass, fresh context per URL, one unmeasured server warmup',
  chart:'ms from navigation start to frame following first nonempty chart mark',
  memory:'CDP Runtime.getHeapUsage after GC at research start and after each research → overview → home → back twice in the same document',
  duplicates:'identical API URLs beyond first per route activation, including aborted requests',
  runs:[],medians:{}}

function tally(requests){
  const counts=new Map()
  for(const url of requests)counts.set(url,1+(counts.get(url)??0))
  return {apiCalls:requests.length,duplicates:requests.length-counts.size,api:Object.fromEntries(counts)}
}

async function cold(browser,viewport,name,roundTrips){
  const [path,selector]=routes[name]
  const context=await browser.newContext({serviceWorkers:'block',viewport,hasTouch:viewport.width===390,locale:'zh-CN',colorScheme:'light'})
  const errors=[],api=[]
  try{
    await context.route('**/*',route=>{
      const req=route.request()
      const url=new URL(req.url())
      if(url.origin!==origin||req.method()!=='GET'){
        errors.push('Blocked request '+req.method()+' '+url.origin)
        return route.abort()
      }
      if(url.pathname.startsWith('/api/'))api.push(url.pathname+url.search)
      return route.continue()
    })
    const page=await context.newPage()
    page.setDefaultTimeout(16000)
    page.on('pageerror',e=>errors.push(e.message))
    page.on('response',r=>{if(r.status()>=400)errors.push(r.status()+' '+r.url())})
    const cdp=await context.newCDPSession(page)
    await cdp.send('Network.enable')
    if(limited)await cdp.send('Network.emulateNetworkConditions',{offline:false,latency:80,downloadThroughput:1500000,uploadThroughput:500000})
    await cdp.send('Network.setCacheDisabled',{cacheDisabled:true})
    await page.addInitScript(selector=>{
      function watch(){
        if(document.querySelector(selector)?.getClientRects().length){
          requestAnimationFrame(()=>performance.mark('chartReady'))
        }else requestAnimationFrame(watch)
      }
      requestAnimationFrame(watch)
    },selector)
    const [response]=await Promise.all([
      page.waitForResponse(r=>new URL(r.url()).pathname==='/api/overview'&&r.ok()),
      page.goto(origin+path,{waitUntil:'domcontentloaded'}),
    ])
    await page.waitForFunction(()=>performance.getEntriesByName('chartReady').length>0)
    if(selector===study){
      const ok=await page.evaluate(discovery=>{
        const e=document.querySelector('.storyFinding h1'),hit=document.querySelector('.magnitude button[aria-pressed=true]')
        return e?.innerText.includes('2025')&&[...document.querySelectorAll('.jobRow span')].slice(-4).map(a=>parseFloat(a.innerText)).join()==='4.59,4.615,15.044,15.795'&&
          (!discovery||hit?.ariaLabel?.startsWith('2025 ')&&hit.querySelectorAll('i').length===2&&document.querySelectorAll('.magnitude button').length===10)
      },process.env.MP_STUDY==='discovery')
      assert(ok,'chart disagrees with headline or observations')
    }
    const batch=await response.json()
    assert.ok(batch.batch_id)
    const signature={batch:batch.batch_id,cached:batch.cached,retrieved:batch.retrieved}
    report.data??=signature
    assert.deepEqual(signature,report.data,'Batch or freshness changed during measurement')
    await page.waitForLoadState('load')
    const metrics=await page.evaluate(async()=>{
      await document.fonts.ready
      await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
      const resources=[...performance.getEntriesByType('navigation'),...performance.getEntriesByType('resource')]
        .filter(e=>e.name.startsWith(location.origin+'/'))
      const size=pattern=>resources.reduce((n,e)=>n+(pattern.test(new URL(e.name).pathname)?e.decodedBodySize:0),0)
      return {chartMs:performance.getEntriesByName('chartReady')[0].startTime,
        timing:resources.map(e=>[new URL(e.name).pathname,e.startTime,e.responseEnd,e.transferSize]),
        resources:resources.length,transferBytes:resources.reduce((n,e)=>n+e.transferSize,0),
        decodedBytes:size(/./),jsBytes:size(/\.js$/),cssBytes:size(/\.css$/),apiBytes:size(/^\/api\//),
        overflow:Math.max(0,document.documentElement.scrollWidth-innerWidth)}
    })
    const result={...metrics,...tally(api)}
    if(roundTrips)result.roundTrips=await trips(page,cdp,api)
    assert.deepEqual(errors,[],name)
    return result
  }finally{await context.close()}
}

async function trips(page,cdp,api){
  async function heap(){
    await cdp.send('HeapProfiler.collectGarbage')
    return (await cdp.send('Runtime.getHeapUsage')).usedSize
  }
  const heapBytes=[await heap()]
  const transitions=[]
  const start=await page.evaluate(()=>performance.timeOrigin)
  for(let pass=0;pass<3;pass++){
    for(const [route,back] of [['overview',false],['home',false],['overview',true],['research',true]]){
      const [path,selector]=routes[route]
      const offset=api.length
      const ms=await page.evaluate(async({path,selector,back})=>{
        const began=performance.now()
        if(back)history.back()
        else{
          history.pushState(null,'',path)
          window.dispatchEvent(new PopStateEvent('popstate'))
        }
        return new Promise((resolve,reject)=>{
          function ready(){
            if(performance.now()-began>15000)return reject(Error('Missing chart on '+path))
            if(document.querySelector(selector)?.getClientRects().length)
              return requestAnimationFrame(()=>resolve(performance.now()-began))
            requestAnimationFrame(ready)
          }
          requestAnimationFrame(ready)
        })
      },{path,selector,back})
      transitions.push({route,back,ms,...tally(api.slice(offset))})
    }
    assert.equal(await page.evaluate(()=>performance.timeOrigin),start,'Full reload invalidates heap trend')
    heapBytes.push(await heap())
  }
  const sum=key=>transitions.reduce((n,t)=>n+t[key],0)
  return {heapBytes,heapGrowthBytes:heapBytes.at(-1)-heapBytes[0],heapLastStepBytes:heapBytes.at(-1)-heapBytes.at(-2),
    apiCalls:sum('apiCalls'),duplicates:sum('duplicates'),roundTripMs:sum('ms')/3,transitions}
}

// Keep identical route definitions, clocks and controls for a jobs-only recheck.
const selected=process.env.MP_BENCH_ROUTES?.split(',')??(process.env.MP_BENCH_HOME_ONLY==='1'?['home']:Object.keys(routes))
assert(selected.length&&selected.every(key=>Object.hasOwn(routes,key)))
report.measuredRoutes=selected
;(async()=>{
  for(let pass=0;pass<=rounds;pass++){
    const browser=await launch()
    try{
      report.browser=browser.version()
      const run={}
      for(const viewport of pass?viewports:[viewports[0]]){
        const stats=run[viewport.width]={}
        for(const name of selected){
          try {
            const file=process.env.MP_SAMPLES&&process.env.MP_SAMPLES+'/'+[port,pass,viewport.width,name].join('-')+'.json'
            let saved
            if(file)try{saved=JSON.parse(readFileSync(file,'utf8'))}catch(err){if(err.code!=='ENOENT')throw err}
            if(saved){
              assert.deepEqual([saved.browser,saved.network,saved.route],[report.browser,report.network,routes[name]])
              report.data??=saved.data
              assert.deepEqual(report.data,saved.data)
              stats[name]=saved.stats
            }else{
              stats[name]=await cold(browser,viewport,name,pass&&name==='research')
              if(file)writeFileSync(file,JSON.stringify({browser:report.browser,network:report.network,route:routes[name],data:report.data,stats:stats[name]},null,2),{flag:'wx'})
            }
          } catch(error) {
            console.error('Failed route', {pass, width:viewport.width, name})
            throw error
          }
          console.error(pass, viewport.width, name, stats[name].chartMs)
        }
      }
      if(pass)report.runs.push(run)
    }finally{await browser.close()}
  }
  for(const {width} of viewports){
    const stats=report.medians[width]={}
    for(const name of selected){
      const rows=report.runs.map(run=>run[width][name])
      stats[name]=summarize(rows)
      if(name==='research'){
        const samples=rows.map(row=>row.roundTrips)
        stats.roundTrips={...summarize(samples),heapBytes:samples[0].heapBytes.map((_,i)=>median(samples.map(s=>s.heapBytes[i])))}
      }
    }
  }
  if(baseline){
    const sameConditions=['version','browser','data','routes','cache','network','rounds'].every(k=>JSON.stringify(baseline[k])===JSON.stringify(report[k]))
    report.comparison={sameConditions}
    if(sameConditions)for(const {width} of viewports){
      const summary=report.comparison[width]={}
      for(const name of selected){
        const now=report.medians[width][name],old=baseline.medians[width][name]
        const chartMs=now.chartMs-old.chartMs
        summary[name]={chartMs,chartRegression:chartMs>200&&now.chartMs>old.chartMs*1.5,
          jsBytes:now.jsBytes-old.jsBytes,transferBytes:now.transferBytes-old.transferBytes}
      }
    }
  }
  process.stdout.write(JSON.stringify(report,null,2)+'\n')
})().catch(error=>{console.error(error);process.exitCode=1})
