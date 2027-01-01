// Read the actual local batch. Only the known edition has a fixed GDP assertion.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const {origin}=require('./continuity.cjs')
const expectDirection=require('./direction.cjs')
const output=process.env.MP4_OUTPUT

async function run(browser,scenario){
  const mobile=scenario==='touch',narrow=scenario==='short'
  const width=narrow?320:mobile?390:1440
  const page=await browser.newPage({viewport:{width,height:narrow?640:mobile?844:900},locale:'zh-CN',isMobile:mobile||narrow,
    hasTouch:mobile||narrow,serviceWorkers:'block',colorScheme:mobile||narrow?'dark':'light',reducedMotion:'reduce'})
  page.setDefaultTimeout(6500)
  const errors=[]
  page.on('pageerror',err=>errors.push(err.message))
  await page.route('**/*',r=>new URL(r.request().url()).origin===origin&&r.request().method()==='GET'?r.continue():r.abort())
  const at=s=>page.locator(s)
  const query=()=>new URL(page.url()).searchParams
  const ready=async()=>{await at('.charts .plot svg').waitFor();await page.evaluate(()=>document.fonts.ready)}
  async function shot(name){
    if(mobile||narrow)await page.waitForTimeout(180) // Let Chrome's touch highlight fade.
    await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))))
    const cut=await page.evaluate(()=>{
      const nodes=document.querySelectorAll('.metricFinder,.catalogBar,.metricStrip,.moves,.moves button,.countryLead,.countryProfile,.dateBounds,.cmp-head,.cmp-net,body')
      return [...nodes].filter(n=>n.scrollWidth>n.clientWidth+1||n.getBoundingClientRect().right>innerWidth+1).map(n=>n.className)
    })
    assert.deepEqual(cut,[],name)
    if(output)await page.screenshot({path:output+'/'+name+'.png'})
  }
  try{
    if(narrow){
      await page.goto(origin+'/?page=overview&metric=policy_rate&country=USA&range=5Y')
      await ready()
      await at('.languageSwitch [lang=en]').tap()
      const toggle=at('.metricFinder button[aria-expanded]')
      await toggle.tap()
      await at('.metricLibrary').waitFor()
      assert.equal(await toggle.getAttribute('aria-expanded'),'true')
      await shot('finder-320')
      await toggle.tap()
      await at('.metricLibrary').waitFor({state:'hidden'})
      await shot('monthly-320')
      await at('.moveList select').selectOption('0')
      const pair=query().get('opt_interval').split(',')
      assert.equal(new Date(pair[1]).getTime()-new Date(pair[0]).getTime()<=31*86400000,true)
      await at('.exploreLinks [data-view=comparison]').tap()
      await at('.cmp-result').waitFor()
      assert.equal(query().get('range'),'5Y')
      assert.equal(query().get('cmp_from'),null)
      console.log('320 EN · native monthly dates, no annual relabelling')
    }else if(mobile){
      await page.goto(origin+'/?page=overview&country=JPN&peer=DEU&metric=unemployment_rate&range=10Y')
      await ready()
      const input=at('.metricFinder input')
      await input.tap()
      await input.fill('物价')
      await at('.metricLibrary [data-metric=cpi_inflation]').tap()
      await ready()
      assert.equal(query().get('country'),'JPN')
      assert.equal(query().get('metric'),'cpi_inflation')
      await at('.moves button[data-direction=down]').tap()
      await at('.dateBand').waitFor()
      assert.equal(await at('.moves [aria-pressed=true]').getAttribute('data-direction'),'down')
      await expectDirection(at('.intervalDiff strong'),'down')
      await expectDirection(at('.lead .change'),'down')
      await expectDirection(at('.moveList select'),'down')
      await expectDirection(at('.dateBand'),'down')
      if((await at('.chartDesk').innerText()).match(/19639df5a6c3|c30d501ea409/)){
        await expectDirection(at('.dateBounds b').first(),'up')
        await expectDirection(at('.dateBounds b').last(),'down')
      }
      await shot('fall-390')
      const original=page.url()
      const [from,to]=query().get('opt_interval').split(',').map(v=>v.slice(0,4))
      await at('.exploreLinks [data-view=comparison]').tap()
      await at('.cmp-result').waitFor()
      assert.equal(query().get('peer'),'DEU')
      assert.deepEqual([query().get('cmp_from'),query().get('cmp_through')],[from,to])
      assert.equal(await at('.cmp-result').getAttribute('data-n'),'2,2')
      assert.equal(await at('.cmp-net b').count(),3)
      await shot('comparison-390')
      await at('.returnFromComparison').tap()
      await at('.exploreLinks [data-view=comparison]:focus').waitFor()
      assert.equal(page.url(),original)
      await at('.moveList select').selectOption('reset')
      assert.equal(query().get('opt_interval'),null)
      await at('.moveList select').selectOption('pick')
      await at('.dateBounds select:focus').waitFor()
      console.log('390 ZH · alias, largest fall, JPN/DEU CPI dates, return, reset, manual bounds',from,to)
    }else{
      await page.goto(origin+'/?page=overview&country=CHN&peer=USA&metric=cpi_inflation&range=10Y')
      await ready()
      const input=at('.metricFinder input')
      await input.fill('NY.GDP.MKTP.KD.ZG')
      await input.press('ArrowDown')
      assert.equal(await page.evaluate(()=>document.activeElement.dataset.metric),'gdp_real_growth')
      await page.keyboard.press('Enter')
      await ready()
      await at('.metricLibrary').waitFor({state:'hidden'})
      assert.equal(query().get('metric'),'gdp_real_growth')
      await shot('explore-1440')
      const rise=at('.moves button[data-direction=up]')
      await at('.pickRange').click()
      await at('.chartCompare').waitFor()
      await rise.press('Enter')
      await at('.dateBand rect').waitFor()
      assert.equal(await at('.chartCompare').count(),0)
      const span=query().get('opt_interval')
      if((await at('.chartDesk').innerText()).match(/19639df5a6c3|c30d501ea409/)){
        assert.equal(span,'2020-01-01,2021-01-01')
        assert.match(await rise.innerText(),/\+6\.23 个百分点/)
      }
      assert.deepEqual(await at('.dateBounds select').evaluateAll(ns=>ns.map(n=>n.value)),span.split(','))
      assert.equal(await at('.charts .plot').getAttribute('data-n'),'2')
      await shot('rise-1440')
      await at('.compareLink').click()
      await at('.cmp-result').waitFor()
      assert.deepEqual([query().get('cmp_from'),query().get('cmp_through')],span.split(',').map(s=>s.slice(0,4)))
      assert.equal(await at('.cmp-result').getAttribute('data-n'),'2,2')
      if((await at('.instrument').innerText()).match(/19639df5a6c3|c30d501ea409/)){
        assert.deepEqual(await at('.cmp-net b').allTextContents(),['+6.23 个百分点','+8.23 个百分点','-2.00 个百分点'])
        await expectDirection(at('.cmp-net b').first(),'up')
        await expectDirection(at('.cmp-net b').last(),'down')
      }
      await shot('pair-1440')
      await at('.returnFromComparison').click()
      await at('.compareLink:focus').waitFor()
      assert.equal(query().get('opt_interval'),span)
      await at('.exploreLinks [data-view=country]').click()
      await at('.countryProfile').waitFor()
      const a=await at('.countryProfile').boundingBox(),b=await at('.countryLead').boundingBox()
      assert.ok(a.x<b.x&&Math.abs(a.y-b.y)<2)
      await shot('country-1440')
      assert.equal(await at('.dataModes').count(),0)
      assert.deepEqual(await at('.countryBar .dataTool').evaluateAll(buttons=>buttons.map(b=>b.dataset.view)),['provenance','briefing'])
      await at('aside [data-view=overview]').click()
      await input.fill('SL.UEM.TOTL.ZS')
      await input.press('Enter')
      await ready()
      assert.equal(query().get('metric'),'unemployment_rate')
      console.log('1440 ZH · code, keyboard, chart tools, rise, exact country comparison, ranking return, profile',span)
    }
    assert.deepEqual(errors,[])
  }finally{await page.close()}
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  let failed=false
  try{
    for(const test of process.argv.length>3?process.argv.slice(3):['desktop','touch','short']){
      try{await run(browser,test)}catch(e){failed=true;console.error(test,e)}
    }
  }finally{await browser.close()}
  if(failed)process.exitCode=1
})()
