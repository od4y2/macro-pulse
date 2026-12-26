// Exercise the running release. Never allow a billable request from a test.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const base='https://macropulse-production-ccc51b9c.up.railway.app'
const outside=/读取已超|重读冻结|冻结快照|冻结批次|Reread snapshot|Read over 15 min ago|Frozen snapshot|FROZEN|本地快照|Local snapshot/
async function verifyEdition(p,phone){
  await p.goto(base+'/?country=CHN&metric=unemployment_rate&range=10Y&page=briefing')
  await p.locator('.brMenu').waitFor()
  if(phone)await p.locator('button[lang=en]').first().click()
  const bar=p.locator('.batchSummary').first()
  await bar.filter({hasText:phone?'Data edition':'数据版本'}).waitFor()
  assert.match(await bar.locator('time').innerText(),/^\d{4}-\d\d-\d\d$/)
  assert.doesNotMatch(await p.locator('body').innerText(),outside)
  assert.equal(await p.locator('.batchTools button,.batchSummary .outdated').count(),0)
  assert.ok(await p.locator('.brAction').isEnabled())
  assert.equal(await p.locator('.briefEconomy').inputValue(),'CHN')
  if(!phone){
    const caption=()=>p.locator('.themePicker').first().evaluate(el=>getComputedStyle(el,'::before').content)
    assert.match(await caption(),/ARCHIVE/)
    await p.locator('.themeSwitch').first().click()
    assert.match(await caption(),/NOIR/)
    await p.locator('.themeSwitch').first().click()
  }
  if(process.env.MP4_OUTPUT){
    await p.evaluate(()=>document.fonts.ready)
    await p.screenshot({path:process.env.MP4_OUTPUT+'/brief-'+(phone?'phone':'desktop')+'.png',animations:'disabled'})
  }
  await p.locator('.mpTerms summary').click()
  await p.locator('.mpTerms [role=status]').filter({hasText:phone?'hourly':'每小时'}).waitFor()
  console.log('published data', (await bar.innerText()).replace(/\s+/g,' '),await p.locator('.mpTerms [role=status]').innerText())
}
const cases={
  edition:p=>verifyEdition(p,false),
  editionPhone:p=>verifyEdition(p,true),
  async home(p) {
    const response=await p.goto(base+'/')
    if(process.env.MP4_INDEX){
      assert.equal(response.status(),200)
      assert.equal(await response.text(),require('node:fs').readFileSync(process.env.MP4_INDEX,'utf8'))
      assert.equal(response.headers()['cache-control'],'no-store')
    }
    await p.locator('.storyPlot[aria-busy=false] .laborFigureValue').first().waitFor()
    assert.doesNotMatch(await p.locator('.storyPage').innerText(),outside)
    await p.locator('aside nav [data-view=overview]').click()
    await p.locator('.lead .plot svg').first().waitFor()
    const first=p.locator('.metricQuick button').first()
    assert.equal(await first.getAttribute('data-metric'),'gdp_real_growth')
    assert.equal(await first.getAttribute('aria-pressed'),'true')
    assert.equal(new URL(p.url()).searchParams.get('metric'),'gdp_real_growth')
    assert.match(await p.locator('.lead h2').innerText(),/GDP/)
    assert.doesNotMatch(await p.locator('body').innerText(),outside)
    console.log('GDP',await p.locator('.lead .reading > strong').innerText(),'range',await p.locator('.intervalDiff strong').innerText())
    if(process.env.MP4_OUTPUT){
      await p.evaluate(()=>document.fonts.ready)
      await p.screenshot({path:process.env.MP4_OUTPUT+'/explore-live.png',animations:'disabled'})
    }
  },
  async daily(p) {
    await p.goto(base+'/?daily=1')
    await p.locator('.bulletin,.dailyQuiet').first().waitFor()
    const batch=await p.locator('.dailyPublicChanges .dailyPublicSource code').first().innerText()
    assert.match(batch,/^[a-f0-9]{12}$/)
    const id=await p.locator('.issuePicker select').inputValue()
    assert.match(id,/^\d{4}-\d\d-\d\d-\d{6}-[a-f0-9]{6}$/)
    if(process.env.MP4_DAILY_STAMP){
      assert.equal(id.slice(0,10)+' '+id.slice(11,13)+':'+id.slice(13,15),process.env.MP4_DAILY_STAMP)
    }
    console.log('latest Daily',id,'batch',batch)
  },
  async comparison(p) {
    // A hosted deep link must follow the current edition, not the local build's seed.
    const [overview,chart]=await Promise.all([
      p.waitForResponse(r=>new URL(r.url()).pathname==='/api/overview'),
      p.waitForResponse(r=>new URL(r.url()).pathname==='/api/comparison'),
      p.goto(base+'/?country=CHN&metric=unemployment_rate&range=10Y&page=comparison&peer=USA'),
    ])
    const batch=(await overview.json()).batch_id
    assert.match(batch,/^[a-f0-9]{64}$/)
    assert.equal(overview.headers()['x-macropulse-batch'],batch)
    assert.equal(chart.request().headers()['x-macropulse-batch'],batch)
    const matrix=await chart.json()
    assert.deepEqual(matrix.countries,['CHN','USA'])
    const legend=p.locator('.cmp-result .cmp-legend')
    await legend.locator('time').waitFor()
    const period=await legend.locator('time').getAttribute('datetime')
    assert.equal(period,matrix.common.at(-1))
    const i=matrix.periods.indexOf(period)
    const rates=matrix.cells.map(row=>row[i].value)
    assert.ok(rates.every(Number.isFinite))
    const fmt=new Intl.NumberFormat('en-US',{minimumFractionDigits:3,maximumFractionDigits:3})
    assert.deepEqual(await legend.locator(':scope > span b').allTextContents(),rates.map(n=>fmt.format(n)+'%'))
    assert.equal(await legend.locator('.cursorGap b').innerText(),fmt.format(Math.abs(rates[0]-rates[1])))
    assert.ok(await p.locator('.finding41 #cmp-finding').isVisible())
    assert.ok(await p.locator('.findingNext .saveFinding').isEnabled())
    console.log('CHN / USA',period,'batch',batch.slice(0,12))
  },
  async explore(p) {
    await p.goto(base+'/?page=overview&country=JPN&peer=DEU&metric=unemployment_rate&range=10Y')
    const link=p.url()
    const selected=p.locator('.metricQuick [aria-pressed=true]')
    assert.equal(await selected.getAttribute('data-metric'),'unemployment_rate')
    await p.locator('.phoneBar [data-to=overview]').tap()
    assert.equal(await selected.getAttribute('data-metric'),'gdp_real_growth')
    const params=new URL(p.url()).searchParams
    assert.deepEqual(['country','metric','range'].map(k=>params.get(k)),['JPN','gdp_real_growth','10Y'])
    await p.goBack()
    assert.equal(p.url(),link)
    assert.equal(await selected.getAttribute('data-metric'),'unemployment_rate')
    await p.locator('.metricFinder input').fill('物价')
    await p.locator('.metricLibrary [data-metric=cpi_inflation]').click()
    await p.locator('.moves button[data-direction=down]').click()
    await p.locator('.exploreLinks [data-view=comparison]').click()
    await p.locator('.cmp-result').waitFor()
    assert.equal(new URL(p.url()).searchParams.get('peer'),'DEU')
  },
  async research(p) {
    await p.goto(base+'/?page=research&guide=1&country=CHN')
    await p.locator('.guideAsk input').fill('中国和日本过去十年通胀率谁高？')
    await p.locator('.guideAsk button').click()
    await p.locator('.economyOffer .labActions .labPrimary').click()
    assert.match(await p.locator('.economyResult .economyAnswer').innerText(),/World Bank FP.CPI.TOTL.ZG/)
  },
  async brief(p) {
    for(const iso of ['CHN','USA']){
      await p.goto(base+'/?page=briefing&country='+iso+'&opt_brief=growth')
      await p.locator('.brTopic .brAiGenerate').waitFor()
      await p.locator('.brAction').click()
      const panel=p.locator('.brAi[data-state]').first()
      const state=await panel.getAttribute('data-state')
      console.log(iso,'preview only',state)
      if(iso==='CHN'&&process.env.MP4_CHN_LIMIT==='1'){
        assert.equal(state,'limit')
        assert.match(await panel.innerText(),/明天北京时间零点恢复/)
        assert.equal(await panel.locator('.brAiGenerate').count(),0)
      }else{
        await p.locator('.brAi[data-state=ready] .brAiGenerate, .brAiFocus').first().waitFor()
      }
    }
  },
  async country(p) {
    await p.goto(base+'/?page=country&country=CHN')
    await p.locator('.countryProfile').waitFor()
    assert.equal(await p.locator('.dataModes').count(),0)
    await p.locator('button.dataTool[data-view=briefing]').first().waitFor()
  },
  async classic(p) {
    await p.goto(base+'/classic/')
    await p.locator('.st-key-mp-main-gdp_real_growth .js-plotly-plot').first().waitFor({state:'attached',timeout:55000})
  },
}
;(async()=>{
  const proxy=process.env.HTTPS_PROXY
  const browser=await chromium.launch({channel:'chrome',headless:true,
    ...(proxy?{proxy:{server:proxy}}:{}),args:['--disable-background-networking']})
  try{
    for(const name of process.argv.length>2?process.argv.slice(2):Object.keys(cases)){
      const mobile=['explore','brief','editionPhone'].includes(name)
      const p=await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1440,height:900},
        locale:'zh-CN',hasTouch:mobile,isMobile:mobile,colorScheme:mobile?'dark':'light',serviceWorkers:'block'})
      const errors=[],begin=Date.now()
      p.setDefaultTimeout(26000)
      p.on('pageerror',e=>errors.push(e.name))
      p.on('response',r=>{if(r.status()>=400)errors.push([r.status(),new URL(r.url()).pathname])})
      await p.route('**/*',route=>{
        const req=route.request(),url=new URL(req.url())
        if(url.origin===base&&(req.method()==='GET'||
              (req.method()==='POST'&&url.pathname==='/api/briefing'&&req.headers()['x-macropulse-intent']==='preview')))return route.continue()
        errors.push(['blocked',url.hostname,url.pathname])
        return route.abort()
      })
      try{
        await cases[name](p)
        assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
        assert.deepEqual(errors,[])
        console.log('ok',name,Date.now()-begin)
      }catch(e){
        console.log('failed',name, String(e.message).slice(0,210), errors.slice(0,5))
        console.log(await p.locator('body').innerText({timeout:2000}).then(s=>s.slice(0,170)).catch(()=>''))
        process.exitCode=1
      }finally{await p.close()}
    }
  }finally{await browser.close()}
})().catch(e=>{console.error(e.message.slice(0,160));process.exitCode=1})
