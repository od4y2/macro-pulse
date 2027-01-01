// Exercise the public entry point with no previous visits or preset filters.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const port=Number(process.argv[2])
assert.ok(Number.isInteger(port)&&port>0&&port<=65535)
const home='http://127.0.0.1:'+port+'/'

async function check(browser,width,height){
  const mobile=width<600
  const ctx=await browser.newContext({viewport:{width,height},isMobile:mobile,hasTouch:mobile,serviceWorkers:'block'})
  ctx.setDefaultTimeout(16000)
  const errors=[]
  ctx.on('weberror',e=>errors.push(e.error().message))
  await ctx.route('**/*',r=>r.request().method()==='GET'&&r.request().url().startsWith(home)?r.continue():r.abort())
  const page=await ctx.newPage()
  try{
    for(const query of ['', '?demo=1', '?demo=1&country=USA&peer=JPN&metric=cpi_inflation&year=2025']){
      await page.goto(home+query)
      await page.locator('.app[data-page=story] .storyEvidence').waitFor()
      assert.equal(page.url(),home)
      assert.equal(await page.locator('dialog[open]').count(),0)
      if(mobile)await page.locator('header button.mobile').click()
      const menu=page.locator(mobile?'dialog.nav nav':'aside nav')
      await menu.locator('[data-view=story][aria-current=page]').waitFor()
      assert.ok(await menu.locator('[data-shortcut=comparison]').isVisible())
      assert.doesNotMatch(await menu.innerText(),/交互演示|Interactive demo/i)
      assert.equal(await page.locator('a[href*="demo="]').count(),0)
    }
    await page.goto(home+'?page=research&country=USA&demo=1')
    await page.locator('.studyHome').waitFor()
    assert.equal(page.url(),home+'?page=research&country=USA')
    await page.evaluate(()=>localStorage.setItem('macropulse.start.v3','research'))
    await page.goto(home+'?demo=1')
    await page.locator('.studyHome').waitFor()
    assert.equal(page.url(),home+'?page=research')
    assert.deepEqual(errors,[])
  }finally{await ctx.close()}
}

;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{
    await check(browser,1440,900)
    await check(browser,390,844)
    console.log('Desktop and mobile home, menus, old links and saved start preferences passed')
  }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1})
