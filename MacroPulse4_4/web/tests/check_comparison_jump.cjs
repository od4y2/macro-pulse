// node tests/check_comparison_jump.cjs <port> [screenshot-directory]
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const {origin,copied}=require('./continuity.cjs')
const output=process.argv[3]
const url=origin+'/?page=comparison&country=JPN&metric=cpi_inflation&range=5Y&peer=DEU'

async function pinnedPeriods(page){
  const at=s=>page.locator(s)
  const select=at('.cmp-result select').first()
  const range=at('.scope button')
  const bars=at('.cmp-result .cmp-pills button').nth(1)
  const pair=origin+'/?page=comparison&country=USA&peer=CHN&metric='
  for(const [href,key,value,annual] of [
    [url,'period','2023-01-01',false],
    [pair+'gdp_real_level&range=5Y','base','2022-01-01',false],
    [pair+'policy_rate_international&range=5Y','period','2023',true],
  ]){
    await page.goto(href)
    if(key==='period')await bars.click()
    if(annual)await at('.cmp-result input[type=checkbox]').first().check()
    const result=page.waitForResponse(r=>{
      const p=new URL(r.url())
      return p.pathname==='/api/comparison'&&p.searchParams.get(key)===value
    })
    await select.selectOption(value)
    const response=await result
    assert.equal(response.status(),200)
    const matrix=await response.json()
    const verify=async()=>{
      await select.waitFor()
      assert.equal(await select.inputValue(),value)
      const basis=JSON.parse(new URL(page.url()).searchParams.get('opt_basis'))
      assert.equal(basis[key],value)
      assert.equal(basis.annual,annual)
      if(annual)assert.ok(await at('.cmp-result input[type=checkbox]').first().isChecked())
      if(href===url){
        const {bars}=matrix
        const gap=Math.abs(bars[0].value-bars[1].value).toFixed(2)
        assert.equal(await at('.cmp-gap b').innerText(),gap+' 个百分点')
      }
    }
    await verify()
    const original=page.url(),entries=await page.evaluate(()=>history.length)
    await range.first().click()
    assert.equal(page.url(),original)
    assert.equal(await page.evaluate(()=>history.length),entries)
    await verify()
    const link=await copied(page)
    await range.nth(1).click()
    assert.ok(!new URL(page.url()).searchParams.has('opt_basis'))
    await page.goBack()
    await verify()
    await page.reload()
    await verify()
    await page.goto(link)
    await verify()
    console.log(page.viewportSize().width,key,value,await at('.cmp-gap b').innerText(),'repeat, back, reload and copy passed')
  }
  await page.goto(url+'&opt_basis=bad')
  await at('.cmp [role=alert] button').click()
  await at('.cmp-chart').waitFor()
  await page.goto(pair+'gdp_real_level&cmp_from=2019&cmp_through=2023')
  assert.match(await at('.cmp-coverage').innerText(),/5 个日历年 · 5 年有共同观测/)
  assert.ok(await bars.isDisabled())
  assert.match(await at('.cmp-gap b').innerText(),/ 点$/)
  const mask='**/api/comparison?*'
  await page.route(mask,async route=>{
    const response=await route.fetch()
    const matrix=await response.json()
    const cell=matrix.cells[1][2]
    Object.assign(cell,{value:null,indexed:null,state:'no_record'})
    await route.fulfill({response,json:matrix})
  })
  await page.reload()
  assert.match(await at('.cmp-coverage').innerText(),/5 个日历年 · 4 年有共同观测.*中国 缺 2021/)
  assert.ok(await bars.isDisabled())
  await page.unroute(mask)
}

async function phoneSurvey(page,lang){
  const width=page.viewportSize().width
  if(width===320)await page.setViewportSize({width,height:720})
  const group=['CHN','JPN','USA','BRA']
  const survey=new URLSearchParams({page:'comparison',country:'CHN',range:'10Y',
    metric:'account_ownership_pct',opt_group:JSON.stringify(group)})
  await page.goto(origin+'/?'+survey)
  const entries=page.locator('.cmp-legend button')
  await entries.first().waitFor()
  await page.evaluate(()=>document.fonts.ready)
  const bar=await page.locator('.phoneBar').boundingBox()
  const note=await page.locator('#cmp-survey-note').innerText()
  assert.match(note,/缺测年份未补值|gaps unfilled/)
  assert.equal(await entries.count(),group.length)
  for(const [i,iso] of group.entries()){
    const button=entries.nth(i)
    const label=(await button.innerText()).trim().replace(/\s+/g,' ')
    assert.ok(label.startsWith(iso))
    assert.equal(await page.getByRole('button',{name:label,exact:true}).count(),1)
    const {x,y,width:w,height:h}=await button.boundingBox()
    assert.ok(w>=44&&h>=44&&x>=0&&x+w<=width&&y>=0&&y+h<=bar.y,
      JSON.stringify({width,lang,iso,x,y,w,h,bar:bar.y}))
    await page.touchscreen.tap(x+w/2,y+h/2)
    await page.locator('.cmp-legend button[aria-pressed=true]').filter({hasText:iso}).waitFor()
  }
  assert.equal(await page.evaluate(()=>scrollY),0)
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width)
  const legend=await page.locator('.cmp-legend').boundingBox()
  console.log(width,lang,'four touch targets, legend bottom',legend.y+legend.height,'navigation',bar.y)
}

async function check(browser,width,height,lang,theme){
  const mobile=width<600
  const needsJump=width<=900||height<=720
  const ctx=await browser.newContext({viewport:{width,height},isMobile:mobile,hasTouch:mobile,serviceWorkers:'block'})
  let release
  const pause=new Promise(resolve=>{release=resolve})
  const errors=[],queries=[]
  try{
    await ctx.addInitScript(([locale,palette])=>{
      localStorage.setItem('macropulse.locale.v1',locale)
      localStorage.setItem('macropulse.theme.v1',palette)
      Object.defineProperty(navigator,'clipboard',{value:{writeText:async text=>{window.copiedLink=text}}})
    },[lang,theme])
    await ctx.route('**/*',async route=>{
      const req=route.request(),u=new URL(req.url())
      if(req.method()!=='GET'||u.origin!==origin){errors.push(u.pathname);return route.abort()}
      if(u.pathname==='/api/comparison'){
        queries.push(u.searchParams.get('countries'))
        if(queries.length===2)await pause
      }
      return route.continue()
    })
    const page=await ctx.newPage()
    page.setDefaultTimeout(12000)
    page.on('pageerror',e=>errors.push(e.message))
    const at=s=>page.locator(s)
    const shot=step=>output&&page.screenshot({path:output+'/compare-'+width+'-'+lang+'-'+step+'.png'})
    const activate=target=>mobile?target.tap():target.press('Enter')
    const forward=at('.cmp-choice .cmp-jump')
    const back=at('.cmp-result .cmp-jump')
    const chip=iso=>at('.cmp-choice .cmp-pills button').filter({hasText:iso})
    await page.goto(url)
    await at('.cmp-chart').waitFor()
    assert.equal(await page.evaluate(()=>scrollY),0,'Comparison should not scroll on entry')
    assert.match(await at('#cmp-choose').innerText(),/2.*5/)
    if(width===390){
      await page.evaluate(()=>document.fonts.ready)
      const controls=await at('button,select,input,summary,a').evaluateAll(nodes=>nodes.filter(node=>{
        const r=node.getBoundingClientRect()
        return r.width>0&&r.height>0&&r.top<innerHeight&&r.bottom>0
      }).length)
      const chart=(await at('.cmp-chart').boundingBox()).y
      console.log(width,lang,'controls',controls,'chart',chart)
      assert.ok(controls<=27&&chart<=545)
    }
    const picker=at('.cmp-toggle[aria-controls=cmp-countries]')
    assert.equal(await picker.getAttribute('aria-expanded'),String(!mobile))
    if(mobile){
      const initialLink=page.url()
      await activate(picker)
      await at('#cmp-countries').waitFor()
      assert.equal(page.url(),initialLink)
      assert.deepEqual(queries,['JPN,DEU'])
    }
    assert.equal(await forward.isVisible(),needsJump)
    assert.equal(await back.isVisible(),needsJump)
    assert.equal(await at('.cmp-summary .cmp-value').count(),2)
    assert.match(await at('.cmp-gap').innerText(),/个百分点|pp/)
    assert.match(await at('.cmp-summary').innerText(),/日本|Japan/)
    if(mobile){
      assert.ok(await at('.cmp-choice button').evaluateAll(buttons=>buttons.every(node=>{
        const r=node.getBoundingClientRect()
        return r.width>=44&&r.height>=44
      })))
      const box=await forward.boundingBox()
      assert.ok(box.y+box.height<=(await at('.phoneBar').boundingBox()).y)
    }
    await shot('choose')
    const southAfrica=chip('ZAF')
    assert.match(await southAfrica.getAttribute('aria-label'),/^ZAF /)
    await southAfrica.evaluate(b=>b.scrollIntoView({block:'center'}))
    const before=await southAfrica.boundingBox()
    await activate(southAfrica)
    await at('.cmp-choice .cmp-jump:disabled').waitFor({state:'attached'})
    assert.equal(await at('.cmp-chart').count(),0)
    assert.equal(await at('.cmp-presets button').count(),3)
    assert.equal(await at('.cmp-gap').count(),0)
    assert.ok(Math.abs((await southAfrica.boundingBox()).y-before.y)<2,'Choices shifted while loading')
    release()
    await at('.cmp-chart').waitFor()
    assert.match(await at('#cmp-choose').innerText(),/3.*5/)
    const original=await page.evaluate(()=>[location.href,history.length])
    assert.match(await at('.cmp-summary').innerText(),/最高|High/)
    if(needsJump){
      await activate(forward)
      await at('#cmp-results:focus').waitFor()
      assert.ok((await at('.cmp-chart').boundingBox()).y<height-80)
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width)
      await shot('results')
      await activate(back)
      await at(mobile?'#cmp-choose:focus':'#cmp-countries button:focus').waitFor()
      if(!mobile)assert.ok(await southAfrica.evaluate(n=>n===document.activeElement))
      assert.ok((await at('#cmp-choose').boundingBox()).y>=0)
    }
    assert.deepEqual(await page.evaluate(()=>[location.href,history.length]),original)
    assert.deepEqual(queries,['JPN,DEU','JPN,DEU,ZAF'])
    await activate(at('[data-action=clear]'))
    await at('.cmp > [role=status]').waitFor()
    assert.ok(await forward.isDisabled())
    assert.ok(await at('[data-action=clear]').isDisabled())
    assert.equal(await at('.cmp-result').count(),0)
    assert.equal(queries.length,2)
    await page.reload()
    await at('.cmp > [role=status]').waitFor()
    assert.equal(queries.length,2)
    await activate(chip('JPN'))
    await at('.cmp-chart').waitFor()
    assert.equal(await at('.cmp-legend span').count(),1)
    assert.equal(queries.length,3)
    await activate(at('[data-action=all]'))
    await at('.cmp-chart').waitFor()
    assert.equal(await at('.cmp-legend span').count(),10)
    await activate(at('[data-action=clear]'))
    await at('.cmp > [role=status]').waitFor()
    assert.equal(await at('.cmp-result').count(),0)
    await activate(at('[data-action=pair]'))
    await at('.cmp-chart').waitFor()
    await activate(at('.cmp-result .cmp-pills button').nth(1))
    const select=at('.cmp-result select')
    await select.selectOption({index:1})
    await at('.cmp-bars').waitFor()
    assert.equal(await at('.cmp-date b').innerText(),(await select.inputValue()).slice(0,4))
    const basis=page.url(),count=queries.length
    await activate(at('[data-action=pair]'))
    assert.equal(page.url(),basis)
    assert.equal(queries.length,count)
    await page.goto(origin+'/?page=comparison&country=USA&peer=JPN&metric=policy_rate&range=5Y')
    await at('#cmp-missing').waitFor()
    assert.match(await at('#cmp-missing').innerText(),/JPN/)
    assert.equal(await chip('JPN').getAttribute('aria-pressed'),'true')
    assert.equal(await chip('JPN').getAttribute('aria-describedby'),'cmp-missing')
    assert.equal(await at('[data-action=pair],.cmp-gap').count(),0)
    // Each economy may have a different survey year. The real observations
    // are the oracle, even when the last grid column is completely empty.
    const members=['BRA','CHN','DEU','GBR','KOR','MEX','USA','ZAF']
    const survey=new URLSearchParams({page:'comparison',country:'CHN',range:'10Y',
      metric:'account_ownership_pct',opt_group:JSON.stringify(members)})
    const [response]=await Promise.all([
      page.waitForResponse(r=>new URL(r.url()).pathname==='/api/comparison'),
      page.goto(origin+'/?'+survey),
    ])
    const {cells,periods,common}=await response.json()
    const observed=periods.filter((_,i)=>cells.some(row=>row[i].value!=null))
    await at('.cmp-legend button').first().waitFor()
    const slider=at('.cmp-inspect input')
    const expected=common.at(-1)??observed.at(-1)
    assert.equal(await slider.getAttribute('aria-valuetext'),expected.slice(0,4))
    assert.equal(await slider.getAttribute('max'),String(observed.length-1))
    const points=cells.flat().filter(c=>c.value!=null).length
    assert.equal(await at('.cmp-chart circle').count(),points)
    assert.ok(await at('.cmp-bridge[stroke-dasharray][pointer-events=none]').count()>0)
    const grid=await at('.cmp-grid').innerText(),requests=queries.length
    await activate(at('.cmp-legend button').first())
    assert.equal(await at('.cmp-chart [data-series=BRA]').getAttribute('opacity'),'1')
    assert.notEqual(await at('.cmp-chart [data-series=MEX]').getAttribute('opacity'),'1')
    await at('.cmp-survey input').uncheck()
    assert.equal(await at('.cmp-bridge').count(),0)
    assert.equal(await at('.cmp-chart circle').count(),points)
    assert.equal(await at('.cmp-grid').innerText(),grid)
    assert.equal(queries.length,requests)
    if(mobile){
      await phoneSurvey(page,lang)
      await shot('survey')
    }
    if(lang==='zh')await pinnedPeriods(page)
    assert.deepEqual(errors,[])
    console.log(width,lang,theme,'stable choices, result jump, return focus, empty group, missing coverage and survey years OK')
  }finally{
    release()
    await ctx.close()
  }
}

;(async()=>{
  const browser=await chromium.launch({channel:'chrome',args:['--disable-background-networking']})
  try{
    for(const options of [[320,640,'zh','light'],[320,640,'en','dark'],[390,844,'zh','light'],[1440,900,'zh','light'],[1280,690,'en','dark']])
      await check(browser,...options)
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
