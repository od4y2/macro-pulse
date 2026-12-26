// Partial coverage is simulated in a disposable profile only.
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const {readFile}=require('node:fs/promises')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>0&&port<65536)
const base='http://127.0.0.1:'+port+'/'
const edition='2026-12-20-080010-967c36'
const daily=base+'?daily=1&edition='+edition

async function verify(browser){
  const context=await browser.newContext({viewport:{width:390,height:844},hasTouch:true,serviceWorkers:'block',acceptDownloads:true})
  const errors=[]
  let scenario=''
  await context.route('**/*',async route=>{
    const request=route.request(),url=new URL(request.url())
    if(url.protocol==='blob:')return route.continue()
    if(!url.href.startsWith(base)||request.method()!=='GET'||url.pathname==='/api/briefing'){
      errors.push(request.method()+' '+url.pathname)
      return route.abort()
    }
    if(scenario&&url.pathname==='/api/daily'){
      const response=await route.fetch()
      const json=await response.json()
      json.baseline=false
      json.failed=false
      json.sources.forEach(s=>s.status='正常')
      json.entries.forEach(e=>Object.assign(e,{badge:'留档',stale:false,warning:'',provisional:false}))
      if(scenario==='changes'){
        json.entries[0].badge='新增'
        json.entries[1].badge='修订'
      }
      if(scenario==='recovered'){
        json.entries.find(e=>e.source==='nyfed').stale=true
        json.entries.find(e=>e.source==='bls').provisional=true
        json.status='来源补核 · 已核对'
      }
      if(scenario==='gap')json.sources.find(s=>s.key==='nyfed').status='待核对'
      return route.fulfill({response,json})
    }
    return route.continue()
  })
  const p=await context.newPage()
  p.setDefaultTimeout(13000)
  p.on('pageerror',e=>errors.push(e.message))
  const at=s=>p.locator(s)
  const outcome=key=>at('[data-outcome="'+key+'"]')
  const noOverflow=async()=>assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
  try{
    await p.goto(daily+'&series=SOFR')
    // A slow first request can render the independent, edition-only reader first.
    await at('.app[data-page=daily] .library input').waitFor()
    await at('.librarySeries[aria-expanded=true]:focus').waitFor()
    assert.equal(await at('.library input').inputValue(),'SOFR')
    assert.equal(await at('.libraryRow').count(),27)
    assert.equal(new URL(p.url()).searchParams.get('edition'),edition)
    await noOverflow()
    await at('.library input').fill('MISSING-LOCAL-313')
    await at('.searchDailyGlobal').click()
    await at('dialog.search input').waitFor()
    assert.equal(await at('dialog.search input').inputValue(),'MISSING-LOCAL-313')
    await p.keyboard.press('Escape')
    await at('dialog.search').waitFor({state:'detached'})
    assert.equal(await at('.library input').inputValue(),'MISSING-LOCAL-313')
    for(scenario of ['changes','quiet','recovered','gap']){
      await p.goto(daily)
      await outcome('new').waitFor()
      const expected=scenario==='changes'?'1':scenario==='gap'?'—':'0'
      for(const key of ['new','revised']){
        assert.equal(await outcome(key).locator('b').innerText(),expected)
        if(scenario==='changes'){
          await outcome(key).click()
          await at('.libraryRow').first().waitFor()
          assert.equal(await at('.libraryRow').count(),1)
        }
      }
      if(scenario==='recovered'){
        assert.match(await at('.dailyQuietDate').innerText(),/来源补核/)
        assert.match(await at('.dailyQuietCoverage').innerText(),/9\/9/)
        assert.equal(await outcome('sources').isVisible(),false)
        for(const key of ['retained','provisional']){
          await outcome(key).click()
          await at('.libraryRow').waitFor()
          assert.match(await at('.libraryRow').innerText(),key==='retained'?/沿用上期/:/初值待更新/)
        }
      }
      if(scenario==='gap'){
        await at('.editionOutcomes button').last().click()
        await at('.sourceRow .gap').waitFor()
        assert.equal(await at('.sourceRow').count(),1)
      }
      await noOverflow()
    }
    scenario=''
    await p.goto(base+'?page=briefing&country=USA')
    await at('.briefReading').waitFor()
    assert.match(await at('.brTag').first().innerText(),/本地简报|Local briefing/)
    const before=await at('.briefReading b').innerText()
    await at('.briefEconomy').selectOption('CHN')
    await p.waitForFunction(text=>{const b=document.querySelector('.briefReading b');return b&&b.innerText!==text},before)
    assert.match(await at('.briefReading b').innerText(),/中国|China/)
    assert.ok((await at('.briefReading span').last().innerText()).length>5)
    await noOverflow()
    await p.addInitScript(()=>{
      const save=Storage.prototype.setItem
      Storage.prototype.setItem=function(key,value){
        if(key==='macropulse.personal.desk.v2')throw new DOMException('full','QuotaExceededError')
        return save.call(this,key,value)
      }
    })
    await p.goto(base+'?page=overview&panel=desk&country=USA')
    await at('[data-tab=indicators]').click()
    await at('[data-panel=indicators] button.deskPrimary').first().click()
    await at('.deskWriteWarning').waitFor()
    assert.doesNotMatch(await at('[data-panel=indicators] [role=status]').innerText(),/已收藏|Saved/)
    const waiting=p.waitForEvent('download')
    await at('.deskWriteWarning button').click()
    const file=JSON.parse(await readFile(await (await waiting).path(),'utf8'))
    assert.equal(file.indicators.length,1)
    assert.equal(file.indicators[0].country,'USA')
    assert.ok(!file.alerts&&!file.entries&&!file.histories)
    await at('[data-tab=backup]').click()
    assert.equal(await at('.deskInventory h4').count(),3)
    assert.match(await at('.deskInventory small').first().innerText(),/最近请求导出|Last requested/)
    await noOverflow()
    assert.deepEqual(errors,[])
    console.log('3.1.3 passed. SOFR, local/global query, changed/quiet/gap editions, macro briefing country, quota and backup inventory.')
  }finally{await context.close()}
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true})
  try{await verify(browser)}finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
