const {chromium} = require('playwright-core')
const assert = require('node:assert/strict')
const path = require('node:path')
const site = 'http://127.0.0.1:'+Number(process.argv[2] || 5190)

async function verify(browser) {
  const page = await browser.newPage({viewport:{width:1440,height:900}})
  const errors = []
  page.on('pageerror', e=>errors.push(e.message))
  page.setDefaultTimeout(16000)
  await page.route('**/*', route=>{
    const url = new URL(route.request().url())
    if (url.origin===site || ['data:', 'blob:'].includes(url.protocol)) return route.continue()
    errors.push(url.origin)
    return route.abort()
  })
  const at = selector=>page.locator(selector)
  const screenshot = name=>page.screenshot({path:path.resolve(process.env.MP4_OUTPUT || path.join(__dirname,'../../logs/mp4'),name+'.png')})
  async function normalView(){
    assert.equal(await at('.changeGuide,.openChanges,dialog.changes').count(),0)
    assert.doesNotMatch(await at('body').innerText(), /查看改动|本次改动|What.s new/i)
    assert.equal(new URL(page.url()).searchParams.has('panel'),false)
    const [width,content]=await page.evaluate(()=>[innerWidth,document.documentElement.scrollWidth])
    assert.ok(content<=width,`Content width ${content} exceeds viewport ${width}`)
  }
  async function home(){
    await at('.lead .plot svg').first().waitFor()
    await at('.batchSummary time[datetime]').waitFor({state:'attached'})
    await page.evaluate(()=>document.fonts.ready)
    assert.equal(await at('dialog[open]').count(),0)
    await normalView()
  }
  await page.goto(site)
  await at('aside nav [data-view=overview]').click()
  await home()
  await screenshot('home')
  await at('.classicLink').click()
  await at('.st-key-mp-main-gdp_real_growth .js-plotly-plot').first().waitFor({state:'attached',timeout:40000})
  // Return to the originating series. Direct classic visits still link to root.
  await at('a[href*="page=overview"]').filter({hasText:'返回工作台'}).click()
  await home()
  await page.goto(site+'/?page=overview&country=JPN&metric=cpi_inflation&range=5Y')
  await home()
  await at('.classicLink').click()
  await at('a[href*="country=JPN"]').filter({hasText:'JPN · CPI 涨幅'}).click({timeout:40000})
  assert.equal(new URL(page.url()).searchParams.get('metric'),'cpi_inflation')
  assert.equal(new URL(page.url()).searchParams.get('range'),'5Y')
  await home()
  await page.goto(site+'/?page=overview')
  await home()
  await page.goto(site+'/?panel=changes')
  await home()
  assert.equal(page.url(),site+'/?page=overview')
  await page.goto(site+'/?country=CHN&panel=changes')
  await home()
  assert.equal(new URL(page.url()).searchParams.get('country'),'CHN')
  assert.match(await at('.countryName').innerText(),/中国/)
  for (const width of [390,320,768,1440]){
    await page.setViewportSize({width,height:844})
    // Let ResizeObserver redraw the chart at its new width before measuring.
    await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))
    await home()
    if(width===390) await screenshot('home-mobile')
    if(width<=390){
      await at('header button.mobile').click()
      await at('dialog.nav nav').waitFor()
      await normalView()
      assert.match(await at('dialog.nav nav').innerText(),/我的工作台/)
      await page.keyboard.press('Escape')
      await at('dialog[open]').waitFor({state:'detached'})
    }
  }
  await at('.themeSwitch').click()
  await at('.languageSwitch [lang=en]').click()
  await page.goto(site+'/?panel=changes')
  await home()
  assert.equal(await at('.classicLink').innerText(),'Classic dashboard')
  await page.goto(site+'/?panel=desk')
  await at('.deskBody').waitFor()
  await page.keyboard.press('Escape')
  await at('dialog[open]').waitFor({state:'detached'})
  await page.reload()
  await home()
  assert.deepEqual(errors,[])
  console.log('Home, classic, saved links, mobile navigation, languages and workspace OK')
}

;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{await verify(browser)}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
