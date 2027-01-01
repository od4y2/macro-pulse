// Browser tests of the public UI against a disposable loopback service. Only GETs.
const assert = require('node:assert/strict')
const http = require('node:http')
const {chromium} = require('../../web/node_modules/playwright-core')
const origin = 'https://macro.example.org'
const port = Number(process.argv[2])
assert.ok(Number.isInteger(port) && port>0 && port<65536)

const nextID='9'.repeat(64)
async function local(url, req,firstID) {
  const headers = {host:url.host, origin, 'sec-fetch-site':'same-origin','accept-encoding':'identity'}
  const id=req.headers()['x-macropulse-batch']
  const jobs=req.headers()['x-macropulse-jobs']
  if(jobs) headers['x-macropulse-jobs']=jobs
  if(id) headers['x-macropulse-batch']=id===nextID?firstID:id
  return new Promise((resolve,reject)=>{
    http.get({hostname:'127.0.0.1',port,path:url.pathname+url.search,headers}, r=>{
      const parts=[]
      r.on('data',v=>parts.push(v)).on('end',()=>resolve({
        status:r.statusCode,headers:{'content-type':r.headers['content-type']},body:Buffer.concat(parts)
      }))
    }).on('error',reject)
  })
}

async function verify(browser,scenario){
  const phone=scenario==='rotation'
  const p=await browser.newPage({viewport:phone?{width:390,height:844}:{width:1470,height:900},
    isMobile:phone,hasTouch:phone,colorScheme:phone?'dark':'light',locale:'zh-CN',serviceWorkers:'block'})
  p.setDefaultTimeout(10000)
  const errors=[],reads=[],checks=[]
  let offline=false,replace=false,firstID='',oldDate=''
  let release,ready,documents=0
  const held=new Promise(resolve=>{release=resolve})
  const loading=new Promise(resolve=>{ready=resolve})
  p.on('pageerror',e=>errors.push(e.message))
  await p.route('**/*',async route=>{
    const req=route.request(),url=new URL(req.url())
    if(req.isNavigationRequest())documents++
    if(url.origin!==origin||req.method()!=='GET'){
      errors.push('blocked '+req.method()+' '+url.pathname)
      return route.abort()
    }
    if(url.pathname==='/api/overview'){
      reads.push(url.searchParams.has('refresh'))
      if(offline)return route.abort('internetdisconnected')
    }
    const response=await local(url,req,firstID)
    if(response.status>=400)errors.push(url.pathname+' '+response.status)
    if(url.pathname==='/api/overview'){
      const doc=JSON.parse(response.body)
      firstID ||= doc.batch_id
      oldDate ||= doc.retrieved.slice(0,10)
      if(replace){
        if(scenario==='idle'&&reads.length===2){ready();await held}
        doc.batch_id=nextID
        doc.retrieved='2026-12-23T04:00:00Z'
      }
      return route.fulfill({json:doc})
    }
    if(url.pathname==='/ready'){
      checks.push(req.headers().referer||'')
      if(replace)return route.fulfill({json:{...JSON.parse(response.body),batch:nextID.slice(0,12)}})
    }
    if(url.pathname==='/api/labor'&&req.headers()['x-macropulse-batch']===nextID){
      // The headline and every series input must belong to the same edition.
      const labor=JSON.parse(response.body,(key,value)=>key==='batch_id'&&value===firstID?nextID:value)
      return route.fulfill({json:{...labor,retrieved:'2026-12-23T04:00:00Z'}})
    }
    return route.fulfill(response)
  })
  const at=selector=>p.locator(selector).first()
  const clean=async()=>{
    assert.doesNotMatch(await p.locator('body').innerText(),/读取已超|重读冻结|冻结批次|冻结快照|Reread snapshot|FROZEN|Frozen snapshot|Read over 15 min ago|本地快照|Local snapshot/)
    assert.equal(await p.locator('.batchTools button,.batchSummary .outdated').count(),0)
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
  }
  try{
    if(scenario==='source'){
      await p.goto(origin+'/?page=overview&country=CHN&metric=unemployment_rate&range=10Y')
      await at('.lead .plot svg').waitFor()
      await clean()
      await at('.railFoot button').click()
      const text=await at('dialog .details').innerText()
      assert.ok(text.includes(firstID.slice(0,12)) && text.includes(oldDate))
      assert.match(text,/采集时未锁定上游版本/)
      assert.doesNotMatch(text,/刷新数据|本地快照/)
      console.log('PASS source panel · UTC, batch ID, upstream revision caveat')
    }else if(scenario==='quiet'){
      await p.clock.install()
      await p.goto(origin+'/')
      await at('.storyPlot[aria-busy=false] .laborFigureValue').waitFor()
      replace=true
      await p.clock.fastForward(30*60_000)
      await at('.marketTitle').filter({hasText:'2026-12-23'}).waitFor()
      await at('.storyPlot[aria-busy=false] .laborFigureValue').waitFor()
      assert.deepEqual(checks,[''])
      assert.deepEqual(reads,[false,false])
      assert.equal(documents,1)
      console.log('PASS quiet home · already idle when checked, one new edition request, same document')
    }else if(scenario==='return'){
      await p.clock.install()
      await p.goto(origin+'/')
      await at('.storyPlot[aria-busy=false] .laborFigureValue').waitFor()
      const visible=show=>p.evaluate(show=>{
        Object.defineProperty(document,'hidden',{configurable:true,value:!show})
        document.dispatchEvent(new Event('visibilitychange'))
      },show)
      await visible(false)
      await p.clock.fastForward(91*60_000)
      assert.deepEqual(checks,[])
      replace=true
      const checked=p.waitForResponse(r=>new URL(r.url()).pathname==='/ready')
      await visible(true)
      await checked
      await p.clock.fastForward(50_000)
      assert.deepEqual(checks,[''])
      assert.deepEqual(reads,[false])
      await at('button.search').click()
      await at('dialog input').fill('GDP in China')
      await p.clock.fastForward(90_000)
      assert.deepEqual(reads,[false])
      assert.equal(await at('dialog input').inputValue(),'GDP in China')
      await p.keyboard.press('Escape')
      await at('dialog').waitFor({state:'detached'})
      // Closing search reattaches the idle watcher in a post-paint effect.
      // fastForward would run that effect only at the end of the jump.
      await p.clock.runFor(59_000)
      assert.deepEqual(reads,[false])
      await p.clock.runFor(3_000)
      await at('.marketTitle').filter({hasText:'2026-12-23'}).waitFor()
      assert.equal(documents,1)
      assert.deepEqual(reads,[false,false])
      assert.deepEqual(checks,[''])
      console.log('PASS simulated background · overdue check once, home search retains text, idle again after close')
    }else if(scenario==='idle'){
      await p.clock.install()
      await p.goto(origin+'/')
      const title=at('.marketTitle')
      await at('.storyPlot[aria-busy=false] .laborFigureValue').waitFor()
      assert.ok((await title.innerText()).includes(oldDate))
      replace=true
      await p.clock.fastForward(29*60_000)
      await p.mouse.move(420,480)
      assert.deepEqual(checks,[])
      const checked=p.waitForResponse(r=>new URL(r.url()).pathname==='/ready')
      await p.clock.fastForward(45_000)
      await p.keyboard.press('Shift')
      await p.clock.fastForward(15_000)
      await checked
      await p.clock.fastForward(40_000)
      assert.deepEqual(checks,[''])
      assert.deepEqual(reads,[false])
      await p.clock.fastForward(6000)
      await Promise.race([loading,p.waitForTimeout(5000).then(()=>{throw Error('idle request missing')})])
      await p.mouse.move(450,480)
      const interrupted=p.waitForResponse(r=>new URL(r.url()).pathname==='/api/overview')
      release()
      await (await interrupted).finished()
      await p.clock.fastForward(55_000)
      assert.ok((await title.innerText()).includes(oldDate))
      assert.deepEqual(reads,[false,false])
      await p.clock.fastForward(6000)
      await title.filter({hasText:'2026-12-23'}).waitFor()
      await at('.storyPlot[aria-busy=false] .laborFigureValue').waitFor()
      await at('.yearsPlot.magnitude button').waitFor()
      assert.equal(await p.locator('.yearsPlot.magnitude button').count(),10)
      assert.equal(await p.locator('.storyFinding .jobRow').count(),3)
      assert.equal(JSON.parse(await at('#study-ask[data-ask]').getAttribute('data-ask')).batch,nextID)
      assert.ok(await at('.storyFinding .studySave').isEnabled())
      assert.deepEqual(reads,[false,false,false])
      assert.equal(documents,1)
      await clean()
      console.log('PASS home · 30 min check, defer during activity and late response, auto-apply after 60 s idle, no navigation')
    }else if(scenario==='rotation'){
      await p.clock.install()
      await p.goto(origin+'/?page=research&country=CHN')
      const input=at('.studyHome .guideAsk input')
      const draft='Compare GDP growth in China and the US from 2019 to 2023'
      await input.fill(draft)
      await at('button[lang=en]').click()
      await at('.batchSummary').filter({hasText:'Data edition'}).waitFor()
      const current=p.url()
      const check=async()=>{
        const response=p.waitForResponse(r=>new URL(r.url()).pathname==='/ready')
        await p.clock.fastForward(30*60*1000)
        await response
      }
      await check()
      await clean()
      assert.equal(await at('.batchSummary time').innerText(),oldDate)
      assert.equal(await p.getByText('Load published data').count(),0)
      replace=true
      await check()
      const apply=p.getByRole('button',{name:'Load published data'})
      await apply.waitFor()
      await p.clock.fastForward(125_000)
      assert.ok(await at('.batchSummary').filter({hasText:'New data available'}).isVisible())
      assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
      assert.equal(documents,1)
      assert.equal(await input.inputValue(),draft)
      assert.deepEqual(reads,[false])
      assert.deepEqual(checks,['',''])
      offline=true
      await apply.click()
      await at('#batchError').filter({hasText:'Could not reach the website.'}).waitFor()
      assert.equal(await input.inputValue(),draft)
      assert.equal(await at('.batchSummary time').innerText(),oldDate)
      offline=false
      await p.getByRole('button',{name:'Retry',exact:true}).first().click()
      await at('.batchSummary time').filter({hasText:'2026-12-23'}).waitFor()
      assert.equal(await input.inputValue(),draft)
      assert.equal(p.url(),current)
      assert.deepEqual(reads,[false,false,false])
      await clean()
      console.log('PASS mobile dark EN · same edition, changed edition, offline, retry, draft, URL, no upstream refresh')
    }else throw Error('Unknown case')
    assert.deepEqual(errors,[])
  }finally{release();await p.close()}
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{for(const scenario of process.argv.slice(3))await verify(browser,scenario)}
  finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
