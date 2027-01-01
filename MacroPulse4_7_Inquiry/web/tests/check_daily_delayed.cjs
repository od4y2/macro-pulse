// B06. Keep the reader and its focused input when overview arrives or recovers.
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const {origin}=require('./continuity.cjs')
const edition='2026-12-20-080010-967c36'
const href=origin+'/?daily=1&edition='+edition
async function verify(browser,width,offline){
  const context=await browser.newContext({viewport:{width,height:width<500?844:900},
    isMobile:width<500,hasTouch:width<500,serviceWorkers:'block',reducedMotion:'reduce'})
  try{
    const errors=[],daily=[]
    let first=true
    await context.route('**/*',async route=>{
      const req=route.request(),url=new URL(req.url())
      if(url.origin!==origin||req.method()!=='GET'||decodeURIComponent(url.href).includes('SOFR')){
        errors.push('Unexpected request '+url.pathname)
        return route.abort()
      }
      if(url.pathname==='/api/overview'&&first){
        first=false
        if(offline)return route.fulfill({status:503,body:'unavailable'})
        await new Promise(resolve=>setTimeout(resolve,3000))
      }
      if(url.pathname==='/api/daily')daily.push(url.searchParams.get('edition'))
      return route.continue()
    })
    const page=await context.newPage()
    page.setDefaultTimeout(8000)
    page.on('pageerror',e=>errors.push(e.message))
    await page.goto(href)
    const input=page.locator('.library input')
    const region=page.locator('.library select').first()
    await page.locator('.dailyTabs button').filter({hasText:'全部资料'}).click()
    await region.selectOption('美国')
    await input.fill('SOFR')
    await input.focus()
    const count=await page.locator('.libraryRow').count()
    assert.ok(count>0)
    assert.equal(await page.locator('.app').count(),0)
    const original=await input.elementHandle()
    if(offline)await page.locator('.notice button').first().click()
    await page.locator('.app[data-page=daily] .dailyTabs').waitFor()
    assert.deepEqual(daily,[edition])
    assert.equal(await original.evaluate(el=>el.isConnected),true,'Reader DOM was replaced')
    assert.equal(await input.inputValue(),'SOFR')
    assert.equal(await region.inputValue(),'美国')
    assert.equal(await page.locator('.libraryRow').count(),count)
    if(!offline)assert.ok(await original.evaluate(el=>document.activeElement===el),'Search focus lost')
    assert.equal(page.url(),href)
    await input.fill('NO-MATCH-IN-THIS-EDITION')
    await page.locator('.searchDailyGlobal').click()
    assert.equal(await page.locator('dialog.search input').inputValue(),'NO-MATCH-IN-THIS-EDITION')
    await page.keyboard.press('Escape')
    await page.locator('dialog.search').waitFor({state:'hidden'})
    await page.keyboard.press('Control+k')
    await page.locator('.library input:focus').waitFor()
    assert.deepEqual(daily,[edition])
    assert.deepEqual(errors,[])
    console.log('PASS',width,offline?'offline then retry':'3000 ms overview','one reader and request,',count,'filtered rows, live search')
  }finally{await context.close()}
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true})
  try{
    for(const offline of [false,true])await Promise.all([390,1440].map(width=>verify(browser,width,offline)))
  }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
