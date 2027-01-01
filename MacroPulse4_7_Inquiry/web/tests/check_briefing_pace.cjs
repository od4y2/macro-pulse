// Verify historical group sizes from a real deterministic preview, without AI.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const {origin}=require('./continuity.cjs')
async function review(browser,country){
  const ctx=await browser.newContext({viewport:{width:390,height:844},hasTouch:true,serviceWorkers:'block'})
  try{
    const errors=[],requests=[]
    let reject=false
    await ctx.route('**/*',async route=>{
      const req=route.request(),url=new URL(req.url())
      if(url.origin===origin){
        if(req.method()==='GET')return route.continue()
        if(url.pathname==='/api/briefing'&&req.method()==='POST'&&req.headers()['x-macropulse-intent']==='preview'){
          requests.push(url.search)
          return reject?route.fulfill({status:409,json:{error:'Test expired'}}):route.continue()
        }
      }
      errors.push(url.pathname)
      return route.abort()
    })
    const page=await ctx.newPage()
    page.setDefaultTimeout(14000)
    page.on('pageerror',e=>errors.push(e.message))
    await page.goto(origin+'/?page=briefing&country='+country)
    const button=page.locator('.brAction')
    await button.waitFor()
    assert.deepEqual(requests,[])
    const [response]=await Promise.all([page.waitForResponse(r=>new URL(r.url()).pathname==='/api/briefing'),button.click()])
    const audit=JSON.parse((await response.json()).evidence)
    assert.equal(audit.source,'deterministic-template')
    const annual=id=>new Map(audit.observations.filter(r=>r.indicator_id===id&&r.frequency==='annual'&&
      r.country_iso3===country&&r.evidence_label==='real').map(r=>[+r.period.slice(0,4),r.value]))
    const growth=annual('gdp_real_growth'),jobs=annual('unemployment_rate')
    const groups=[[],[],[]]
    for(const y of [...growth.keys()].sort((a,b)=>a-b)){
      if(!growth.has(y-1)||!jobs.has(y)||!jobs.has(y-1))continue
      groups[growth.get(y)<=0?2:growth.get(y)<growth.get(y-1)?0:1].push(y)
    }
    assert.ok(Math.min(groups[0].length,groups[1].length)>=3)
    const section=page.locator('.brPace')
    await section.locator('summary').click()
    for(const [i,years] of groups.entries()){
      const text=await section.locator('details p').nth(i+1).innerText()
      assert.ok(text.includes('（'+years.length+'）')&&text.includes(years.join('、')))
    }
    const label=await section.locator('p').first().innerText()
    assert.match(label,/失业率平均/)
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0)
    await page.getByRole('button',{name:'English',exact:true}).click()
    assert.match(await section.locator('p').first().innerText(),/on average/)
    reject=true
    await button.click()
    await page.getByText('Test expired').waitFor()
    await page.waitForTimeout(500)
    assert.deepEqual(requests,['?country='+country,'?country='+country])
    assert.deepEqual(errors,[])
    console.log(country,groups.map(g=>g.length),label,'409 no automatic POST retry')
  }finally{await ctx.close()}
}
;(async()=>{
  const b=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{for(const iso of ['CHN','USA'])await review(b,iso)}finally{await b.close()}
})().catch(err=>{console.error(err);process.exitCode=1})
