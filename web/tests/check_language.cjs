// Use a disposable Chrome profile and the local workspace only.
const assert = require('node:assert/strict')
const { chromium } = require('playwright-core')

async function check(browser,port) {
  const base='http://127.0.0.1:'+Number(port)+'/'
  const ctx=await browser.newContext({viewport:{width:1440,height:900}})
  const errors=[]
  await ctx.route('**/*',route=>{
    if(route.request().url().startsWith(base))return route.continue()
    errors.push('Unexpected external request')
    return route.abort()
  })
  const page=await ctx.newPage()
  page.on('pageerror',e=>errors.push(e.message))
  page.setDefaultTimeout(10000)
  const at=selector=>page.locator(selector)
  const choose=async lang=>{
    const before=page.url()
    const button=at('.languageSwitch button[lang="'+lang+'"]')
    await button.click()
    await at('html[lang="'+lang+'"]').waitFor()
    assert.equal(await button.getAttribute('aria-pressed'),'true')
    assert.equal(page.url(),before)
  }
  const sidebar=async zh=>{
    const text=await at('aside').innerText()
    assert.match(text,zh?/工作台/:/WORKSPACE/i)
    assert.match(text,zh?/关注列表/:/WATCHLIST/i)
    assert.match(text,zh?/美国/:/United States/)
    const brief=zh?'每日宏观观察':'Daily Macro Brief'
    const entry={name:brief,exact:true}
    assert.equal(await at('aside nav').getByRole('button',entry).count(),1)
    assert.equal(await at('header').getByRole('button',entry).count(),0)
    assert.doesNotMatch(text,/数据表|来源与说明|经典版工作台|Data table|Sources & notes|Classic workspace/i)
    assert.doesNotMatch(text,zh?/overview|watchlist|Japan|Daily Macro Brief/i:/[\u4e00-\u9fff]/)
  }
  const widths=async()=>{
    for(const width of [1120,901,768,600,390,320]){
      await page.setViewportSize({width,height:860})
      await page.evaluate(()=>document.fonts.ready)
      await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>requestAnimationFrame(()=>done())))))
      const clipped=await page.evaluate(()=>{
        const bad=[...document.querySelectorAll('header,header button,.daily,.bulletin,.dailyQuiet,.dailyReading,.dailyTabs,.tile,.languageSwitch,.libraryFilters,.leadFoot,.issuePicker')].filter(e=>e.clientWidth>0&&e.scrollWidth>e.clientWidth+3).map(e=>e.className)
        if(document.documentElement.scrollWidth>innerWidth)bad.push('page')
        const buttons=[...document.querySelectorAll('header button')].map(e=>e.getBoundingClientRect()).filter(r=>r.width>0).sort((a,b)=>a.x-b.x)
        if(buttons.some((r,i)=>r.x<0||r.right>innerWidth+1||(i>0&&r.x<buttons[i-1].right-1)))bad.push('buttons')
        return bad
      })
      assert.deepEqual(clipped,[],width+'px '+await page.title()+' '+clipped.join(', '))
    }
    await page.setViewportSize({width:1440,height:900})
  }
  const route=base+'?country=JPN&metric=cpi_inflation&range=5Y'
  await page.goto(route)
  await at('.plot svg').waitFor()
  await sidebar(true)
  for(const name of ['数据表','来源与说明']){
    const trigger=at('.leadFoot').getByRole('button',{name,exact:true})
    await trigger.click()
    await at('dialog .details').waitFor()
    assert.equal(await at('dialog .tabs button[aria-pressed=true]').innerText(),name)
    assert.equal(page.url(),route)
    await page.keyboard.press('Escape')
    await at('dialog').waitFor({state:'detached'})
  }
  await widths()
  await choose('en')
  await sidebar(false)
  await at('h1 button').click()
  for(const name of ['美国','United States','USA']){
    await at('dialog input').fill(name)
    assert.match(await at('dialog .picker').innerText(),/United States/)
  }
  await page.keyboard.press('Escape')
  await at('aside nav').getByRole('button',{name:'Daily Macro Brief'}).click()
  await at('.bulletin, .dailyQuiet').waitFor()
  await sidebar(false)
  assert.match(await page.title(),/Daily Macro Brief/)
  assert.equal(ctx.pages().length,1)
  await widths()
  await page.reload()
  await at('.bulletin, .dailyQuiet').waitFor()
  await sidebar(false)
  const edition=await at('.issuePicker select').inputValue()
  const heading=await at(':is(.bulletin,.dailyQuiet) h2').textContent()
  await at('.newsAll, .dailyReadingsHead button').click()
  const region=at('.library select').first()
  const item=await region.locator('option').nth(1).getAttribute('value')
  await region.selectOption({value:item})
  const query=(await at('.libraryRow time').first().textContent()).trim()
  await at('.library input').fill(query)
  const count=await at('.libraryRow').count()
  assert.ok(count>0)
  await choose('zh-CN')
  await sidebar(true)
  assert.equal(await at('.library input').inputValue(),query)
  assert.equal(await region.inputValue(),item)
  assert.equal(await at('.libraryRow').count(),count)
  assert.equal(await at('.issuePicker select').inputValue(),edition)
  await choose('en')
  assert.equal(await at(':is(.bulletin,.dailyQuiet) h2').textContent(),heading)
  await widths()
  await at('header').getByRole('button',{name:'Back to overview'}).click()
  await at('.plot svg').waitFor()
  await sidebar(false)
  assert.equal(await at('h1').innerText(),'Japan')
  assert.equal(await at('.interval button[aria-pressed=true]').innerText(),'5Y')
  assert.equal(new URL(page.url()).searchParams.get('metric'),'cpi_inflation')
  await choose('zh-CN')
  await page.setViewportSize({width:320,height:740})
  await at('header button.mobile').click()
  assert.match(await at('dialog nav').first().innerText(),/每日宏观观察/)
  await page.keyboard.press('Escape')
  assert.deepEqual(errors,[])
  await ctx.close()
  console.log(port,'language, sidebar, search, archive filters, refresh, return and mobile passed')
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{
    for(const port of process.argv.length>2?process.argv.slice(2):[5174])await check(browser,port)
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
