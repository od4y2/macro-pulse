// Run against the local preview. Verify the rendered issue without generating a new one.
const { chromium } = require('playwright-core')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const base='http://127.0.0.1:'+Number(process.argv[2]??5173)+'/'
const local=path.resolve(__dirname,'../../logs/daily')
const folder=fs.existsSync(local)?local:path.resolve(__dirname,'../../../macro-pulse-daily/logs/daily')

async function check(browser) {
  const context=await browser.newContext({viewport:{width:1440,height:900},acceptDownloads:true})
  const page=await context.newPage()
  page.setDefaultTimeout(6000)
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text())})
  await context.route('**/*',r=>{
    const u=new URL(r.request().url())
    if(!u.hostname||u.origin===new URL(base).origin)return r.continue()
    errors.push(u.origin)
    return r.abort()
  })
  const at=s=>page.locator(s)
  const click=s=>at(s).click()
  const wait=s=>at(s).first().waitFor({state:'visible'})
  const category=label=>at('.dailyTabs').getByRole('button',{name:new RegExp(label)}).click()
  const getParams=()=>new URL(page.url()).searchParams
  const route='?country=JPN&metric=cpi_inflation&range=5Y'
  await page.goto(base+route)
  await wait('.plot svg')
  await click('aside nav button:text-is("每日宏观观察")')
  await wait('.bulletin, .dailyQuiet')
  assert.equal(context.pages().length,1)
  assert.equal(page.frames().length,1)
  assert.equal(getParams().get('daily'),'1')
  assert.equal(await at('aside nav button[aria-current="page"]').innerText(),'每日宏观观察')
  const edition=await at('.issuePicker select').inputValue()
  assert.match(edition,/^\d{4}-\d\d-\d\d-\d{6}-[0-9a-f]{6}$/)
  const issue=JSON.parse(fs.readFileSync(path.join(folder,edition+'.json'),'utf8'))
  const quiet=!issue.major.length&&!issue.signals.length
  if(quiet){
    await wait('.dailyQuiet')
    assert.equal(await at('.newsToggle,.features').count(),0)
    if(edition==='2026-12-20-080010-967c36'){
      assert.equal(await at('.dailyQuiet').getAttribute('data-state'),'quiet')
      assert.equal(await at('.dailyQuietMessage p:last-child').textContent(),issue.lead)
      assert.match(await at('.dailyQuietCoverage').innerText(),/9\/9/)
      assert.match(await at('.dailyReadingsHead button').innerText(),/84/)
      assert.deepEqual(await at('.dailyReading strong').allTextContents(),['2.3%','4.98%','38%'])
      for(const card of await at('.dailyReading').all()){
        const value=await card.locator('strong').textContent()
        const day=await card.locator('time').getAttribute('datetime')
        await card.click()
        await wait('dialog .record')
        const item=issue.entries.find(row=>row.id===getParams().get('record'))
        assert.equal(day,item.period||item.day)
        assert.ok((await card.innerText()).includes(item.org))
        assert.ok((await at('dialog .detailMetric b').allTextContents()).includes(value))
        assert.ok(item.urls.includes(await at('.recordLinks a').first().getAttribute('href')))
        await page.keyboard.press('Escape')
      }
    }
  }else assert.equal(await at('.bulletin h2').textContent(),issue.lead)
  assert.equal(await at('article.idea').count(),issue.links.length)
  assert.equal(await at('.features .story').count(),issue.major.length||issue.signals.length)
  assert.equal(await at('.issuePicker option').count(),issue.history.length)
  if(!quiet)await click('.newsToggle button:last-child')
  assert.equal(await at('.story').count(),issue.signals.length)
  if(issue.signals.length){
    await at('.story').first().click()
    await wait('dialog .record')
    assert.match(await at('.recordLinks a').first().getAttribute('href'),/^https:\/\//)
    await page.keyboard.press('Escape')
  }
  if(issue.links.length){
    await click('.ideaBody .save')
    await category('跟踪')
    assert.equal(await at('.tracked').count(),1)
    await click('.tracked button:first-child')
    await wait('.ideaBody')
    await click('.ideaBody .save')
  }
  await category('来源与覆盖')
  assert.equal(await at('.sourceRow').count(),issue.sources.length)
  await page.keyboard.press('Control+k')
  await wait('.library input:focus')
  assert.ok(await at('.library input').evaluate(input=>input===document.activeElement))
  assert.equal(await at('.libraryRow').count(),issue.entries.length)
  await at('.library input').fill('SOFR')
  const sofr=await at('.libraryRow').count()
  if(edition==='2026-12-19-122714-40c8d6') assert.equal(sofr,27)
  if(sofr){
    await at('.libraryRow').first().click()
    await wait('dialog .record')
    await page.keyboard.press('Escape')
  }
  await click('.libraryCount button')
  const ready=page.waitForEvent('download')
  await click('.daily a[download]')
  const download=await ready
  assert.equal(download.suggestedFilename(),'Daily-'+edition+'.html')
  assert.ok(fs.readFileSync(await download.path(),'utf8').includes('每日宏观观察'))
  console.log(edition,issue.entries.length,'entries,',issue.links.length,'ideas,',sofr,'SOFR,',issue.sources.length,'providers, download OK')
  await page.goBack()
  await wait('.plot')
  assert.equal(page.url(),base+route)
  await page.goForward()
  await wait('.bulletin, .dailyQuiet')
  await page.reload()
  await wait('.bulletin, .dailyQuiet')
  await page.evaluate(()=>document.fonts.ready)
  const warnings=[]
  for(const width of [1440,1101,901,768,520,390,320]){
    await page.setViewportSize({width,height:844})
    for(const label of ['关联与猜想','全部资料','跟踪','来源与覆盖']){
      await category(label)
      const dims=await page.evaluate(()=>{
        const cuts=[...document.querySelectorAll('header,.heading,.daily,.dailyContent,.dailyTabs,.countryBar,.features,.dailyNews,.bulletin,.dailyQuiet,.dailyReading,.libraryFilters,.daily .gridTable,.issuePicker,.leadFoot,.conditions,.record')].filter(e=>e.clientWidth>0 && e.scrollWidth>e.clientWidth+2).map(e=>e.className)
        return {cuts,width:document.documentElement.scrollWidth}
      })
      if(dims.width>width||dims.cuts.length) warnings.push({width,label,...dims})
    }
  }
  assert.deepEqual(warnings.slice(0,5),[])
  await click('header .readerBack')
  await wait('.plot')
  assert.equal(page.url(),base+route)
  assert.equal(await at('.interval button[aria-pressed="true"]').innerText(),'5年')
  assert.equal(await at('h1').innerText(),'日本')
  await click('header button.mobile')
  await click('dialog nav button:text-is("每日宏观观察")')
  await wait('.bulletin, .dailyQuiet')
  await category('全部资料')
  await at('.library select[aria-label="地区"]').selectOption('美国')
  await at('.libraryRow').first().click()
  await wait('.record')
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),320)
  await click('.record button.secondary')
  await wait('.plot')
  assert.equal(getParams().get('country'),'USA')
  assert.equal(getParams().get('metric'),'cpi_inflation')
  await click('header button.mobile')
  await click('dialog nav button:text-is("每日宏观观察")')
  await wait('.bulletin, .dailyQuiet')
  await click('header button.search')
  await wait('.library input:focus')
  assert.equal(context.pages().length,1)
  const previous='2026-12-19-122714-40c8d6'
  if(edition!==previous&&issue.history.some(h=>h.file===previous+'.html')){
    await page.goto(base+'?daily=1&edition='+previous)
    await wait('.bulletin')
    const prior=JSON.parse(fs.readFileSync(path.join(folder,previous+'.json'),'utf8'))
    assert.equal(await at('.bulletin h2').textContent(),prior.lead)
    assert.equal(await at('.features .story').count(),prior.major.length)
    await click('.newsToggle button:last-child')
    assert.equal(await at('.features .story').count(),prior.signals.length)
    assert.equal(await at('.dailyQuiet').count(),0)
  }
  const original=await (await context.request.get(base+'api/daily')).json()
  for(const [state,patch] of [
    ['failed',{failed:true}],['empty',{entries:[],links:[]}],
    ['unverified',{sources:original.sources.map(s=>({...s,status:'失败'}))}],
    ['unselected',{new_count:2}],['baseline',{baseline:true}],
  ]){
    await page.route('**/api/daily*',route=>route.fulfill({json:{
      ...original,major:[],signals:[],failed:false,baseline:false,...patch,
    }}))
    await page.goto(base+'?daily=1')
    await wait('.app .dailyQuiet')
    assert.equal(await at('.dailyQuiet').getAttribute('data-state'),state)
    assert.doesNotMatch(await at('.dailyQuiet').innerText(),/来源没有新增或修订/)
    if(state==='empty')assert.equal(await at('.dailyReading').count(),0)
    await page.unroute('**/api/daily*')
  }
  assert.deepEqual(errors,[])
  console.log('Same tab, no iframe, 7 widths × 4 sections, pin, details, history, mobile country, no outside requests or console errors')
  await context.close()
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{await check(browser)}finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1})
