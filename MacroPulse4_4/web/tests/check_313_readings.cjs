// Probe the rendered ratios, not just the API. Isolate storage, language and theme.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>0&&port<65536)
const site='http://127.0.0.1:'+port+'/'
async function test(browser,width){
  const context=await browser.newContext({viewport:{width,height:880},hasTouch:width<500,serviceWorkers:'block'})
  await context.route('**/*',route=>route.request().url().startsWith(site)&&route.request().method()==='GET'?route.continue():route.abort())
  const p=await context.newPage(),errors=[]
  p.on('pageerror',e=>errors.push(e.message))
  p.setDefaultTimeout(15000)
  const at=s=>p.locator(s).first()
  const visit=async(q,s)=>{await p.goto(site+'?'+q);await at(s).waitFor()}
  const fits=async()=>assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),p.url())
  try{
    await visit('story=jobs&country=CHN&year=2025','.storyTypes details')
    await at('.storyTypes summary').click()
    const deltas=await p.locator('.deltaPair').evaluateAll(nodes=>nodes.map(node=>[
      parseFloat(node.querySelector('b').textContent.replace('−','-')),
      parseFloat(node.querySelector('i').style.width)]))
    assert.equal(deltas.length,2)
    const scale=Math.max(...deltas.map(d=>Math.abs(d[0])))
    for(const [v,w] of deltas)assert.ok(Math.abs(w-50*Math.abs(v)/scale)<.02)
    await fits()
    await at('.storyTypes button').click()
    await p.locator('.storyTypes').filter({hasText:'2022–2023'}).waitFor()
    for(const year of [2011,2007]){
      await visit('page=research&guide=1&country=USA&laborMethod=1&laborYear='+year,'.participationCounts')
      const text=await at('.mpInsights').innerText()
      if(year===2011){
        assert.match(text,/63\.732.*63\.232/)
        assert.match(text,/57\.592.*57\.574/)
      }else{
        assert.match(text,/0\.001/)
        assert.match(text,/不足 0\.01/)
      }
      await fits()
    }
    for(const iso of ['CHN','USA','KOR']){
      const response=p.waitForResponse(r=>new URL(r.url()).pathname==='/api/research'&&r.url().includes('factors=1'))
      await visit('page=research&guide=1&factors=1&country='+iso+'&start=1992&end=2025','.factorGrowthPace')
      const {rows,insights}=await (await response).json()
      const groups=[rows.filter(r=>r.growth>0&&r.growth<r.lag_growth),rows.filter(r=>r.growth>0&&r.growth>=r.lag_growth),rows.filter(r=>r.growth<=0)]
      const pace=at('.factorGrowthPace')
      await pace.locator('summary').click()
      const parts=await pace.locator('details p').allTextContents()
      assert.deepEqual(parts.map(text=>text.match(/\d{4}/g)??[]),groups.map(g=>g.map(r=>String(r.year))))
      if(Math.min(groups[0].length,groups[1].length)>=3){
        for(const g of groups.slice(0,2)){
          const avg=g.reduce((a,r)=>a+r.delta,0)/g.length
          assert.ok((await pace.innerText()).includes(String(+Math.abs(avg).toFixed(3))))
        }
      }
      await at('.factorResults .mpInsights > details > summary').click()
      const body=at('.factorResults .mpInsights .insightBody')
      for(const y of insights.unusual)assert.ok((await body.innerText()).includes(y+' · 失业率'))
      const f=insights.facts
      if(!insights.issue){
        const rise=rows.filter(r=>r.delta>0&&f['e.'+r.year]>f['e.'+(r.year-1)]).map(r=>r.year)
        assert.deepEqual((await body.locator('.insightCoRise').allTextContents()).join('').match(/\d{4}/g)??[],rise.map(String))
      }
      const failed=insights.candidates.flatMap(c=>c.windows.filter(w=>w.sensitivity))
      const texts=await body.locator('.insightRefit').allTextContents()
      assert.equal(texts.length,failed.length)
      failed.forEach((w,i)=>{
        for(const y of w.sensitivity.omitted)assert.ok(texts[i].includes(String(y)))
        assert.ok(texts[i].includes('n = '+w.n+' → '+w.sensitivity.n))
      })
      await fits()
    }
    await visit('page=country&country=USA&metric=cpi_inflation','.profileCalendar select')
    await at('.profileCalendar select').selectOption('2023')
    assert.equal(await at('.profileRow[data-metric=unemployment_rate] .profilePeriod time').innerText(),'2023')
    assert.ok(await at('.profileRow[data-metric=policy_rate] .profileMissing').count())
    await fits()
    await visit('page=provenance&country=CHN&metric=unemployment_rate','.readingTimeline')
    await at('.readingTimeline summary').click()
    assert.match(await at('.readingTimeline article').innerText(),/公开日期 未核实.*入库/)
    assert.match(await at('.readingTimeline').innerText(),/无法还原/)
    await at('.labInputs select').selectOption('JPN')
    await p.locator('.readingTimeline summary').filter({hasText:'JPN'}).waitFor()
    await fits()
    await visit('page=overview&country=CHN&metric=unemployment_rate&range=10Y','.compareLink')
    await at('.compareLink').focus()
    await p.keyboard.press('Enter')
    await at('.returnFromComparison').click()
    await at('.compareLink:focus').waitFor()
    await visit('page=comparison&country=JPN&peer=USA&metric=cpi_inflation','.metricAll')
    await at('.metricAll').click()
    const selected=at('.metricLibrary [data-metric=policy_rate] .chosenCoverage')
    assert.match(await selected.innerText(),/1\/2.*JPN/)
    await fits()
    await p.keyboard.press('Escape')
    await visit('page=research&guide=1&country=CHN','.guideAsk input')
    const custom='查看原问题 2021–2023'
    await at('.guideAsk input').fill(custom)
    await at('.guideExamples button').click()
    await p.getByRole('button',{name:'恢复刚才输入的问题'}).click()
    assert.equal(await at('.guideAsk input').inputValue(),custom)
    assert.ok(!decodeURIComponent(p.url()).includes(custom))
    await at('.guideAsk input').fill('中国和日本2023年的失业率差距')
    await at('.guideAsk input').press('Enter')
    await at('.economyOffer a').click()
    await at('.cmp-gap').waitFor()
    await at('.returnFromComparison').click()
    await at('.economyOffer a:focus').waitFor()
    assert.match(await at('.economyOffer a').getAttribute('href'),/cmp_from=2023/)
    assert.equal(await at('.guideAsk input').inputValue(),'')
    assert.deepEqual(errors,[])
    console.log(width,'same scale, 2011 and 2007, annual profile, timeline, return focus and coverage PASS')
  }finally{await context.close()}
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true})
  try{for(const width of [390,1440])await test(browser,width)}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
