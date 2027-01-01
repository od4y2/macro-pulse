// The two December 2026 editions and a cached verified USA batch are required.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')

const base='http://127.0.0.1:'+Number(process.argv[2])+'/'
const edition='2026-12-19-122714-40c8d6'
const repeat='2026-12-20-080010-967c36'
const job='bls:jobs:2026-11'

async function check(browser,width){
  const context=await browser.newContext({viewport:{width,height:844},acceptDownloads:true})
  const page=await context.newPage()
  const errors=[]
  page.setDefaultTimeout(8000)
  page.on('pageerror',error=>errors.push(error.message))
  await context.route('**/*',route=>{
    const url=new URL(route.request().url())
    if(url.origin!==new URL(base).origin || route.request().method()!=='GET'){
      errors.push(route.request().url())
      return route.abort()
    }
    return route.continue()
  })
  const at=s=>page.locator(s)
  const exact=(name,role='button')=>page.getByRole(role,{name,exact:true})
  const tab=name=>at('.dailyTabs button').filter({hasText:name}).click()
  const params=()=>new URL(page.url()).searchParams
  await page.goto(base+'?daily=1&edition='+repeat)
  await tab('来源与覆盖')
  await at('.editorialAudit > summary').click()
  await at('.editorialAudit > details').first().locator(':scope > summary').click()
  assert.match(await at('.editorialAudit').innerText(),/沿用相同资料及版本/)
  assert.match(await at('.editorialAudit').innerText(),/本期无等量比较/)
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await at('.issuePicker select').selectOption(edition)
  await tab('全部资料')
  const input=at('.library input')
  await input.fill('非农 美国')
  await at('.library select').first().selectOption('美国')
  await at('.libraryRow').filter({hasText:'美国临时用工与非农就业'}).click()
  assert.equal(params().get('record'),job)
  await at('.record .researchDaily').click()
  await at('.dailyResearchContext').waitFor()
  assert.match(await at('.dailyResearchContext').innerText(),/2026-11/)
  assert.match(await at('.dailyResearchContext').innerText(),/2024–2025/)
  await exact('查看美国年度就业背景','link').click()
  await at('.guideResult').waitFor()
  const applied=page.url()
  assert.equal(params().get('country'),'USA')
  assert.equal(params().get('laborYear'),'2025')
  assert.equal(params().get('edition'),edition)
  assert.equal(params().get('record'),job)
  const insights=at('.mpInsights')
  await insights.getByText('核对依据、反例与限制',{exact:true}).click()
  assert.match(await insights.innerText(),/59\.467.*59\.114/)
  await exact('写下判断').click()
  const dialog=at('dialog.judgment')
  const note='测试留痕：月度与年度口径分开。'
  await dialog.locator('[name=judgment]').fill(note)
  await dialog.getByRole('button',{name:'确认保存',exact:true}).click()
  await dialog.getByRole('status').filter({hasText:'已保存到我的判断'}).waitFor()
  await page.keyboard.press('Escape')
  await exact('回到原资料','link').click()
  await at('.record').waitFor()
  assert.equal(params().get('edition'),edition)
  assert.equal(params().get('record'),job)
  await page.keyboard.press('Escape')
  await at('.libraryRow:focus').waitFor()
  assert.equal(await input.inputValue(),'非农 美国')
  assert.equal(await at('.library select').first().inputValue(),'美国')
  assert.ok(!page.url().includes(encodeURIComponent(note)))
  const unavailable=new URL(applied)
  unavailable.searchParams.set('laborYear','1802')
  await page.goto(unavailable.toString())
  await at('.guideIssues').waitFor()
  assert.equal(params().get('country'),'USA')
  assert.equal(params().get('laborYear'),'1802')
  assert.equal(await at('.mpInsights').count(),0)
  assert.deepEqual(errors,[])
  await context.close()
}

;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{
    for(const width of [1440,390])await check(browser,width)
    console.log('Preview B: archival ranking, US monthly source, annual evidence, local judgment, return to the filtered original')
  }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
