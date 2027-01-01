// Run from web against the supplied loopback-only workspace port.
const assert = require('node:assert/strict')
const {mkdir, readFile} = require('node:fs/promises')
const {resolve} = require('node:path')
const {chromium} = require('playwright-core')

const port = Number(process.argv[2])
assert.ok(Number.isInteger(port) && port >= 1 && port <= 65535, 'Supply the workspace port')
const origin = 'http://127.0.0.1:' + port
const story = '/?story=jobs&country=CHN&year=2023'
const direct = '/?page=research&guide=1&country=CHN&laborYear=2023&laborMethod=1'
const output = process.argv[3]?resolve(process.argv[3]):resolve('../logs/mp3',process.env.MP3_CANDIDATE==='1'?'P6':'.')
const desktop = {width:1440,height:900}
const exposures = 'macropulse.seen.v1.CHN.2022–2023'
const sourceCodes = ['SL.UEM.TOTL.ZS','SL.UEM.1524.ZS']

async function localPage(browser, options) {
  const context = await browser.newContext({serviceWorkers:'block',acceptDownloads:true,...options})
  const errors = []
  await context.route('**/*', route => {
    const request = route.request()
    const url = new URL(request.url())
    if ((url.origin === origin && request.method() === 'GET') ||
        ['about:','blob:','data:'].includes(url.protocol)) return route.continue()
    errors.push(request.method() + ' ' + url.href)
    return route.abort()
  })
  const page = await context.newPage()
  page.setDefaultTimeout(14000)
  page.on('pageerror', error => errors.push(error.message))
  return {context,page,errors}
}

async function settled(page) {
  await page.evaluate(async () => {
    await document.fonts.ready
    await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))
  })
}

async function noOverflow(page, label) {
  await settled(page)
  const widths = await page.evaluate(() => {
    const viewport = document.documentElement.clientWidth
    return {
      viewport,
      page:document.documentElement.scrollWidth,
      clipped:[...document.querySelectorAll('.storyCopy h1,.storyEvidence table,.laborFigureControl,.guideResult table')]
        .filter(el => el.clientWidth && el.scrollWidth > el.clientWidth + 3)
        .map(el => el.className || el.tagName),
    }
  })
  assert.ok(widths.page <= widths.viewport + 1, label + ': ' + JSON.stringify(widths))
  assert.deepEqual(widths.clipped, [], label + ' clipped content')
}

async function screenshot(page, name) {
  await noOverflow(page, name)
  await page.screenshot({path:resolve(output, name),animations:'disabled'})
}

function labor(page, country, year) {
  return page.waitForResponse(response => {
    const url = new URL(response.url())
    return url.origin === origin && url.pathname === '/api/labor' &&
      url.searchParams.get('country') === country && url.searchParams.get('year') === String(year)
  }).then(response => {
    assert.ok(response.ok(), 'Labor response: ' + response.status())
    return response.json()
  })
}

async function evidence(page, expected) {
  const box = page.locator('.storyEvidence')
  const expectedValues = expected.inputs.map(row => Number(row.value.toPrecision(8)) + '%')
  await page.waitForFunction(values => {
    const cells = [...document.querySelectorAll('.storyEvidence tbody td')]
    return cells.length === values.length && cells.every((cell,index) => cell.textContent === values[index])
  },expectedValues)
  assert.equal(await box.locator('tbody td').count(), 4)
  assert.deepEqual(await box.locator('a').evaluateAll(links => links.map(link => link.href)),
    sourceCodes.map(code => 'https://data.worldbank.org/indicator/' + code))
  assert.ok((await page.locator('.storyStamp').innerText()).includes(expected.inputs[0].vintage))
}

async function desktopJourney(browser) {
  const {context,page,errors} = await localPage(browser,{viewport:desktop,colorScheme:'light'})
  try {
    const initial = labor(page,'CHN',2023)
    await page.goto(origin + story)
    const first = await initial
    assert.deepEqual(first.issues, [])
    await evidence(page, first)
    assert.equal(await page.locator('html').getAttribute('lang'),'zh-CN')
    assert.equal(await page.locator('.themeSwitch').getAttribute('aria-pressed'),'false')
    await screenshot(page,'A-desktop.png')

    const range = page.getByRole('slider',{name:'选择结束年份'})
    const earlier = labor(page,'CHN',2022)
    await range.focus()
    await range.press('ArrowLeft')
    const previous = await earlier
    await evidence(page, previous)
    assert.equal(await range.inputValue(),'2022')
    assert.equal(await range.getAttribute('aria-valuetext'),'2021 至 2022 年')
    assert.equal(new URL(page.url()).searchParams.get('year'),'2022')

    const country = page.getByRole('combobox',{name:'选择经济体'})
    const us = labor(page,'USA',2022)
    await country.selectOption('USA')
    await evidence(page, await us)
    assert.equal(new URL(page.url()).searchParams.get('country'),'USA')
    const current=page.locator('aside nav [aria-current=page]')
    assert.equal(await current.innerText(),'首页 · 就业专题')
    await page.locator('aside nav [data-view=daily]').click()
    await page.locator('.dailyTabs').waitFor()
    await page.reload()
    await page.locator('aside nav [data-view=story]').click()
    await page.locator('.storyEvidence').waitFor()
    assert.equal(new URL(page.url()).search,'?story=jobs&country=USA&year=2022')
    assert.equal(await country.inputValue(),'USA')
    assert.equal(await range.inputValue(),'2022')
    await page.locator('aside nav [data-view=overview]').click()
    await page.locator('.plot svg').first().waitFor()
    await page.setViewportSize({width:1024,height:768})
    assert.equal(await page.locator('header :is(.brand,.headerHome):visible').count(),1)
    assert.ok(await page.locator('header .headerHome').isVisible())
    await page.setViewportSize(desktop)
    await page.locator('header .railToggle').click()
    await page.locator('header .headerHome').click()
    await page.locator('.storyEvidence').waitFor()
    assert.equal(await range.inputValue(),'2022')
    await page.locator('header .railToggle').click()
    const china = labor(page,'CHN',2022)
    await country.selectOption('CHN')
    await evidence(page, await china)
    const defaultYear = labor(page,'CHN',2023)
    await range.press('ArrowRight')
    await evidence(page, await defaultYear)

    const cta = page.getByRole('link',{name:'核对失业率差距'})
    assert.equal(await cta.getAttribute('href'),direct.slice(1) + '&fromStory=jobs')
    const viaStory = labor(page,'CHN',2023)
    await cta.click()
    const checked = await viaStory
    await page.locator('.guideResult table').waitFor()
    assert.equal(await page.locator('.labInputs button.labPrimary').count(),0)
    const chart=page.locator('.labFigure')
    assert.equal(await chart.isVisible(),false)
    await page.setViewportSize({width:390,height:844})
    await noOverflow(page,'mobile verification from story')
    console.log('Verification layout',await page.locator('.guideResult table').evaluate(t=>[location.search,t.getBoundingClientRect().bottom,innerHeight]))
    assert.equal(await page.locator('.chartDesk').count(),0,'Research must not retain a chart from another page')
    await page.screenshot({path:resolve(output,'via-story.png'),animations:'disabled'})
    assert.ok(await page.locator('.guideResult table').evaluate(table=>table.getBoundingClientRect().bottom<=innerHeight),
      'The comparison should fit in the first mobile viewport')
    await page.setViewportSize(desktop)
    const revealChart=page.locator('.storyChartReview summary')
    await revealChart.focus()
    await revealChart.press('Enter')
    await chart.waitFor()
    await revealChart.press('Enter')
    await chart.waitFor({state:'hidden'})
    const baseline = await context.newPage()
    const viaDirect = labor(baseline,'CHN',2023)
    await baseline.goto(origin + direct)
    await baseline.locator('.guideResult table').waitFor()
    assert.ok(await baseline.locator('.labFigure').isVisible())
    const control = await viaDirect
    for (const key of ['country','year','batch_id','method','inputs','changes','gaps','direction']) {
      assert.deepEqual(checked[key],control[key],key)
      assert.deepEqual(checked[key],first[key],key)
    }
    assert.equal(await page.locator('.guideResult table').innerText(),
      await baseline.locator('.guideResult table').innerText())
    await baseline.close()
    await page.locator('.guideResult .laborSource summary').click()
    assert.equal(await page.locator('.guideInputs > div').count(),4)
    const saved = page.waitForEvent('download')
    await page.locator('.guideResult button').filter({hasText:'JSON'}).click()
    const downloaded = await saved
    assert.equal(downloaded.suggestedFilename(),'macropulse-labor-CHN-2023.json')
    const contents = JSON.parse(await readFile(await downloaded.path(),'utf8'))
    assert.deepEqual(contents.inputs,first.inputs)
    assert.deepEqual(contents.changes,first.changes)
    await page.getByRole('button',{name:'保存研究方案',exact:true}).click()
    await page.locator('.guideResult [role=status]').filter({hasText:'已保存'}).waitFor()
    const labYear = page.getByRole('spinbutton',{name:'结束年份'})
    await labYear.fill('2022')
    assert.equal(await page.locator('.guideResult table').count(),0)
    const changed = labor(page,'CHN',2022)
    await page.getByRole('button',{name:'确认并核对'}).click()
    await changed
    await page.locator('.guideResult table').waitFor()
    assert.equal(new URL(page.url()).searchParams.get('fromStory'),'jobs')
    await page.getByRole('link',{name:'返回就业专题'}).click()
    await page.locator('.storyEvidence').waitFor()
    assert.equal(new URL(page.url()).searchParams.get('year'),'2022')
    await noOverflow(page,'desktop return')

    // Force a missing youth cell with the same local API contract.
    await page.route(url => url.origin === origin && url.pathname === '/api/labor' &&
      url.searchParams.get('country') === 'CHN' && url.searchParams.get('year') === '2025',
    route => route.fulfill({json:{...first,year:2025,inputs:[],issues:[
      {indicator_id:'youth_unemployment_rate',period:'2025-01-01',reason:'missing'},
    ]}}))
    await range.press('End')
    await page.locator('.storyPlot [role=alert]').waitFor()
    assert.match(await page.locator('.storyPlot [role=alert]').innerText(),/没有用其他年份补齐/)
    assert.equal(await page.locator('.storyEvidence,.laborFigureBand').count(),0)
    assert.equal(await page.locator('.storyPlot [role=alert] a').getAttribute('href'),story.slice(1))
    await noOverflow(page,'desktop missing observation')
    await page.goto(origin+'/')
    await page.locator('header button.search').click()
    await page.locator('.picker input').fill('就业专题')
    await page.locator('.picker input').press('Enter')
    await page.locator('.storyEvidence').waitFor()
    await page.locator('.startPref input').check()
    await page.goto(origin+'/')
    await page.locator('[data-page=research] .startPref input').uncheck()
    await page.goto(origin+'/?daily=1')
    await page.locator('.dailyStudy').click()
    await page.locator('.storyEvidence').waitFor()
    assert.deepEqual(errors,[])
  } finally {
    await context.close()
  }
}

async function mobileShot(browser) {
  const {context,page,errors} = await localPage(browser,{
    viewport:{width:390,height:844},isMobile:true,hasTouch:true,locale:'en-US',
    colorScheme:'dark',reducedMotion:'reduce',
  })
  try {
    await context.addInitScript(() => {
      localStorage.setItem('macropulse.locale.v1','en')
      localStorage.setItem('macropulse.theme.v1','dark')
    })
    await page.goto(origin + story)
    await page.getByRole('heading',{name:'Values and sources'}).waitFor()
    assert.equal(await page.locator('html').getAttribute('lang'),'en')
    assert.equal(await page.locator('.themeSwitch').getAttribute('aria-pressed'),'true')
    assert.ok(await page.evaluate(() => matchMedia('(prefers-reduced-motion: reduce)').matches))
    await screenshot(page,'A-mobile.png')
    const previous=labor(page,'CHN',2022)
    const range=page.getByRole('slider')
    const rect=await range.boundingBox()
    const target=await range.evaluate(el=>(2022-Number(el.min))/(Number(el.max)-Number(el.min)))
    await page.touchscreen.tap(rect.x+8+(rect.width-16)*target,rect.y+rect.height/2)
    await evidence(page,await previous)
    await page.locator('header button.mobile').tap()
    await page.locator('dialog nav [data-view=research]').tap()
    await page.locator('[data-page=research] .startPref').waitFor()
    const homeLink=page.locator('header .headerHome')
    assert.match(await homeLink.getAttribute('href'),/year=2022/)
    await homeLink.tap()
    await page.locator('.storyEvidence').waitFor()
    assert.equal(await range.inputValue(),'2022')
    assert.equal(await page.locator('.themeSwitch').getAttribute('aria-pressed'),'true')
    await noOverflow(page,'mobile return')
    assert.deepEqual(errors,[])
  } finally {
    await context.close()
  }
}

async function partialShot(browser) {
  const {context,page,errors} = await localPage(browser,{viewport:desktop,colorScheme:'light'})
  try {
    await page.goto(origin + story + '&layout=partial')
    const reveal = page.getByRole('button',{name:'展开青年数据'})
    await reveal.waitFor()
    assert.equal(await page.locator('[data-series="headline"] .laborFigureValue').count(),2)
    assert.equal(await page.locator('[data-series="youth"] .laborFigureValue,.storyEvidence').count(),0)
    assert.equal(await page.evaluate(key => localStorage.getItem(key),exposures),null)
    await screenshot(page,'A-partial.png')
    await reveal.click()
    await page.locator('.storyEvidence').waitFor()
    assert.equal(await page.locator('[data-series="youth"] .laborFigureValue').count(),2)
    await page.waitForFunction(key => localStorage.getItem(key),exposures)
    await noOverflow(page,'partial reveal')
    assert.deepEqual(errors,[])
  } finally {
    await context.close()
  }
}

async function firstReading(browser,viewport){
  const mobile=viewport.width<600
  const {context,page,errors}=await localPage(browser,{viewport,locale:'zh-CN',isMobile:mobile,hasTouch:mobile})
  const at=selector=>page.locator(selector)
  const key=viewport.width
  try{
    await context.addInitScript(()=>Object.defineProperty(navigator,'clipboard',{
      value:{writeText:async value=>{window.copiedStudy=value}},
    }))
    const reading=labor(page,'CHN',2023)
    await page.goto(origin+'/')
    const data=await reading
    await evidence(page,data)
    await screenshot(page,'jobs-'+key+'.png')
    assert.equal(await page.evaluate(()=>scrollY),0)
    const limit=mobile?(await at('.phoneBar').boundingBox()).y:viewport.height
    const bottom={}
    for(const selector of ['.storyMeta','.storyCatalog','.storyWindow a','.laborFigureScaleNote',
      '.laborScale','.laborFigureSource','.storyAnswer','.storyAction','.storyTrend']){
      const box=await at(selector).boundingBox()
      assert.ok(box&&box.y>=0&&box.y+box.height<=limit,key+' '+selector+' outside first screen '+JSON.stringify(box))
      bottom[selector]=Math.round(box.y+box.height)
    }
    console.log(key,'first screen bottom',bottom,'limit',limit)
    assert.match(await at('.storyMeta').innerText(),/历史案例/)
    assert.match(await at('.storyCatalog').innerText(),/GDP、物价/)
    assert.match(await at('.storyWindow').innerText(),/两组走势相反/)
    assert.match(await at('.storyWindow a').innerText(),new RegExp('最新同期.*'+(data.latest_year-1)+'–'+data.latest_year))
    assert.match(await at('.storyAnswer').innerText(),/下降[\s\S]+15–24[\s\S]+上升/)
    assert.match(await at('.laborFigureSource').innerText(),/世界银行.*ILO 模型估计/)
    assert.match(await at('.laborFigureBands').innerText(),/全部劳动力[\s\S]*15–24 岁劳动力/)
    const original=await at('.laborFigureValue').allTextContents()
    const ticks=()=>at('.laborFigureBand').evaluateAll(bands=>bands.map(b=>[...b.querySelectorAll('.laborFigureTick')].map(t=>t.innerText)))
    assert.match(await at('.laborFigureScaleNote').innerText(),/各自刻度/)
    const initial=await ticks()
    assert.notDeepEqual(initial[0],initial[1])
    await at('.laborScale').click()
    assert.equal(await at('.laborScale').getAttribute('aria-pressed'),'true')
    const aligned=await ticks()
    assert.deepEqual(aligned[0],aligned[1])
    assert.deepEqual(await at('.laborFigureValue').allTextContents(),original)
    await at('.laborScale').click()
    assert.deepEqual(await ticks(),initial)
    await at('.storyWindow a').click()
    await at('.storyEvidence').waitFor()
    assert.equal(await at('.laborFigureRange').inputValue(),String(data.latest_year))
    await page.goBack()
    await evidence(page,data)
    await at('.storyCatalog').click()
    await at('.metricLibrary [data-metric=cpi_inflation]').waitFor()
    assert.ok(await at('.metricLibrary [data-metric=gdp_real_growth]').isVisible())
    await page.goBack()
    await evidence(page,data)
    await at('.storyAction').click()
    await at('.guideResult table').waitFor()
    const gap=await at('.guideResult .readingMain strong').first().innerText()
    assert.match(gap,/扩大 1\.199 个百分点/)
    await page.getByRole('link',{name:'返回就业专题'}).click()
    await evidence(page,data)
    await at('.storyTrend').click()
    const marked=async()=>{
      await at('.jobDot').first().waitFor()
      assert.deepEqual(await at('.jobDot').evaluateAll(nodes=>nodes.map(n=>n.dataset.period)),['2022-01-01','2023-01-01'])
      assert.match(await at('.jobWindows').innerText(),/2022–2023.*下降 0\.310/)
      if(data.batch_id.startsWith('6b6631b3c170'))assert.match(await at('.lead .delta').innerText(),/2024–2025[\s\S]*上升 0\.025/)
      assert.match(await at('.jobSource').innerText(),/世界银行.*ILO.*模型估计/)
    }
    await marked()
    await screenshot(page,'trend-'+key+'.png')
    await at('.interval button').first().click()
    await marked()
    await at('.countryBar .copy').click()
    const link=await page.evaluate(()=>window.copiedStudy)
    assert.equal(new URL(link).searchParams.get('job_year'),'2023')
    await page.goto(link)
    await marked()
    await at('.countryName h1 button').click()
    await at('.picker input').fill('JPN')
    await at('.picker .results button').filter({hasText:'JPN'}).first().click()
    await at('.lead .plot svg').waitFor()
    assert.equal(new URL(page.url()).searchParams.get('country'),'JPN')
    assert.equal(new URL(page.url()).searchParams.has('job_year'),false)
    assert.equal(await at('.jobDot,.jobWindows').count(),0)
    await page.goBack()
    await marked()
    await at('.jobWindows a').click()
    await evidence(page,data)
    await page.goto(link)
    await marked()
    await at('.metricQuick button').first().click()
    await at('.lead .plot svg').waitFor()
    assert.equal(new URL(page.url()).searchParams.has('job_year'),false)
    assert.equal(await at('.jobDot,.jobWindows').count(),0)
    await page.route(url=>url.origin===origin&&url.pathname==='/api/overview',async route=>{
      const response=await route.fetch()
      const json=await response.json()
      const card=json.economies.find(e=>e.iso==='CHN').cards.find(c=>c.indicator_id==='unemployment_rate')
      card.points.find(p=>p.period==='2023-01-01').value=null
      await route.fulfill({response,json})
    })
    await page.goto(link)
    await at('.lead .plot svg').waitFor()
    assert.equal(await at('.jobDot').count(),0)
    assert.match(await at('.jobWindows').innerText(),/缺少可比年值/)
    assert.deepEqual(errors,[])
    console.log(key,'latest shared years, same scale, evidence, marked windows, copied links and missing values passed')
  }finally{await context.close()}
}

;(async () => {
  await mkdir(output,{recursive:true})
  const browser = await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try {
    if(process.argv[4]==='journey')return await desktopJourney(browser)
    for(const viewport of [{width:390,height:844},desktop])await firstReading(browser,viewport)
    if(process.argv[4]==='first')return
    await Promise.all([desktopJourney(browser),mobileShot(browser),partialShot(browser)])
    console.log('Jobs story: keyboard, economy, official inputs, lab parity, download, return, gap, overflow')
    console.log('Screenshots: A-desktop.png, A-mobile.png, A-partial.png')
  } finally {
    await browser.close()
  }
})().catch(error => {console.error(error);process.exitCode=1})
