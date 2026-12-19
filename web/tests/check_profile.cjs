// Run on a local preview with a temporary Chrome profile. Never POST or leave loopback.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const origin='http://127.0.0.1:'+Number(process.argv[2])
const url=origin+'/?country=USA&metric=cpi_inflation&range=10Y&page=country&opt_peer=%22BRA%22'

async function run(browser){
  const p=await browser.newPage({viewport:{width:1470,height:775},hasTouch:true,acceptDownloads:true})
  p.setDefaultTimeout(15000)
  const errors=[]
  let queried=0
  await p.route('**/*',r=>{
    const req=r.request(), u=new URL(req.url())
    if(u.origin===origin && req.method()==='GET'){
      if(u.pathname==='/api/country')queried++
      return r.continue()
    }
    errors.push(req.url())
    return r.abort()
  })
  p.on('pageerror',e=>errors.push(e.message))
  const at=selector=>p.locator(selector)
  const row=n=>at('.profileRow').nth(n)
  const ready=async()=>{await at('.profileTable').waitFor();await p.evaluate(()=>document.fonts.ready)}
  async function layout(name,widths){
    const report=[]
    for(const width of widths){
      await p.setViewportSize({width,height:775})
      await p.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))))
      const v=await p.evaluate(()=>{
        const box=s=>document.querySelector(s).getBoundingClientRect()
        const cut=[...document.querySelectorAll('header,.catalogBar,.cmp-split,.countryLead section,.countryLead button,.countrySource,.profileTable,.profileIntro,.profileTable button,.profileRow,.profileRow th,.profileRow td,.profileInfo,.profileSummary,.countryHistory')].filter(e=>e.clientWidth && e.scrollWidth>e.clientWidth+2).map(e=>[e.className,e.innerText.slice(0,30),e.scrollWidth-e.clientWidth])
        const name=box('.metricName'),n=box('.profileLatest'),c=box('.profileDelta'),date=box('.profilePeriod')
        return {overflow:document.documentElement.scrollWidth-innerWidth,cut:cut.slice(0,3),
          row:Math.round(box('.profileRow').height),cells:[name,n,c,date].map(b=>Math.round(b.width)),
          nested:getComputedStyle(document.querySelector('.countryProfile')).overflowY,
          last:Math.round(box('.profileAction').width)}
      })
      if(v.overflow||v.cut.length||v.nested==='auto'||v.last>80||width>=1280&&v.row>61)errors.push({name,width,...v})
      report.push(width+'×'+v.row)
      if(width===1470)console.log(name,'column widths',v.cells,v.last)
    }
    console.log(name,'viewport × row height',report.join(' '))
  }
  await p.goto(url)
  await ready()
  assert.equal(await at('.profileRow').count(),15)
  assert.equal(await at('.profileTable input').count(),0)
  assert.equal(await at('.countryLead select').inputValue(),'BRA')
  assert.match(await at('.countryReading').innerText(),/2.95%/)
  assert.match(await row(3).innerText(),/1.17 个百分点/)
  assert.match(await row(3).innerText(),/数据较旧/)
  assert.match(await row(1).innerText(),/25.15/)
  assert.match(await row(2).innerText(),/24.67/)
  await row(1).locator('.profileAction button').click()
  assert.match(await at('.profileDetails').innerText(),/25,146,527,796,000/)
  await row(3).locator('.profileAction button').click()
  assert.match(await at('.profileDetails').innerText(),/FP.CPI.TOTL.ZG/)
  assert.match(await at('.profileDetails').innerText(),/65 期有值/)
  assert.doesNotMatch(await at('.countryProfile').innerText(),/stale|constant LCU|frequency steps/)
  const widths=[1470,1280,1101,1024,901,768,720,540,390,320]
  await layout('zh',widths)
  await at('.themeSwitch').click()
  await at('.languageSwitch [lang=en]').click()
  assert.doesNotMatch(await at('.countryProfile').innerText(),/[\u4e00-\u9fff]/)
  assert.equal(await at('.profileDetails').count(),1)
  await layout('en dark',widths)
  const requests=queried
  await at('.historyMode').click()
  assert.equal(await at('.profileTable input').count(),14)
  assert.equal(await at('.profileRow[aria-current=true] .locked').count(),1)
  await row(0).locator('input').check()
  await row(14).locator('input').check()
  assert.equal(queried,requests)
  assert.equal(await at('.historyNames li').count(),3)
  const sticky=await at('.profileTable thead').boundingBox()
  assert.ok(Math.abs(sticky.y)<2,'sticky header at end of profile')
  await p.keyboard.press('Escape')
  assert.equal(await at('.profileTable input').count(),0)
  assert.ok(await at('.historyMode').evaluate(e=>e===document.activeElement))
  await at('.profileSummary button').click()
  assert.equal(await p.evaluate(()=>document.activeElement.id),'country-history')
  const event=p.waitForEvent('download')
  await at('.countryHistory button').click()
  const csv=fs.readFileSync(await (await event).path(),'utf8')
  assert.match(csv,/cpi_inflation/)
  assert.match(csv,/gdp_real_growth/)
  assert.match(csv,/health_expenditure_pct_gdp/)
  assert.doesNotMatch(csv,/gdp_real_level_usa/)
  await p.reload()
  await ready()
  assert.equal(await at('.historyNames li').count(),3)
  await p.setViewportSize({width:320,height:640})
  await at('.historyMode').tap()
  await row(14).locator('input').uncheck()
  await at('.historyMode').tap()
  await row(2).locator('.metricName').tap()
  await p.waitForURL(/metric=gdp_real_level_usa/)
  await ready()
  assert.equal(await at('.countryLead select').inputValue(),'BRA')
  assert.match(await at('.countryReading').innerText(),/24.67/)
  await p.goBack()
  await ready()
  assert.equal(await at('.historyNames li').count(),2)
  await p.goto(origin+'/?country=CHN&metric=gdp_real_growth&range=10Y&page=country')
  await ready()
  assert.ok(await at('.profileLatest .profileMissing').count()>=2)
  assert.equal(await at('.profileRow').count(),15)
  await layout('missing series',[1440,768,320])
  console.log('Profile interaction, focus, raw coverage, stale, history CSV and URL restore checked')
  assert.deepEqual(errors,[])
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{await run(browser)}finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1})
