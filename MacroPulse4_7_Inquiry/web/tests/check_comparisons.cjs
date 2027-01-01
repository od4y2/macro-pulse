// node tests/check_comparisons.cjs [port] [screenshot-directory]
const assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const origin='http://127.0.0.1:'+Number(process.argv[2]??5188)
const screenshots=process.argv[3]
const plan={mode:'time_series',x:'cpi_inflation',y:'health_expenditure_pct_gdp',
  tx:'level',ty:'level',lag:'0',annual:'',end:'2023-12-31'}
const study=options=>origin+'/?'+new URLSearchParams({
  page:'research',country:'JPN',opt_study:JSON.stringify({...plan,...options}),fromPair:'1',
})

async function localPage(browser,errors,width,hasTouch=false){
  const context=await browser.newContext({viewport:{width,height:940},hasTouch})
  const page=await context.newPage()
  page.on('pageerror',error=>errors.push(error.message))
  page.setDefaultTimeout(12000)
  await context.route('**/*',route=>{
    const request=route.request(),url=new URL(request.url())
    if(url.origin!==origin || request.method()!=='GET' || /[\u4e00-\u9fff]/.test(decodeURIComponent(url.search))){
      errors.push('Unexpected request '+url.pathname)
      return route.abort()
    }
    return route.continue()
  })
  return page
}

const health=['CPI 涨幅','卫生支出占 GDP 比重']
const previousYear=[...health,'前一年','0.68','个百分点']
const periodsHelp=[
  ['2000–2007','0.48'],['2008–2019','0.21'],['2020–2023','0.15','低'],
].map(terms=>[...health,...terms,'个百分点'])

async function verifyTip(page,trigger,terms){
  const tip=page.getByRole('tooltip')
  await tip.waitFor()
  const id=await tip.getAttribute('id')
  assert.ok(id && (await trigger.getAttribute('aria-describedby'))?.split(/\s+/).includes(id))
  const text=await tip.innerText()
  for(const term of terms){
    if(term instanceof RegExp)assert.match(text,term)
    else assert.ok(text.includes(term),term+' missing in '+text)
  }
  assert.ok(await tip.evaluate(el=>{
    const r=el.getBoundingClientRect()
    return r.left>=0 && r.right<=innerWidth && r.top>=0 && r.bottom<=innerHeight
  }),'Tooltip outside viewport')
  assert.ok(await tip.evaluate(el=>{
    const r=el.getBoundingClientRect()
    return el.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2))
  }),'Tooltip clipped or covered')
  return text
}

async function rowHelp(page,panel,index,terms,{touch=false,capture}={}){
  const row=panel.locator('.estimateRow').nth(index)
  const trigger=touch?row.getByRole('button',{name:'什么是斜率？',exact:true}):row.locator('.estimateSlope button:visible')
  await panel.evaluate(el=>el.scrollIntoView({block:'center'}))
  if(touch)await trigger.tap()
  else await trigger.hover()
  const text=await verifyTip(page,trigger,terms)
  const plot=page.getByRole('tooltip').locator('.slopePlot')
  const n=Number((await row.locator('.estimateN').innerText()).match(/\d+/)[0])
  assert.equal(await plot.locator('circle').count(),n)
  assert.equal(await plot.locator('line').count(),1)
  if(!touch)assert.ok(await panel.locator('.estimateSlope button').evaluateAll(buttons=>buttons.every(b=>{
    const r=b.getBoundingClientRect()
    return b.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2))
  })),'A slope preview covered another slope')
  if(screenshots && capture)await panel.screenshot({path:screenshots+'/'+capture+'.png'})
  if(touch)await page.touchscreen.tap(3,470)
  else await page.mouse.move(3,470)
  await page.getByRole('tooltip').waitFor({state:'hidden'})
  return text
}

async function checkHelp(page,panel,touch){
  const tip=page.getByRole('tooltip')
  const slope=panel.getByRole('button',{name:'什么是斜率？',exact:true}).first()
  const interval=panel.getByRole('button',{name:'什么是 95% 置信区间？',exact:true}).first()
  const slopeTerms=touch?periodsHelp[0]:[...health,'拟合','0.71','0.68','前一年']
  const shown=trigger=>verifyTip(page,trigger,trigger===interval?[/包[含括]\s*0/]:slopeTerms)
  await panel.evaluate(el=>el.scrollIntoView({block:'center'}))
  if(touch)await slope.tap()
  else await interval.hover()
  await shown(touch?slope:interval)
  if(screenshots)await panel.screenshot({path:screenshots+(touch?'/periods-slope-320.png':'/lags-interval-1440.png')})
  if(touch)await page.touchscreen.tap(3,470)
  else await page.mouse.move(3,470)
  await tip.waitFor({state:'hidden'})
  if(touch){
    await interval.tap()
    await shown(interval)
    if(screenshots)await panel.screenshot({path:screenshots+'/periods-interval-320.png'})
    await interval.tap()
    await tip.waitFor({state:'hidden'})
  }else{
    await interval.focus()
    await page.keyboard.press('Shift+Tab')
    await shown(slope)
    if(screenshots)await panel.screenshot({path:screenshots+'/lags-slope-1440.png'})
    await page.keyboard.press('Escape')
    await tip.waitFor({state:'hidden'})
    assert.ok(await slope.evaluate(el=>el===document.activeElement))
    await page.keyboard.press('Enter')
    await shown(slope)
    await interval.hover()
    await shown(interval)
    await page.mouse.move(3,470)
    await tip.waitFor({state:'hidden'})
  }
}

async function journey(browser){
  const errors=[]
  const page=await localPage(browser,errors,1440)
  const lags=page.locator('#study-lags'),periods=page.locator('#study-periods')
  const lagRows=lags.locator('.estimateRow'),periodRows=periods.locator('.estimateRow')
  const counts=async()=> (await periodRows.locator('.estimateN').allInnerTexts()).map(n=>Number(n.match(/\d+/)?.[0]))
  const click=(panel,name)=>panel.getByRole('button',{name,exact:true}).click()
  async function estimates(bounds){
    const rows=await lagRows.allInnerTexts()
    assert.equal(rows.length,2)
    assert.match(await lags.innerText(),/95\s*%/)
    for(const [i,row] of rows.entries()){
      const values=row.replaceAll('−','-').match(/-?\d+\.\d+/g)
      for(const value of [i?'0.68':'0.71',...bounds[i]]){
        assert.ok(values?.includes(value),value+' missing in '+row)
      }
    }
  }
  await page.goto(study())
  assert.equal(await lags.locator('[name=other]').inputValue(),'1')
  assert.ok(await lags.locator('[name=common]').isChecked())
  const sample=await page.locator('.labFit code').first().innerText()
  await click(lags,'比较滞后')
  await lagRows.nth(1).waitFor()
  await estimates([['0.24','1.18'],['0.04','1.32']])
  assert.equal(await periodRows.count(),3)
  assert.deepEqual(await counts(),[8,12,4])
  assert.match(await periodRows.first().innerText(),/2000\s*[–-]\s*2007/)
  assert.match(await lags.innerText(),/经典区间包含 0，HAC 区间不包含/)
  assert.match(await lags.innerText(),/平均高约 0\.71 个百分点/)
  assert.match(await periods.innerText(),/无法断定关系反转/)
  for(const width of [1440,768,390,320]){
    await page.setViewportSize({width,height:940})
    await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))
    for(const [name,panel] of Object.entries({lags,periods})){
      const overflow=await panel.evaluate(el=>[el,...el.querySelectorAll('.estimateRow,form,button')]
        .filter(n=>n.clientWidth && n.scrollWidth>n.clientWidth+1).map(n=>n.id||n.className||n.tagName))
      assert.deepEqual(overflow,[],name+' at '+width)
      if(screenshots)await panel.screenshot({path:screenshots+'/'+name+'-'+width+'.png'})
    }
  }
  await page.setViewportSize({width:1440,height:940})
  await checkHelp(page,lags,false)
  await rowHelp(page,lags,0,[...health,'同年','0.71','个百分点'],{capture:'lags-same-year-1440'})
  await rowHelp(page,lags,1,previousYear,{capture:'lags-prior-year-1440'})
  await rowHelp(page,periods,2,periodsHelp[2])
  const mobile=await localPage(browser,errors,320,true)
  await mobile.goto(page.url())
  await mobile.locator('#study-next:focus').waitFor()
  await checkHelp(mobile,mobile.locator('#study-periods'),true)
  for(const i of [1,2])await rowHelp(mobile,mobile.locator('#study-periods'),i,periodsHelp[i],{touch:true})
  await rowHelp(mobile,mobile.locator('#study-lags'),0,[...health,/同年|当年|同期/,'0.71','个百分点'],{touch:true})
  await rowHelp(mobile,mobile.locator('#study-lags'),1,previousYear,{touch:true})
  await mobile.context().close()
  await click(lags,'经典')
  await estimates([['0.13','1.29'],['-0.04','1.40']])
  const stats=lags.locator('details.statDetails')
  await stats.locator(':scope > summary').click()
  assert.ok(await stats.evaluate(el=>el.open))
  for(const panel of [lags,periods])assert.doesNotMatch(await panel.innerText(),/\d+\.\d{6,}/)
  const raw=stats.getByLabel('显示原始精度和完整编号')
  await raw.check()
  assert.match(await stats.innerText(),/0\.7117574396/)
  await raw.uncheck()
  assert.doesNotMatch(await stats.innerText(),/0\.7117574396/)
  await lags.locator('[name=other]').fill('0')
  await lags.locator('[role=alert]').waitFor()
  assert.ok(await lags.getByRole('button',{name:'比较滞后'}).isDisabled())

  await click(periods,'按样本三等分')
  await periodRows.nth(1).locator('.estimateN').filter({hasText:/\b8\b/}).waitFor()
  assert.deepEqual(await counts(),[8,8,8])
  assert.equal(await page.locator('.labFit code').first().innerText(),sample)
  const edit=periods.locator('details.editPeriods')
  await edit.locator(':scope > summary').click()
  await edit.locator('[name=s0]').fill('2008')
  await edit.locator('[name=e0]').fill('2007')
  await periods.locator('[role=alert]').waitFor()
  await edit.locator('[name=s0]').fill('2001')
  await edit.locator('button').click()
  await periodRows.first().filter({hasText:'2001–2007'}).waitFor()
  assert.deepEqual(await counts(),[7,8,8])
  assert.equal(await lagRows.count(),2)

  await page.goto(study({y:'youth_unemployment_rate',tx:'pp_change',ty:'pp_change'}))
  await page.locator('#study-next:focus').waitFor()
  const youth=await rowHelp(page,lags,0,['CPI 涨幅','青年失业率',/变化|变动/,'个百分点','0.31'])
  assert.doesNotMatch(youth,/卫生支出/)

  // Two pairs can yield a perfect fit but no confidence interval.
  await page.goto(study({windows:'1990-1995,2002-2002,2022-2023',other:'120',common:'1'}))
  await periodRows.nth(2).waitFor()
  assert.deepEqual(await counts(),[0,1,2])
  assert.doesNotMatch((await periodRows.allInnerTexts()).join(' '),/NaN|Infinity|\d+\.\d+/)
  assert.doesNotMatch(await lags.innerText(),/NaN|Infinity|0\.71/)
  await page.goto(study({lag:'1',end:'2018-12-31'}))
  await periods.locator('[role=status]').waitFor()
  await click(periods,'按样本三等分')
  await periodRows.last().waitFor()
  assert.equal((await counts()).reduce((a,b)=>a+b),19)
  await page.getByRole('button',{name:'English',exact:true}).click()
  await page.getByRole('button',{name:'Dark theme',exact:true}).click()
  assert.equal(await lags.getByLabel('Second lag').inputValue(),'0')
  assert.ok(await lags.getByLabel('Common Y dates').isChecked())
  await click(lags,'Compare lags')
  await lagRows.nth(1).waitFor()
  assert.match(await lagRows.last().innerText(),/Same year/)
  await page.setViewportSize({width:320,height:940})
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  if(screenshots)await lags.screenshot({path:screenshots+'/english-dark-320.png'})
  assert.deepEqual(errors,[])
  await page.context().close()
  console.log('Verified Japan lag intervals, period estimates, precision, help tooltips, validation, both languages and four viewport widths at',origin)
}

;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{await journey(browser)}finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
