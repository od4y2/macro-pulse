// Check a realistic edition, then simulate incomplete source coverage in memory.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>0&&port<=65535,'Specify the preview port')
const origin='http://127.0.0.1:'+port
const edition='2026-12-20-080010-967c36'
const daily=origin+'/?daily=1&edition='+edition

async function test(browser,width){
  const ctx=await browser.newContext({viewport:{width,height:844},hasTouch:width<700,serviceWorkers:'block'})
  const errors=[]
  let incomplete=false
  await ctx.route('**/*',async route=>{
    const req=route.request(),url=new URL(req.url())
    if(url.origin!==origin||req.method()!=='GET'||decodeURIComponent(url.search).includes('SOFR')){
      errors.push('Unexpected request '+url.pathname)
      return route.abort()
    }
    if(incomplete&&url.pathname==='/api/daily'){
      const response=await route.fetch()
      const json=await response.json()
      json.entries.find(e=>e.metric==='sofr').urls=[]
      return route.fulfill({response,json})
    }
    return route.continue()
  })
  try{
    const p=await ctx.newPage()
    p.setDefaultTimeout(15000)
    p.on('pageerror',e=>errors.push(e.message))
    const at=s=>p.locator(s)
    const input=at('.library input'),rows=at('.libraryRow'),shortcut=at('.dailySeriesShortcut')
    const region=at('.library select').first()
    const noOverflow=async()=>assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    const reset=async()=>{
      await at('.libraryCount button').click()
      await at('.library input:focus').waitFor()
      assert.equal(await input.inputValue(),'')
      assert.equal(await region.inputValue(),'')
      assert.equal(await rows.count(),84)
      assert.equal(await at('.librarySeries').count(),0)
    }
    await p.goto(daily)
    await shortcut.waitFor()
    if(width===320){
      await at('.languageSwitch [lang=en]').click()
      await at('.themeSwitch').click()
    }
    assert.match(await shortcut.innerText(),width===320?/27 trading days/:/27 个交易日/)
    assert.ok((await shortcut.boundingBox()).height>=44)
    await noOverflow()
    if(width<700)await shortcut.tap()
    else await shortcut.press('Enter')
    await at('.librarySeries[aria-expanded=true]:focus').waitFor()
    assert.equal(await input.inputValue(),'SOFR')
    assert.equal(await rows.count(),27)
    assert.match(await rows.first().innerText(),/4\.17%/)
    assert.equal(await shortcut.count(),0)
    await noOverflow()
    if(process.argv[3])await p.screenshot({path:process.argv[3]+'/daily-shortcut-'+width+'.png'})
    await rows.nth(2).click()
    await at('.record').waitFor()
    const ref=p.url()
    await at('.record .researchDaily').first().click()
    await at('.evidenceStudy .evidenceTop a').click()
    await at('.record').waitFor()
    assert.equal(p.url(),ref)
    await p.keyboard.press('Escape')
    await at('.libraryRow:focus').waitFor()
    assert.equal(await rows.nth(2).evaluate(e=>e===document.activeElement),true)
    assert.equal(await rows.count(),27)
    await reset()
    await noOverflow()
    await input.fill('SOFR')
    await region.selectOption('日本')
    const options=at('.libraryEmpty button')
    assert.equal(await rows.count(),0)
    assert.equal(await options.count(),2)
    assert.match(await options.first().innerText(),/27/)
    await noOverflow()
    await options.first().click()
    assert.equal(await input.inputValue(),'SOFR')
    assert.equal(await region.inputValue(),'')
    assert.equal(await rows.count(),27)
    await region.selectOption('日本')
    assert.match(await options.last().innerText(),/4/)
    await options.last().click()
    assert.equal(await input.inputValue(),'')
    assert.equal(await region.inputValue(),'日本')
    assert.equal(await rows.count(),4)
    await reset()
    if(width===390){
      incomplete=true
      await p.goto(daily)
      await at('.dailyTabs').waitFor()
      assert.equal(await shortcut.count(),0)
      await at('.dailyTabs button').filter({hasText:/全部资料|All records/}).click()
      assert.equal(await rows.count(),84)
      assert.equal(await shortcut.count(),0)
    }
    assert.deepEqual(errors,[])
    console.log(width,'SOFR shortcut, return to original row, partial and complete resets OK')
  }finally{await ctx.close()}
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{for(const width of [320,390,1440])await test(browser,width)}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
