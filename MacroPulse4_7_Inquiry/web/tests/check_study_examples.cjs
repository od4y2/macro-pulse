// Only the user can submit an example. Typed text never belongs in the URL or storage.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const {origin}=require('./continuity.cjs')

async function check(browser,width,height,locale,mode){
  const mobile=width<500
  const ctx=await browser.newContext({viewport:{width,height},hasTouch:mobile,isMobile:mobile,
    reducedMotion:'reduce',serviceWorkers:'block'})
  const marker='STUDY-DRAFT-EXAMPLE-312'
  try{
    await ctx.addInitScript(([locale,mode])=>{
      localStorage.setItem('macropulse.locale.v1',locale)
      localStorage.setItem('macropulse.theme.v1',mode)
    },[locale,mode])
    const errors=[],lookups=[]
    await ctx.route('**/*',route=>{
      const request=route.request(),url=new URL(request.url())
      if(url.origin!==origin||request.method()!=='GET'||decodeURIComponent(url.href).includes(marker)){
        errors.push('Unexpected request '+url.pathname)
        return route.abort()
      }
      if(['/api/comparison','/api/country'].includes(url.pathname))lookups.push(url.pathname)
      return route.continue()
    })
    const page=await ctx.newPage()
    page.on('pageerror',e=>errors.push(e.message))
    page.setDefaultTimeout(15000)
    const home=origin+'/?page=research&country=JPN'
    const field=page.locator('.studyHome input')
    const submit=page.locator('.studyHome .guideAsk button')
    const choose=async id=>{
      const button=page.locator('.studyPrompts [data-question='+id+']')
      if(mobile)await button.tap()
      else await button.press('Enter')
      assert.equal(await button.getAttribute('aria-pressed'),'true')
      assert.ok(await field.evaluate(el=>el===document.activeElement))
      assert.ok(await submit.isEnabled())
      assert.equal(page.url(),home)
    }
    await page.goto(home)
    await field.waitFor()
    await page.evaluate(()=>document.fonts.ready)
    await page.locator('.csvImport').waitFor()
    const actions=await page.locator('.localActions button').evaluateAll(items=>items.map(item=>{
      const {bottom,height}=item.getBoundingClientRect()
      return bottom<=innerHeight-(innerWidth<500?60:0)&&height>=44
    }))
    assert.deepEqual(actions,[true,true])
    if(process.env.MP4_OUTPUT)await page.screenshot({path:process.env.MP4_OUTPUT+'/lab-'+width+'.png',animations:'disabled'})
    const sizes=await page.locator('.studyPrompts button').evaluateAll(nodes=>
      nodes.map(n=>[n.clientWidth>=n.scrollWidth,n.getBoundingClientRect().height>=44]))
    assert.deepEqual(sizes,[[true,true],[true,true],[true,true]])
    if(locale==='en'&&mobile){
      const lines=await page.locator('[data-question=cross]').evaluate(n=>n.clientHeight/parseFloat(getComputedStyle(n).lineHeight))
      assert.ok(lines<4,'Cross-country pair fits three lines or fewer')
    }
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
    assert.ok(await submit.isDisabled())
    await choose('cross')
    assert.equal(await field.inputValue(),locale==='zh'?'中国的 CPI 和美国的政策利率是否同步？':'Do China’s CPI and the US policy rate move together?')
    await field.fill(locale==='zh'?'中国和美国的 CPI':'China and US CPI')
    assert.match(await page.locator('.studyPromptNote [role=status]').innerText(),
      locale==='zh'?/跨国比较.*中国.*美国.*CPI/:/Country comparison.*China.*United States.*CPI/)
    await field.fill('')
    await choose('jobs')
    assert.equal(await field.inputValue(),locale==='zh'?'美国2023年失业率是多少？':'What was the US unemployment rate in 2023?')
    await field.fill(marker)
    assert.equal(await page.locator('.studyPrompts button').count(),0)
    assert.ok(!await page.evaluate(m=>JSON.stringify([location.href,history.state,sessionStorage,localStorage]).includes(m),marker))
    await page.locator('.studyPromptNote button').click()
    assert.equal(await field.inputValue(),'')
    assert.ok(await submit.isDisabled())
    await choose('prices')
    const year=Number((await page.locator('.batchSummary time').getAttribute('datetime')).slice(0,4))
    const prices=locale==='zh'?'中国和日本过去十年通胀率谁高？':'Which had higher inflation over the past ten years, China or Japan?'
    assert.equal(await field.inputValue(),prices)
    await field.press('Enter')
    // The expandable editor also contains a chart link. Verify the primary action.
    const link=page.locator('.economyOffer .labActions > a.secondary[href*="page=comparison"]')
    await link.waitFor()
    const options=new URL(await link.getAttribute('href'),origin).searchParams
    assert.deepEqual(['country','peer','metric','cmp_from','cmp_through','range'].map(key=>options.get(key)),
      ['CHN','JPN','cpi_inflation',String(year-10),String(year-1),null])
    assert.equal(await page.locator('.guideAsk input').inputValue(),prices)
    assert.deepEqual(lookups,[])
    await page.goto(home)
    await choose('jobs')
    await submit.click()
    await page.locator('.indicatorChoice').waitFor()
    assert.equal(await page.locator('.studyGuide .labInputs select').first().inputValue(),'USA')
    assert.deepEqual(await page.locator('.studyGuide .labInputs input[type=number]').evaluateAll(nodes=>nodes.map(n=>n.value)),['2023','2023'])
    assert.deepEqual(lookups,[])
    await page.getByRole('button',{name:locale==='zh'?'确认并查看数据':'Confirm and view data',exact:true}).click()
    await page.locator('.indicatorValues').waitFor()
    assert.deepEqual(lookups,['/api/country'])
    assert.equal(new URL(page.url()).searchParams.get('measures'),'unemployment_rate')
    assert.deepEqual(errors,[])
    console.log(width,locale,mode,'editable examples, draft protection and confirmation passed')
  }finally{await ctx.close()}
}

;(async()=>{
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{
    for(const viewport of [[320,640,'en','dark'],[390,844,'zh','light'],[1440,900,'zh','dark'],[1024,768,'en','light']])
      if(!process.argv[3]||process.argv.slice(3).includes(String(viewport[0])))await check(browser,...viewport)
  }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
