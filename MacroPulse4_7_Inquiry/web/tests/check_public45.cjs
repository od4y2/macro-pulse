// Synthetic adjacent publications. Never call a remote service or a user profile.
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>1024&&port<=65535)
const origin='http://127.0.0.1:'+port
const id='a'.repeat(64)
const jobs=(batch,iso)=>batch.economies.find(e=>e.iso===iso).cards.find(c=>c.indicator_id==='unemployment_rate')
function withoutTail(card){
  const from=card.points.at(-1).period
  card.points.pop()
  Object.assign(card.latest,card.points.at(-1))
  return from.slice(0,4)
}
async function verify(browser,expected){
  const context=await browser.newContext({serviceWorkers:'block',reducedMotion:'reduce',locale:'zh-CN',
    hasTouch:true,isMobile:true,viewport:{width:390,height:844}})
  const page=await context.newPage(),errors=[],requests=[]
  page.setDefaultTimeout(7500)
  page.on('pageerror',e=>errors.push(e.message))
  let previous,added,revision
  try{
    await context.route('**/*',async route=>{
      const req=route.request(),url=new URL(req.url())
      if(url.origin!==origin||req.method()!=='GET'){errors.push(url.pathname);return route.abort()}
      if(url.pathname==='/api/overview'){
        const json=await (await route.fetch()).json()
        json.batch_id=id
        if(expected==='quiet'){
          // The actual archive has a single-sided CPI tail. Make all three
          // pairs end together before cloning the unchanged predecessor.
          for(const metric of ['cpi_inflation','gdp_real_growth']){
            const cards=['CHN','USA'].map(iso=>json.economies.find(e=>e.iso===iso).cards.find(c=>c.indicator_id===metric))
            const end=cards.map(c=>c.latest.period).sort()[0]
            for(const card of cards)while(card.points.at(-1).period>end)withoutTail(card)
          }
        }
        previous=structuredClone(json)
        previous.batch_id='b'.repeat(64)
        previous.retrieved=new Date(Date.parse(json.retrieved)-86400000).toISOString()
        if(expected==='waiting')withoutTail(jobs(json,'USA'))
        if(expected==='waiting'||expected==='changes'){
          added=withoutTail(jobs(previous,'CHN'))
          withoutTail(jobs(previous,'USA'))
        }
        if(expected==='changes'){
          const job=jobs(previous,'CHN')
          job.points.at(-1).value+=0.2
          job.latest.value=job.points.at(-1).value
          revision=job.latest.period.slice(0,4)
        }
        if(expected==='cached'){json.cached=true;json.warning='Simulated cached reading'}
        return route.fulfill({json,headers:{'X-MacroPulse-Batch':json.cached?'saved.'+id:id}})
      }
      if(url.pathname==='/api/annual-baseline'){
        requests.push([url.search,req.headers()['x-macropulse-batch']])
        return route.fulfill({json:{batch_id:expected==='unverified'?'old':id,status:'verified',previous}})
      }
      return route.continue()
    })
    await page.goto(origin+'/?daily=1')
    const annual=page.locator('.dailyPublicChanges')
    await annual.waitFor()
    const status=await annual.getAttribute('data-state')
    assert.equal(status,expected)
    assert.deepEqual(requests,expected==='cached'?[]:[['',id]])
    assert.equal(await annual.locator('.executive').count(),Number(expected==='changes'))
    if(status==='waiting')assert.ok((await annual.innerText()).includes(added+' · 等待同期数据 · USA'))
    if(status==='changes'){
      const row=annual.locator('.dailyPublicReading').first()
      const summary=await row.innerText()
      assert.ok(summary.includes('新增共同观测年份 · '+added)&&summary.includes('修订观测年份 · '+revision))
      await row.locator('summary').tap()
      assert.equal(await row.locator('.dailyPublicEvidence li').count(),2)
      const href=new URLSearchParams(await row.locator('a').getAttribute('href'))
      assert.deepEqual(['mp_goal','mp_time','cmp_through'].map(k=>href.get(k)),['distance','calendar',added])
    }
    assert.deepEqual(errors,[])
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
    console.log(JSON.stringify({status,summary:await annual.locator('[role=status]').last().innerText(),revision,added}))
  }finally{await context.close()}
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true})
  try{
    for(const state of process.argv.slice(3)){
      try{await verify(browser,state)}catch(e){console.error(state,e);process.exitCode=1}
    }
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
