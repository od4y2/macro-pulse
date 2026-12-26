// Run against a local workspace with the two archived December editions.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')

const base='http://127.0.0.1:'+Number(process.argv[2])+'/'
const original='2026-12-19-122714-40c8d6'
const later='2026-12-20-080010-967c36'

async function check(browser,width){
  const context=await browser.newContext({viewport:{width,height:844}})
  const page=await context.newPage()
  page.setDefaultTimeout(8000)
  const errors=[]
  const requested=[]
  page.on('pageerror',error=>errors.push(error.message))
  await context.route('**/*',route=>{
    const url=new URL(route.request().url())
    if(url.origin!==new URL(base).origin || route.request().method()!=='GET'){
      errors.push(route.request().url())
      return route.abort()
    }
    if(url.pathname==='/api/daily')requested.push(url.searchParams.get('edition'))
    return route.continue()
  })
  const at=s=>page.locator(s)
  const list=()=>at('.dailyTabs button').filter({hasText:'全部资料'}).click()
  const search=at('.library input')
  const filter=at('.library select').first()
  const record=at('.record')
  const row=at('.libraryRow').filter({hasText:'美国隔夜融资利率的高价端'}).first()
  const params=()=>new URL(page.url()).searchParams
  await page.goto(base+'?daily=1&edition='+original)
  await list()
  await search.fill('SOFR')
  await filter.selectOption('美国')
  const title=await row.innerText()
  let id
  for(const path of ['link','reload','history']){
    await row.click()
    await record.waitFor()
    id??=params().get('record')
    assert.ok(id,path)
    await record.locator('.researchDaily').first().click()
    await at('.evidenceStudy').waitFor()
    assert.equal(params().get('record'),id,path)
    assert.ok(!page.url().includes('SOFR'),path)
    if(path==='reload'){
      await page.reload()
      await at('.app .evidenceStudy').waitFor()
    }
    if(path==='history')await page.goBack()
    else await at('.evidenceStudy .evidenceTop a').click()
    await record.waitFor()
    assert.equal(params().get('edition'),original,path)
    assert.equal(params().get('record'),id,path)
    await page.keyboard.press('Escape')
    const focused=at('.libraryRow:focus')
    await focused.waitFor()
    assert.equal(await focused.innerText(),title,path)
    assert.equal(await search.inputValue(),'SOFR',path)
    assert.equal(await filter.inputValue(),'美国',path)
  }
  await at('.issuePicker select').selectOption(later)
  await at('.issuePicker select').locator('option:checked').filter({hasText:'2026-12-20'}).waitFor({state:'attached'})
  assert.equal(params().get('edition'),later)
  assert.equal(params().get('record'),null)
  await list()
  assert.equal(await search.inputValue(),'')
  assert.equal(await filter.inputValue(),'')
  // Both editions contain this record ID. The old filter is still out of scope.
  await page.goto(base+'?'+new URLSearchParams({daily:'1',edition:later,record:id}))
  await record.waitFor()
  await page.keyboard.press('Escape')
  await list()
  assert.equal(await search.inputValue(),'')
  requested.length=0
  await page.goto(base+'?daily=1&edition='+original+'&edition='+later)
  await at('.dailyEmpty [role=alert]').waitFor()
  assert.deepEqual(requested,[])
  assert.deepEqual(errors,[])
  await context.close()
}

;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{
    for(const width of [1440,390])await check(browser,width)
    console.log('Daily return on desktop and mobile: filters, record focus, explicit return, reload, history, and edition isolation')
  }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
